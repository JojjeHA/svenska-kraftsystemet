"""Nord Pool UMM and ENTSO-E information for Sweden's six operating nuclear units.

Availability in UMMs is NOT measured generation. Missing or truncated UMMs
must not be interpreted as full reactor output or full availability.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN
from .nuclear_availability import NuclearAvailabilityClient, Snapshot
from .nordpool import NordPoolRSSClient, NordPoolRSSException

_LOGGER = logging.getLogger(__name__)
NORDPOOL_UPDATE_INTERVAL = timedelta(minutes=30)
LOCAL_TZ = ZoneInfo("Europe/Stockholm")

# Exact EICs verified from Nord Pool UMM examples where available. For the
# other units, use normalized unit names until their EICs are verified.
REACTORS = {
    "forsmark_1": "Forsmark 1",
    "forsmark_2": "Forsmark 2",
    "forsmark_3": "Forsmark 3",
    "ringhals_3": "Ringhals 3",
    "ringhals_4": "Ringhals 4",
    "oskarshamn_3": "Oskarshamn 3",
}
KNOWN_EICS = {
    "46WPU0000000016U": "forsmark_2",
    "46WPU00000000121": "ringhals_3",
    "46WPU0000000061P": "oskarshamn_3",
}

# Published electrical capacity reference values (MW).
# Used until a validated Nord Pool UMM capacity is available.
# These figures do not imply current production or availability.
# Sources: Vattenfall (Forsmark/Ringhals), OKG (Oskarshamn).
REACTOR_REFERENCE_CAPACITY = {
    "forsmark_1": 1103.0,
    "forsmark_2": 1121.0,
    "forsmark_3": 1172.0,
    "ringhals_3": 1081.0,
    "ringhals_4": 1134.0,
    "oskarshamn_3": 1450.0,
}


def identify_reactor(unit):
    if unit.eic and unit.eic.upper() in KNOWN_EICS:
        return KNOWN_EICS[unit.eic.upper()]
    name = " ".join(unit.name.casefold().replace("block", " ").replace("unit", " ").split())
    for site in ("forsmark", "ringhals", "oskarshamn"):
        if site in name:
            for number in (1, 2, 3, 4):
                key = f"{site}_{number}"
                if key in REACTORS and str(number) in name:
                    return key
    return None


def _publication(message):
    try:
        dt = parsedate_to_datetime(message.published_rss)
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (TypeError, ValueError, IndexError):
        return None


def _event_time(text):
    """UMM HTML timestamps are assumed to be Swedish local market time."""
    try:
        return datetime.strptime(text, "%d.%m.%Y %H:%M").replace(tzinfo=LOCAL_TZ).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def _installed(unit):
    """Use a checked explicit value, or infer from BOTH values in one UMM row."""
    explicit = unit.installed_mw
    available, unavailable = unit.available_mw, unit.unavailable_mw
    if explicit is not None and (not 0 < explicit < 10000):
        return None
    if ((available is not None and available < 0)
            or (unavailable is not None and unavailable < 0)):
        return None
    if available is not None and unavailable is not None:
        total = available + unavailable
        if explicit is not None and abs(total - explicit) > 2:
            return None
        if explicit is None and 0 < total < 10000:
            return total
    return explicit


class NuclearCoordinator(DataUpdateCoordinator):
    """Independent UMM polling and persisted, sourced installed capacities."""

    def __init__(self, hass, entry, client: NordPoolRSSClient,
                 availability: NuclearAvailabilityClient | None = None):
        super().__init__(
            hass, logger=_LOGGER, name="Svensk kärnkraft (Nord Pool och ENTSO-E)",
            update_interval=NORDPOOL_UPDATE_INTERVAL,
        )
        self.client = client
        self.availability = availability
        self._store = Store(hass, 1, f"{DOMAIN}_nuclear_capacity_{entry.entry_id}")
        self._capacities = {}  # reactor -> {mw, published_utc, message_id}

    async def async_restore(self):
        saved = await self._store.async_load() or {}
        for key, record in saved.items():
            if key not in REACTORS or not isinstance(record, dict):
                continue
            mw = record.get("mw")
            if type(mw) in (int, float) and 0 < mw < 10000:
                self._capacities[key] = record
        # Installed MW may be available from saved evidence before RSS responds.
        self.async_set_updated_data(self._empty_snapshot())

    def _empty_snapshot(self):
        return {
            "reactors": {k: {"name": v, "installed_mw": self._capacities.get(k, {}).get(
                                 "mw", REACTOR_REFERENCE_CAPACITY[k]
                             ),
                             "installed_source": self._capacities.get(k, {}).get("message_id"),
                             "available_mw": None, "unavailable_mw": None,
                             "status": "Okänd", "reason": None, "remarks": None,
                             "event_start": None, "event_end": None, "message_url": None,
                             "published_utc": None, "revision": None}
                         for k, v in REACTORS.items()},
            "feed_truncated": None,
            "last_fetch_utc": None,
        }

    async def _async_update_data(self):
        if self.availability is None:
            return await self._nord_pool()

        async def poll_nord_pool():
            try:
                return await self._nord_pool()
            except UpdateFailed:
                return None

        pool, report = await asyncio.gather(
            poll_nord_pool(), self.availability.async_fetch()
        )
        snapshot = pool if pool is not None else self._empty_snapshot()
        for key, record in self._capacities.items():
            snapshot["reactors"][key].update(
                installed_mw=record["mw"], installed_source=record["message_id"]
            )
        merge_availability(snapshot, report)
        # Recheck known transitions earlier than the regular 30-minute poll.
        now = datetime.now(timezone.utc)
        boundaries = [report.next_change_utc]
        boundaries.extend(
            datetime.fromisoformat(row["event_end"])
            for row in snapshot["reactors"].values() if row.get("event_end")
        )
        self.update_interval = min(
            [NORDPOOL_UPDATE_INTERVAL]
            + [max(t - now, timedelta(seconds=30)) for t in boundaries if t]
        )
        return snapshot

    async def _nord_pool(self):
        try:
            feed = await self.client.fetch_messages()
        except NordPoolRSSException as err:
            raise UpdateFailed(str(err)) from err

        now = datetime.now(timezone.utc)
        snapshot = self._empty_snapshot()
        snapshot["feed_truncated"] = feed.possibly_truncated
        snapshot["last_fetch_utc"] = now.isoformat()

        # Keep only the highest revision of each message ID.
        revisions = {}
        for message in feed.messages:
            prev = revisions.get(message.message_id)
            if prev is None or (message.revision, _publication(message) or datetime.min.replace(tzinfo=timezone.utc)) > (prev.revision, _publication(prev) or datetime.min.replace(tzinfo=timezone.utc)):
                revisions[message.message_id] = message

        current = {}
        incomplete = set()
        changed = False
        for message in revisions.values():
            published = _publication(message)
            for unit in message.units:
                key = identify_reactor(unit)
                if key is None:
                    continue
                capacity = _installed(unit)
                old = self._capacities.get(key)
                if (capacity is not None and published is not None
                        and (message.status or "").casefold() == "active") and (
                    old is None or published.isoformat() >= old.get("published_utc", "")
                ):
                    record = {"mw": capacity, "published_utc": published.isoformat(),
                              "message_id": message.message_id}
                    if record != old:
                        self._capacities[key] = record
                        changed = True

                # Never publish live outage details from a possibly truncated feed.
                if feed.possibly_truncated or (message.status or "").casefold() != "active":
                    continue
                start, end = _event_time(unit.start_text), _event_time(unit.stop_text)
                if start is None or end is None or end <= start:
                    incomplete.add(key)
                    continue
                if not start <= now < end:
                    continue
                if unit.available_mw is None or capacity is None:
                    incomplete.add(key)
                    continue
                candidate = (published or datetime.min.replace(tzinfo=timezone.utc), message, unit, start, end)
                if key not in current or candidate[0] > current[key][0]:
                    current[key] = candidate

        for key, record in self._capacities.items():
            snapshot["reactors"][key]["installed_mw"] = record["mw"]
            snapshot["reactors"][key]["installed_source"] = record["message_id"]

        for key, (_, message, unit, start, end) in current.items():
            snap = snapshot["reactors"][key]
            snap.update({
                "available_mw": unit.available_mw,
                "unavailable_mw": unit.unavailable_mw,
                "status": "Planerat avbrott" if (message.unavailability_type or "").casefold() == "planned" else "Oplanerat avbrott",
                "reason": message.reason,
                "remarks": message.remarks,
                "event_start": start.isoformat(),
                "event_end": end.isoformat(),
                "message_url": message.url,
                "published_utc": _publication(message).isoformat() if _publication(message) else None,
                "revision": message.revision,
            })
        if feed.possibly_truncated:
            for record in snapshot["reactors"].values():
                record["status"] = "Ofullständigt underlag"

        for key in incomplete:
            snapshot["reactors"][key]["incomplete_umm"] = True

        if changed:
            await self._store.async_save(self._capacities)
        return snapshot


def merge_availability(snapshot: dict, report: Snapshot) -> None:
    """Combine independent reports without inferring capacity from silence."""
    snapshot["entsoe_checked_utc"] = report.as_of_utc.isoformat()
    snapshot["entsoe_errors"] = dict(report.errors)
    for key, row in snapshot["reactors"].items():
        result = report.reactors[key]
        pool_mw = row["available_mw"]
        partial = (snapshot["feed_truncated"] is not False
                   or bool(row.get("incomplete_umm")) or bool(report.errors))
        row["partial"] = partial
        row["availability_source"] = "Nord Pool UMM" if pool_mw is not None else None
        row["entsoe_status"] = result.status
        generators = [n for n in result.notices if n.document_type == "A80"]
        row["generator_reports"] = [
            {"id": n.generator_id, "name": n.generator_name,
             "available_mw": n.available_mw, "nominal_mw": n.nominal_mw,
             "event_end": n.end_utc.isoformat(), "reason": n.reason,
             "document_id": n.document_id, "revision": n.revision}
            for n in generators
        ]
        mw = result.available_mw
        if result.status == "conflict" or (
            pool_mw is not None and mw is not None and pool_mw != mw
        ):
            row.update(status="Motstridiga kapacitetsuppgifter", available_mw=None,
                       unavailable_mw=None, availability_source="ENTSO-E / Nord Pool UMM"
                       if pool_mw is not None else "ENTSO-E A77",
                       event_start=None, event_end=None, reason=None, remarks=None,
                       message_url=None, revision=None, published_utc=None)
            continue
        if pool_mw is not None:
            if mw is not None:
                row["availability_source"] = "Nord Pool UMM / ENTSO-E A77"
            continue

        if mw is not None:
            notice = max((n for n in result.notices if n.document_type == "A77"),
                         key=lambda n: n.published_utc)
            row.update(
                available_mw=mw, availability_source="ENTSO-E A77",
                unavailable_mw=notice.nominal_mw - mw if notice.nominal_mw else None,
                reported_nominal_mw=notice.nominal_mw,
                status="Rapporterat driftstopp" if mw == 0 else "Rapporterad tillgänglighet",
            )
        elif generators:
            notice = max(generators, key=lambda n: n.published_utc)
            label = "Generatorrapport"
            if len(generators) == 1 and notice.available_mw == 0:
                label = f"{notice.generator_name} otillgänglig"
            row.update(status=label, availability_source="ENTSO-E A80")
        else:
            if partial:
                row["status"] = "Driftinformation saknas" if (
                    snapshot["feed_truncated"] is None and len(report.errors) == 2
                ) else "Ofullständigt underlag"
            else:
                row.update(status="Ingen rapporterad driftbegränsning",
                           availability_source="Nord Pool UMM / ENTSO-E")
            continue
        row.update(event_start=notice.start_utc.isoformat(),
                   event_end=notice.end_utc.isoformat(), reason=notice.reason,
                   revision=notice.revision, published_utc=notice.published_utc.isoformat(),
                   document_id=notice.document_id, business_type=notice.business_type)
