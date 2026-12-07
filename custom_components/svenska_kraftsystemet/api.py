
"""ENTSO-E data client for Svenska kraftsystemet.

Select independent production and consumption reporting timestamps, retry
transient failures, and preserve A01/A03 time-series handling. Keep group
caches separate and never mix different timestamps in derived calculations.
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree as ET

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_URL, AREAS, BORDERS, PRODUCTION_TYPES
from .entsoe_group_cache import EntsoeGroupCache

_LOGGER = logging.getLogger(__name__)
MAX_CONCURRENT_REQUESTS = 4
REQUEST_TIMEOUT_SECONDS = 30
PRODUCTION_ATTEMPTS = 3
OTHER_ATTEMPTS = 2
RETRY_BASE_DELAY_SECONDS = 2
REPORTING_STEP = timedelta(minutes=15)
INITIAL_REPORTING_DELAY = timedelta(minutes=45)
MAX_REPORTING_AGE = timedelta(hours=6)
SWEDISH_AREAS = ("SE1", "SE2", "SE3", "SE4")
TRANSIENT_HTTP_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504, 599})


class EntsoeAPIError(Exception):
    """ENTSO-E request failed; never include the API key in this message."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


def _tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _child(element: ET.Element, name: str) -> ET.Element | None:
    return next((item for item in element if _tag(item) == name), None)


def _value(element: ET.Element, *path: str) -> str | None:
    for name in path:
        element = _child(element, name)
        if element is None:
            return None
    return element.text.strip() if element.text else None


def _duration(value: str) -> timedelta:
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match or not any(part is not None for part in match.groups()):
        raise ValueError("Unsupported ENTSO-E resolution")
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    result = timedelta(hours=hours, minutes=minutes, seconds=seconds)
    if result <= timedelta(0):
        raise ValueError("Invalid ENTSO-E resolution")
    return result


def parse_timeseries(payload: bytes) -> list[dict]:
    """Decode XML once into valid-time ranges; do not extrapolate outside periods."""
    root = ET.fromstring(payload)
    document_type = _tag(root)
    if document_type == "Acknowledgement_MarketDocument":
        raise EntsoeAPIError("ENTSO-E returned an acknowledgement instead of data")
    if document_type not in (
        "GL_MarketDocument", "Publication_MarketDocument", "PhysicalFlow_MarketDocument",
    ):
        raise EntsoeAPIError("Unexpected ENTSO-E response type")

    readings: list[dict] = []
    for ts in root:
        if _tag(ts) != "TimeSeries":
            continue
        curve = _value(ts, "curveType")
        if curve not in ("A01", "A03"):
            _LOGGER.debug("Ignoring unsupported ENTSO-E curve type %s", curve)
            continue
        psr = _value(ts, "MktPSRType", "psrType")
        business = _value(ts, "businessType")
        for period in ts:
            if _tag(period) != "Period":
                continue
            start_s = _value(period, "timeInterval", "start")
            end_s = _value(period, "timeInterval", "end")
            resolution = _value(period, "resolution")
            if not start_s or not end_s or not resolution:
                continue
            start = datetime.fromisoformat(start_s.replace("Z", "+00:00"))
            end = datetime.fromisoformat(end_s.replace("Z", "+00:00"))
            step = _duration(resolution)
            if end <= start:
                continue
            points: list[tuple[int, float]] = []
            for point in period:
                if _tag(point) != "Point":
                    continue
                p, q = _value(point, "position"), _value(point, "quantity")
                if p is not None and q is not None:
                    points.append((int(p), float(q)))
            points.sort()
            for idx, (position, mw) in enumerate(points):
                valid_from = start + (position - 1) * step
                if valid_from < start or valid_from >= end:
                    continue
                if curve == "A01":
                    valid_to = min(valid_from + step, end)
                else:
                    next_position = points[idx + 1][0] if idx + 1 < len(points) else None
                    valid_to = min(
                        start + (next_position - 1) * step if next_position else end,
                        end,
                    )
                if valid_to > valid_from:
                    readings.append({
                        "psr": psr, "business": business, "mw": mw,
                        "valid_from": valid_from, "valid_to": valid_to, "curve": curve,
                    })
    return readings


def readings_at(series: list[dict], moment: datetime) -> list[dict]:
    """Return only intervals actually covering this UTC time slot."""
    return [r for r in series if r["valid_from"] <= moment < r["valid_to"]]


def read_timeseries(payload: bytes, moment: datetime) -> list[dict]:
    """Compatibility helper for one reporting timestamp."""
    return readings_at(parse_timeseries(payload), moment)


def _quarter_floor(moment: datetime) -> datetime:
    return moment.replace(minute=(moment.minute // 15) * 15, second=0, microsecond=0)


def _production_values(series: list[dict]) -> dict[str, float | None]:
    values: dict[str, float | None] = {}
    for reading in series:
        code = reading["psr"]
        if code not in PRODUCTION_TYPES:
            continue
        if code in values:
            values[code] = None  # Duplicate category is ambiguous, never added twice.
        else:
            values[code] = reading["mw"]
    return values


def _single_value(series: list[dict]) -> float | None:
    return series[0]["mw"] if len(series) == 1 else None


# Expected main Swedish production groups. Not every PSR category is published
# every interval, and no category is required individually in every zone.
# These four groups are required nationally before publishing a claimed total.
REQUIRED_NATIONAL_GENERATION_GROUPS = {
    "nuclear": frozenset({"B14"}),
    "hydro": frozenset({"B11", "B12"}),
    "wind": frozenset({"B18", "B19"}),
    "other": frozenset({"B20"}),
}


def missing_generation_groups(production: dict) -> tuple[str, ...]:
    """Return missing major groups; this is a conservative data-quality guard.

    Missing groups are unknown, not zero. This check cannot prove every
    technology/zone was reported; it prevents obviously partial snapshots.
    """
    if any(area not in production for area in SWEDISH_AREAS):
        return tuple(REQUIRED_NATIONAL_GENERATION_GROUPS)
    reported = set()
    for area in SWEDISH_AREAS:
        values = production[area]
        if not isinstance(values, dict) or not values:
            return tuple(REQUIRED_NATIONAL_GENERATION_GROUPS)
        for code, mw in values.items():
            if code in PRODUCTION_TYPES:
                if not isinstance(mw, (int, float)) or not 0 <= mw < float("inf"):
                    return tuple(REQUIRED_NATIONAL_GENERATION_GROUPS)
                reported.add(code)
    return tuple(
        group for group, codes in REQUIRED_NATIONAL_GENERATION_GROUPS.items()
        if not reported.intersection(codes)
    )


def generation_snapshot_complete(production: dict) -> bool:
    """Check four zones and presence of all major national generation groups."""
    return not missing_generation_groups(production)


class EntsoeClient:
    def __init__(self, session: ClientSession, key: str) -> None:
        self._session = session
        self._key = key
        self._group_cache = EntsoeGroupCache()

    async def _request(
        self, *, document: str, period_start: datetime, period_end: datetime,
        area: str | None = None, source: str | None = None,
        dest: str | None = None,
    ) -> list[dict]:
        params = {
            "securityToken": self._key,
            "documentType": document,
            "periodStart": period_start.strftime("%Y%m%d%H%M"),
            "periodEnd": period_end.strftime("%Y%m%d%H%M"),
        }
        if document == "A75":
            params.update({"processType": "A16", "in_Domain": AREAS[area]})
        elif document == "A65":
            params.update({"processType": "A16", "outBiddingZone_Domain": AREAS[area]})
        elif document == "A11":
            params.update({"out_Domain": AREAS[source], "in_Domain": AREAS[dest]})
        else:
            raise ValueError("Unsupported document type")
        try:
            async with self._session.get(
                API_URL, params=params,
                timeout=ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
            ) as response:
                if response.status != 200:
                    raise EntsoeAPIError(
                        f"ENTSO-E HTTP {response.status}",
                        retryable=response.status in TRANSIENT_HTTP_STATUSES,
                    )
                payload = await response.read()
            return parse_timeseries(payload)
        except (ClientError, asyncio.TimeoutError):
            # Never log lower-level exception messages: URLs may contain securityToken.
            raise EntsoeAPIError("ENTSO-E connection or timeout error", retryable=True) from None
        except (ET.ParseError, ValueError):
            raise EntsoeAPIError("ENTSO-E XML parsing error") from None

    async def fetch(
        self, *, document: str, moment: datetime, area: str | None = None,
        source: str | None = None, dest: str | None = None,
    ) -> list[dict]:
        """Fetch readings at one instant (used by setup key verification)."""
        start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
        series = await self._request(
            document=document, period_start=start, period_end=start + timedelta(days=1),
            area=area, source=source, dest=dest,
        )
        return readings_at(series, moment)

    async def verify_key(self) -> None:
        moment = datetime.now(timezone.utc) - timedelta(days=2)
        await self.fetch(document="A65", moment=moment, area="SE3")

    async def collect(self) -> dict:
        """Collect independent snapshots for production, load and border flows.

        Each border pair must have both directional readings at a single
        timestamp. Valid repeated measurements may renew verification time,
        but remain subject to the absolute measurement age limit.

        National flows use an independent synchronized snapshot covering
        all borders at the same reporting timestamp.
        """
        now = datetime.now(timezone.utc)
        latest = _quarter_floor(now - INITIAL_REPORTING_DELAY)
        oldest = _quarter_floor(now - MAX_REPORTING_AGE)
        candidates = []
        moment = latest
        while moment >= oldest:
            candidates.append(moment)
            moment -= REPORTING_STEP

        period_start = oldest.replace(hour=0, minute=0, second=0, microsecond=0)
        period_end = latest.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        datasets: dict[str, list[dict] | None] = {}
        request_errors: dict[str, str] = {}
        recovered: set[str] = set()

        async def load(key: str, **kwargs) -> None:
            max_attempts = PRODUCTION_ATTEMPTS if key.startswith("production_") else OTHER_ATTEMPTS
            for attempt in range(1, max_attempts + 1):
                try:
                    # Semaphore limits active HTTP calls; delays never hold a slot.
                    async with semaphore:
                        result = await self._request(
                            period_start=period_start, period_end=period_end, **kwargs
                        )
                    datasets[key] = result
                    if attempt > 1:
                        recovered.add(key)
                    request_errors.pop(key, None)
                    return
                except EntsoeAPIError as exc:
                    request_errors[key] = str(exc)
                    if not exc.retryable or attempt == max_attempts:
                        datasets[key] = None
                        return
                    await asyncio.sleep(RETRY_BASE_DELAY_SECONDS * attempt)

        # Keep the existing API request plan unchanged for this stage.
        jobs = [load(f"production_{area}", document="A75", area=area)
                for area in SWEDISH_AREAS]
        jobs.append(load("load_SE", document="A65", area="SE"))
        jobs += [load(f"load_{area}", document="A65", area=area)
                 for area in SWEDISH_AREAS]
        for area, country in BORDERS:
            jobs.append(load(f"export_{area}_{country}", document="A11",
                             source=area, dest=country))
            jobs.append(load(f"import_{area}_{country}", document="A11",
                             source=country, dest=area))
        await asyncio.gather(*jobs)

        if recovered:
            _LOGGER.info(
                "ENTSO-E transient API failures recovered after retries: %s",
                ",".join(sorted(recovered)),
            )

        # Each candidate is evaluated separately for production and load.
        # Never combine different SE-zone production timestamps into a
        # national generation snapshot.
        snapshots = []
        for candidate in candidates:
            production: dict[str, dict[str, float | None]] = {}
            consumption: dict[str, float | None] = {}
            for area in SWEDISH_AREAS:
                source = datasets.get(f"production_{area}")
                if source is not None:
                    values = _production_values(readings_at(source, candidate))
                    if values and all(v is not None for v in values.values()):
                        production[area] = values
            for area in (*SWEDISH_AREAS, "SE"):
                source = datasets.get(f"load_{area}")
                consumption[area] = (
                    _single_value(readings_at(source, candidate))
                    if source is not None else None
                )
            snapshots.append((candidate, production, consumption))

        # Production is verified from all four zones and the four main
        # generation groups, regardless of national consumption availability.
        production_candidate = next(
            (s for s in snapshots if generation_snapshot_complete(s[1])), None
        )
        # National consumption has its own independent validity criterion.
        load_candidate = next(
            (s for s in snapshots if s[2]["SE"] is not None), None
        )

        # Resolve against independent caches. Invalid input cannot renew the
        # verified timestamp; a cached snapshot expires after 60 minutes.
        checked_at = datetime.now(timezone.utc)
        production_result = self._group_cache.resolve(
            "production",
            production_candidate[1] if production_candidate else {},
            production_candidate[0] if production_candidate else latest,
            checked_at,
            valid=production_candidate is not None,
        )
        load_result = self._group_cache.resolve(
            "consumption",
            load_candidate[2] if load_candidate else {},
            load_candidate[0] if load_candidate else latest,
            checked_at,
            valid=load_candidate is not None,
        )

        production = production_result["values"] if production_result else {}
        consumption = load_result["values"] if load_result else {}
        production_moment = production_result["moment"] if production_result else None
        load_moment = load_result["moment"] if load_result else None

        # The legacy moment is retained for existing sensors. It is not a
        # substitute for the two group-specific reporting timestamps.
        chosen = production_moment or load_moment

        errors = list(request_errors)
        if production_result is None:
            errors.append("production_unavailable")
        if load_result is None:
            errors.append("load_SE_unavailable")
        for area in SWEDISH_AREAS:
            if area not in production and f"production_{area}" not in errors:
                errors.append(f"production_{area}_missing_at_timestamp")
        for area in (*SWEDISH_AREAS, "SE"):
            if consumption.get(area) is None and f"load_{area}" not in errors:
                errors.append(f"load_{area}_missing_at_timestamp")

        # Each border is independent. A valid border snapshot requires both
        # directions at the same reporting timestamp. This guarantees that
        # individual border net flows never combine different intervals.
        flows: dict[str, dict[str, float | None]] = {}
        flow_moments: dict[str, datetime | None] = {}
        flow_using_cached_data: dict[str, bool] = {}
        flow_cache_age_minutes: dict[str, float | None] = {}
        flow_data_age_minutes: dict[str, float | None] = {}
        flow_last_successful_update_utc: dict[str, str | None] = {}
        flow_results: list[dict] = []

        for area, country in BORDERS:
            key = f"{area}_{country}"
            pair_candidate = None
            for candidate in candidates:
                export_series = datasets.get(f"export_{key}")
                import_series = datasets.get(f"import_{key}")
                export = (
                    _single_value(readings_at(export_series, candidate))
                    if export_series is not None else None
                )
                imported = (
                    _single_value(readings_at(import_series, candidate))
                    if import_series is not None else None
                )
                if export is not None and imported is not None:
                    pair_candidate = (
                        candidate, {"export": export, "import": imported}
                    )
                    break

            resolved = self._group_cache.resolve(
                f"flow_{key}",
                pair_candidate[1] if pair_candidate else {},
                pair_candidate[0] if pair_candidate else latest,
                checked_at,
                valid=pair_candidate is not None,
            )
            if resolved:
                flow_results.append(resolved)
                flows[key] = resolved["values"]
                flow_moments[key] = resolved["moment"]
                flow_using_cached_data[key] = resolved["using_cached_data"]
                flow_cache_age_minutes[key] = resolved["cache_age_minutes"]
                flow_data_age_minutes[key] = resolved["data_age_minutes"]
                flow_last_successful_update_utc[key] = (
                    resolved["last_successful_update_utc"]
                )
            else:
                # Missing values cannot be misinterpreted as zero or added
                # into national totals. Keep the key for existing sensors.
                flows[key] = {"export": None, "import": None}
                flow_moments[key] = None
                flow_using_cached_data[key] = False
                flow_cache_age_minutes[key] = None
                flow_data_age_minutes[key] = None
                flow_last_successful_update_utc[key] = None
                if f"export_{key}" not in errors:
                    errors.append(f"export_{key}_missing_at_timestamp")
                if f"import_{key}" not in errors:
                    errors.append(f"import_{key}_missing_at_timestamp")

        # Resolve national flows independently of individual border snapshots.
        # All borders and both directions must cover the same reporting slot.
        national_flow_candidate = None

        for candidate in candidates:
            national_flows = {}

            for area, country in BORDERS:
                key = f"{area}_{country}"
                export_series = datasets.get(f"export_{key}")
                import_series = datasets.get(f"import_{key}")

                export = (
                    _single_value(readings_at(export_series, candidate))
                    if export_series is not None else None
                )
                imported = (
                    _single_value(readings_at(import_series, candidate))
                    if import_series is not None else None
                )

                if export is None or imported is None:
                    break

                national_flows[key] = {
                    "export": export,
                    "import": imported,
                }

            if len(national_flows) == len(BORDERS):
                national_flow_candidate = (
                    candidate, national_flows
                )
                break

        national_flow_result = self._group_cache.resolve(
            "national_flows",
            national_flow_candidate[1] if national_flow_candidate else {},
            national_flow_candidate[0] if national_flow_candidate else latest,
            checked_at,
            valid=national_flow_candidate is not None,
        )

        if national_flow_result is None:
            errors.append("national_flows_unavailable")
        else:
            flow_results.append(national_flow_result)

        if chosen is None and national_flow_result is not None:
            chosen = national_flow_result["moment"]

        if chosen is None:
            # Preserve flow-only data, even when both production and national
            # consumption are unavailable.
            chosen = next(
                (flow_moments[key] for key in flows
                 if flow_moments[key] is not None),
                None,
            )
        if chosen is None:
            if request_errors:
                _LOGGER.warning(
                    "ENTSO-E returned no usable data; failed requests: %s",
                    ", ".join(
                        f"{key} ({reason})"
                        for key, reason in sorted(request_errors.items())
                    ),
                )
            raise EntsoeAPIError(
                "No verified production, consumption or border-flow data available"
            )

        if not production_result:
            _LOGGER.warning(
                "ENTSO-E verified generation unavailable; national load available=%s",
                bool(load_result),
            )
        elif not load_result:
            _LOGGER.warning(
                "ENTSO-E verified national load unavailable; generation available at %s",
                production_moment.isoformat(),
            )
        elif production_moment != load_moment:
            _LOGGER.debug(
                "ENTSO-E production and load refer to different reporting times: %s / %s",
                production_moment.isoformat(), load_moment.isoformat(),
            )

        # Legacy metadata describes the combined result. Group-specific
        # metadata must be used to distinguish cached vs. fresh values.
        group_results = (production_result, load_result, *flow_results)
        cached_groups = [r for r in group_results if r and r["using_cached_data"]]
        ages = [r["cache_age_minutes"] for r in cached_groups]
        verified_times = [r["last_successful_update_utc"]
                          for r in group_results if r is not None]

        return {
            "moment": chosen,
            "production_moment": production_moment,
            "load_moment": load_moment,
            "production": production,
            "load": consumption,
            "flows": flows,
            "national_flows": (
                national_flow_result["values"]
                if national_flow_result else {}
            ),
            "national_flow_moment": (
                national_flow_result["moment"]
                if national_flow_result else None
            ),
            "national_flow_using_cached_data": (
                national_flow_result["using_cached_data"]
                if national_flow_result else False
            ),
            "national_flow_cache_age_minutes": (
                national_flow_result["cache_age_minutes"]
                if national_flow_result else None
            ),
            "national_flow_data_age_minutes": (
                national_flow_result["data_age_minutes"]
                if national_flow_result else None
            ),
            "national_flow_last_successful_update_utc": (
                national_flow_result["last_successful_update_utc"]
                if national_flow_result else None
            ),
            "flow_moments": flow_moments,
            "flow_using_cached_data": flow_using_cached_data,
            "flow_cache_age_minutes": flow_cache_age_minutes,
            "flow_data_age_minutes": flow_data_age_minutes,
            "production_data_age_minutes": (
                production_result["data_age_minutes"]
                if production_result else None
            ),
            "load_data_age_minutes": (
                load_result["data_age_minutes"]
                if load_result else None
            ),
            "flow_last_successful_update_utc": flow_last_successful_update_utc,
            "errors": errors,
            "using_cached_data": bool(cached_groups),
            "cache_age_minutes": max(ages, default=0.0),
            "last_successful_update_utc": max(verified_times, default=None),
            "production_using_cached_data": (
                production_result["using_cached_data"] if production_result else False
            ),
            "production_cache_age_minutes": (
                production_result["cache_age_minutes"] if production_result else None
            ),
            "production_last_successful_update_utc": (
                production_result["last_successful_update_utc"]
                if production_result else None
            ),
            "load_using_cached_data": (
                load_result["using_cached_data"] if load_result else False
            ),
            "load_cache_age_minutes": (
                load_result["cache_age_minutes"] if load_result else None
            ),
            "load_last_successful_update_utc": (
                load_result["last_successful_update_utc"]
                if load_result else None
            ),
        }
