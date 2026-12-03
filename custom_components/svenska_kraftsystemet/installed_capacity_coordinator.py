"""Independent, persistent coordinator for ENTSO-E installed capacity (14.1.B).

Only complete, verified national snapshots are stored. A failed refresh can
reuse a snapshot from the same reporting year, including after an HA restart.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import math

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .installed_capacity import InstalledCapacityClient, InstalledCapacityError

_LOGGER = logging.getLogger(__name__)
CAPACITY_UPDATE_INTERVAL = timedelta(days=7)
STORAGE_VERSION = 1
STORAGE_KEY = f"{DOMAIN}_installed_capacity_verified"
CAPACITY_GROUP_NAMES = ("nuclear", "hydro", "wind", "other")


def _valid_snapshot(snapshot: object, year: int) -> bool:
    """Reject corrupt, incomplete or previous-year cached results."""
    if not isinstance(snapshot, dict) or snapshot.get("year") != year:
        return False
    values = snapshot.get("capacity_mw")
    counts = snapshot.get("unit_counts")
    if not isinstance(values, dict) or not isinstance(counts, dict):
        return False
    for group in CAPACITY_GROUP_NAMES:
        value = values.get(group)
        count = counts.get(group)
        if (type(value) not in (int, float) or not math.isfinite(value)
                or value < 0 or type(count) is not int or count < 0):
            return False
    total = snapshot.get("total_mw")
    units = snapshot.get("unit_count")
    if (type(total) not in (int, float) or not math.isfinite(total)
            or type(units) is not int or units <= 0):
        return False
    if abs(sum(values[group] for group in CAPACITY_GROUP_NAMES) - total) > 0.05:
        return False
    if sum(counts[group] for group in CAPACITY_GROUP_NAMES) != units:
        return False
    timestamp = snapshot.get("last_successful_update_utc")
    if not isinstance(timestamp, str):
        return False
    try:
        updated_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return False
    return updated_at.tzinfo is not None and updated_at <= datetime.now(timezone.utc) + timedelta(minutes=5)


class InstalledCapacityCoordinator(DataUpdateCoordinator[dict]):
    """Keep the last complete annual capacity data during transient API failures."""

    def __init__(self, hass: HomeAssistant, client: InstalledCapacityClient) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Svenska kraftsystemet – installerad effekt",
            update_interval=CAPACITY_UPDATE_INTERVAL,
        )
        self.client = client
        # The integration's config flow permits one entry (unique ID se_entsoe).
        self._store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._restored = False
        self._verified: dict | None = None

    async def _restore_once(self, year: int) -> None:
        if self._restored:
            return
        self._restored = True
        try:
            record = await self._store.async_load()
        except Exception:
            _LOGGER.exception("Could not load stored installed-capacity snapshot")
            return
        snapshot = record.get("snapshot") if isinstance(record, dict) else None
        if _valid_snapshot(snapshot, year):
            self._verified = snapshot
            _LOGGER.debug("Restored verified installed capacity for %d", year)
        elif snapshot is not None:
            _LOGGER.info("Stored installed capacity is invalid or from another year; ignoring it")

    def _cached_result(self, year: int) -> dict | None:
        if not _valid_snapshot(self._verified, year):
            return None
        result = dict(self._verified)
        updated = datetime.fromisoformat(result["last_successful_update_utc"].replace("Z", "+00:00"))
        age = datetime.now(timezone.utc) - updated
        result["using_cached_data"] = True
        result["cache_age_hours"] = round(max(0, age.total_seconds()) / 3600, 1)
        return result

    async def _async_update_data(self) -> dict:
        year = dt_util.now().year  # Local HA year, e.g. Europe/Stockholm.
        await self._restore_once(year)

        # A new calendar year must invalidate the previous year's in-memory
        # verification even if HA has been running continuously.
        if self._verified is not None and self._verified.get("year") != year:
            self._verified = None

        # Reuse recently verified data after an HA restart or daily check.
        # Avoid an unnecessary ENTSO-E request.
        cached = self._cached_result(year)
        if cached is not None and cached["cache_age_hours"] < 24 * 7:
            return cached

        try:
            fresh = await self.client.fetch_year(year)
            if not isinstance(fresh, dict):
                raise InstalledCapacityError("ENTSO-E capacity client returned invalid data")
            snapshot = dict(fresh)
            snapshot["last_successful_update_utc"] = dt_util.utcnow().isoformat()
            if not _valid_snapshot(snapshot, year):
                raise InstalledCapacityError("ENTSO-E capacity snapshot failed validation")
        except InstalledCapacityError as exc:
            cached = self._cached_result(year)
            if cached is not None:
                _LOGGER.warning(
                    "ENTSO-E installed capacity refresh failed (%s); using last "
                    "verified %d data from %s",
                    exc, year, cached["last_successful_update_utc"],
                )
                return cached
            # A failed new-year fetch must not retain old-year MW values.
            if self.data and self.data.get("year") != year:
                _LOGGER.warning("No verified installed capacity yet for %d: %s", year, exc)
                return {"year": year, "using_cached_data": False,
                        "last_successful_update_utc": None}
            raise UpdateFailed(str(exc)) from exc

        self._verified = snapshot
        try:
            await self._store.async_save({"snapshot": snapshot})
        except Exception:
            # A storage failure should not hide a successful, complete API response.
            _LOGGER.exception("Could not save verified installed-capacity snapshot")

        return {**snapshot, "using_cached_data": False, "cache_age_hours": 0.0}
