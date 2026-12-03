"""ENTSO-E 14.1.B installed generation capacity for reported Swedish units.

This module is independent of the quarter-hourly production client.
Values are reported installed capacity, not guaranteed national totals.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import logging
from xml.etree import ElementTree as ET

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_URL, AREAS, PRODUCTION_TYPES

_LOGGER = logging.getLogger(__name__)
SWEDISH_AREAS = ("SE1", "SE2", "SE3", "SE4")
MAX_CONCURRENT_REQUESTS = 1
MAX_ATTEMPTS_PER_AREA = 3
REQUEST_TIMEOUT_SECONDS = 90
RETRY_DELAYS_SECONDS = (3, 8)
RETRYABLE_HTTP_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504, 599})

CAPACITY_GROUPS = {
    "nuclear": frozenset({"B14"}),
    "hydro": frozenset({"B11", "B12"}),
    "wind": frozenset({"B18", "B19"}),
}
CAPACITY_GROUPS["other"] = frozenset(PRODUCTION_TYPES).difference(
    *CAPACITY_GROUPS.values()
)


class InstalledCapacityError(Exception):
    """The installed-capacity dataset could not be collected reliably."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(node: ET.Element, name: str) -> ET.Element | None:
    return next((child for child in node if _local(child.tag) == name), None)


def _value(node: ET.Element, *path: str) -> str | None:
    for key in path:
        node = _child(node, key)
        if node is None:
            return None
    return node.text.strip() if node.text and node.text.strip() else None


def _datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_installed_capacity(
    payload: bytes, reference_time: datetime
) -> dict[str, tuple[str, float, str | None]]:
    """Select valid production-unit capacity records, keyed by unit EIC.

    This is distinct from the existing 15-minute generation timeseries parser.
    Any duplicate ID with inconsistent capacity or PSR type is rejected.
    """
    root = ET.fromstring(payload)
    if _local(root.tag) != "GL_MarketDocument" or _value(root, "type") != "A71":
        raise InstalledCapacityError("ENTSO-E did not return an A71 generation/load document")

    selected: dict[str, tuple[str, float, str | None]] = {}
    for series in root:
        if _local(series.tag) != "TimeSeries":
            continue
        unit_id = _value(series, "registeredResource.mRID")
        name = _value(series, "registeredResource.name")
        psr = _value(series, "MktPSRType", "psrType")
        if not unit_id or not psr:
            raise InstalledCapacityError("A71 series missing production-unit ID or PSR type")
        if psr not in PRODUCTION_TYPES:
            # In particular B25 = energy storage, not generation in this model.
            _LOGGER.debug("Ignoring non-generation A71 PSR type %s", psr)
            continue

        for period in series:
            if _local(period.tag) != "Period":
                continue
            start_s = _value(period, "timeInterval", "start")
            end_s = _value(period, "timeInterval", "end")
            if not start_s or not end_s:
                raise InstalledCapacityError("A71 period missing start/end")
            if not (_datetime(start_s) <= reference_time < _datetime(end_s)):
                continue

            quantities = []
            for point in period:
                if _local(point.tag) == "Point":
                    q = _value(point, "quantity")
                    if q is not None:
                        quantities.append(float(q))
            if not quantities:
                raise InstalledCapacityError("A71 period missing installed-capacity quantity")
            if any(q < 0 or q != quantities[0] for q in quantities):
                raise InstalledCapacityError("Conflicting A71 capacity points for one unit")
            unit = (psr, quantities[0], name)
            if unit_id in selected and selected[unit_id][:2] != unit[:2]:
                raise InstalledCapacityError("Conflicting A71 records for one unit")
            selected[unit_id] = unit
    if not selected:
        raise InstalledCapacityError("No valid reported production units for requested year")
    return selected


class InstalledCapacityClient:
    """Fetch independently from the regular ENTSO-E generation polling."""

    def __init__(self, session: ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def fetch_year(self, year: int) -> dict:
        # Mid-year selects the valid annual record even where UTC boundaries
        # differ by one hour from Swedish calendar boundaries.
        reference_time = datetime(year, 7, 1, tzinfo=timezone.utc)
        params_base = {
            "securityToken": self._api_key,
            "documentType": "A71",
            "processType": "A33",
            "periodStart": f"{year}01010000",
            "periodEnd": f"{year + 1}01010000",
        }
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

        async def fetch_area(area: str) -> tuple[str, dict]:
            params = {**params_base, "in_Domain": AREAS[area]}
            for attempt in range(1, MAX_ATTEMPTS_PER_AREA + 1):
                retryable = False
                try:
                    # Only the actual HTTP request holds a slot; retry sleeps do not.
                    async with semaphore:
                        async with self._session.get(
                            API_URL,
                            params=params,
                            timeout=ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
                        ) as response:
                            status = response.status
                            if status != 200:
                                retryable = status in RETRYABLE_HTTP_STATUSES
                                raise InstalledCapacityError(
                                    f"{area}: ENTSO-E HTTP {status}"
                                )
                            payload = await response.read()
                    units = parse_installed_capacity(payload, reference_time)
                    if attempt > 1:
                        _LOGGER.info(
                            "ENTSO-E installed capacity %s recovered on attempt %d",
                            area, attempt,
                        )
                    return area, units
                except (ClientError, asyncio.TimeoutError):
                    retryable = True
                    error = InstalledCapacityError(
                        f"{area}: ENTSO-E connection or timeout error"
                    )
                except InstalledCapacityError as exc:
                    error = exc
                except (ET.ParseError, ValueError):
                    error = InstalledCapacityError(
                        f"{area}: invalid ENTSO-E capacity XML"
                    )

                if not retryable or attempt == MAX_ATTEMPTS_PER_AREA:
                    raise error
                _LOGGER.warning(
                    "ENTSO-E installed capacity %s request failed (%s); "
                    "retry %d/%d in %d seconds",
                    area, error, attempt + 1, MAX_ATTEMPTS_PER_AREA,
                    RETRY_DELAYS_SECONDS[attempt - 1],
                )
                await asyncio.sleep(RETRY_DELAYS_SECONDS[attempt - 1])

            raise InstalledCapacityError(f"{area}: exhausted retry attempts")

        results = await asyncio.gather(*(fetch_area(area) for area in SWEDISH_AREAS))
        all_units: dict[str, tuple[str, float, str | None]] = {}
        for area, units in results:
            for unit_id, unit in units.items():
                if unit_id in all_units:
                    # Even matching duplicates are suspicious across bidding zones.
                    raise InstalledCapacityError(
                        f"Unit {unit_id} reported in multiple bidding zones"
                    )
                all_units[unit_id] = unit

        totals = defaultdict(float)
        counts = defaultdict(int)
        for psr, mw, _name in all_units.values():
            group = next(group for group, codes in CAPACITY_GROUPS.items() if psr in codes)
            totals[group] += mw
            counts[group] += 1

        return {
            "year": year,
            "capacity_mw": {group: round(totals[group], 2) for group in CAPACITY_GROUPS},
            "unit_counts": {group: counts[group] for group in CAPACITY_GROUPS},
            "total_mw": round(sum(totals.values()), 2),
            "unit_count": len(all_units),
            "reporting_scope": (
                "ENTSO-E 14.1.B: reported production units, "
                "not complete national installed capacity"
            ),
        }
