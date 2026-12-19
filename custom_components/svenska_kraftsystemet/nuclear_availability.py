"""Reported Swedish nuclear availability from ENTSO-E, independent of production.

Use await NuclearAvailabilityClient(session, key).async_fetch() with the shared
aiohttp session. Inspect snapshot.reactors["ringhals_4"].status and .available_mw.
Do not persist a snapshot as current availability. Re-evaluate or refresh at
the next boundary and discard on failed refresh. All timestamps are aware UTC.
"""

from __future__ import annotations

import asyncio
import re
import zlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from io import BytesIO
from math import isfinite
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile

import aiohttp

API_URL = "https://web-api.tp.entsoe.eu/api"
SE3 = "10Y1001A1001A46L"
# Production-unit EICs from SE3 A77 documents. A80 uses the same parent IDs.
REACTORS = {
    "46WPU0000000015W": "forsmark_1",
    "46WPU0000000016U": "forsmark_2",
    "46WPU0000000017S": "forsmark_3",
    "46WPU00000000121": "ringhals_3",
    "46WPU0000000014Y": "ringhals_4",
    "46WPU0000000061P": "oskarshamn_3",
}
RESOURCE = "production_RegisteredResource."
GENERATOR = RESOURCE + "pSRType.powerSystemResources."
MAX_BODY = 4 * 1024 * 1024
MAX_XML = 1024 * 1024
MAX_TOTAL = 12 * MAX_XML
PAGE_SIZE = 200
UTC = timezone.utc


class AvailabilityError(Exception):
    """Sanitized data or transport error, safe for coordinator logs."""


@dataclass(frozen=True)
class Notice:
    document_type: str
    document_id: str
    revision: int
    published_utc: datetime
    reactor: str
    generator_id: str | None
    generator_name: str | None
    business_type: str
    reason: str | None
    nominal_mw: float | None
    available_mw: float
    start_utc: datetime
    end_utc: datetime


@dataclass(frozen=True)
class ReactorAvailability:
    # clear means only that no active restriction was found in the two feeds.
    status: str
    available_mw: float | None
    notices: tuple[Notice, ...]


@dataclass(frozen=True)
class Snapshot:
    as_of_utc: datetime
    reactors: dict[str, ReactorAvailability]
    errors: dict[str, str]
    next_change_utc: datetime | None


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise AvailabilityError("Timezone required")
    return value.astimezone(UTC)


def _required(node: ET.Element, path: str) -> str:
    fields = node.findall(path)
    if len(fields) != 1 or not (value := (fields[0].text or "").strip()):
        raise AvailabilityError(f"Missing or ambiguous {path}")
    return value


def _mw(text: str) -> float:
    value = float(text)
    if not isfinite(value) or not 0 <= value <= 10000:
        raise AvailabilityError("Invalid MW")
    return value


def _xml(data: bytes) -> ET.Element:
    if len(data) > MAX_XML:
        raise AvailabilityError("Oversized XML")
    text = data.decode("utf-8-sig")
    if "\x00" in text or "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise AvailabilityError("Unsupported XML")
    root = ET.fromstring(text)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    return root


def _documents(data: bytes) -> list[ET.Element]:
    if not data or len(data) > MAX_BODY:
        raise AvailabilityError("Empty or oversized response")
    if not data.startswith(b"PK"):
        root = _xml(data)
        if root.tag == "Acknowledgement_MarketDocument":
            if (_required(root, "Reason/code") == "999"
                    and _required(root, "Reason/text").lower().startswith("no matching data found")):
                return []
            raise AvailabilityError("ENTSO-E rejected the query")
        return [root]

    with ZipFile(BytesIO(data)) as archive:
        files = [f for f in archive.infolist() if not f.is_dir()]
        # A full page may omit later revisions. Fail closed instead of reporting clear.
        if not files or len(files) >= PAGE_SIZE:
            raise AvailabilityError("Empty or possibly truncated archive")
        if sum(f.file_size for f in files) > MAX_TOTAL:
            raise AvailabilityError("Oversized archive")
        roots = []
        for item in files:
            if (item.file_size > MAX_XML or item.flag_bits & 1
                    or item.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                    or not item.filename.lower().endswith(".xml")):
                raise AvailabilityError("Unsupported archive member")
            roots.append(_xml(archive.read(item)))
        return roots


def _segments(period: ET.Element, curve: str):
    start, end = (
        _utc(datetime.fromisoformat(_required(period, "timeInterval/" + key)))
        for key in ("start", "end")
    )
    match = re.fullmatch(r"PT([1-9][0-9]*)([HMS])", _required(period, "resolution"))
    if not match or end <= start or curve not in ("A01", "A03"):
        raise AvailabilityError("Unsupported period or curve")
    step = timedelta(seconds=int(match[1]) * {"H": 3600, "M": 60, "S": 1}[match[2]])
    points = sorted(
        (int(_required(p, "position")), _mw(_required(p, "quantity")))
        for p in period.findall("Point")
    )
    if not points or points[0][0] != 1:
        raise AvailabilityError("Incomplete curve")
    for index, (pos, mw) in enumerate(points):
        left = start + (pos - 1) * step
        right = end
        if index + 1 < len(points):
            right = start + (points[index + 1][0] - 1) * step
        if not left < right <= end or (curve == "A01" and right - left != step):
            raise AvailabilityError("Invalid position or missing interval")
        yield left, right, mw


def _series(ts: ET.Element, kind: str, doc: str, rev: int, published: datetime):
    if _required(ts, "biddingZone_Domain.mRID") != SE3:
        raise AvailabilityError("Unexpected bidding zone")
    eic = _required(ts, RESOURCE + "mRID")
    if _required(ts, RESOURCE + "pSRType.psrType") != "B14":
        if eic in REACTORS:
            raise AvailabilityError("Conflicting reactor type")
        return
    if eic not in REACTORS or _required(ts, "quantity_Measure_Unit.name") != "MAW":
        raise AvailabilityError("Unknown reactor or unit")
    generator_id = generator_name = None
    if kind == "A80":
        generator_id = _required(ts, GENERATOR + "mRID")
        generator_name = ts.findtext(GENERATOR + "name") or generator_id
    nominal = None
    node = ts.find(GENERATOR + "nominalP")
    if node is not None:
        nominal = _mw(node.text or "")
        if node.get("unit", "MAW") != "MAW" or nominal <= 0:
            raise AvailabilityError("Invalid nominal power")
    periods = ts.findall("Available_Period")
    if not periods:
        raise AvailabilityError("Missing availability period")
    for period in periods:
        for start, end, mw in _segments(period, _required(ts, "curveType")):
            if nominal is not None and mw > nominal:
                raise AvailabilityError("Availability exceeds reported nominal power")
            yield Notice(
                kind, doc, rev, published, REACTORS[eic], generator_id, generator_name,
                _required(ts, "businessType"), ts.findtext("Reason/text"), nominal,
                mw, start, end,
            )


def parse_response(data: bytes, kind: str) -> tuple[Notice, ...]:
    """Parse a complete response. Resolve revisions before filtering by time."""
    if kind not in ("A77", "A80"):
        raise AvailabilityError("Unsupported document type")
    try:
        latest: dict[str, tuple[int, ET.Element]] = {}
        for root in _documents(data):
            if root.tag != "Unavailability_MarketDocument" or _required(root, "type") != kind:
                raise AvailabilityError("Unexpected document")
            doc = _required(root, "mRID")
            rev = int(_required(root, "revisionNumber"))
            if rev < 1:
                raise AvailabilityError("Invalid revision")
            previous = latest.get(doc)
            if previous is None or rev > previous[0]:
                latest[doc] = (rev, root)
            elif rev == previous[0] and ET.tostring(root) != ET.tostring(previous[1]):
                raise AvailabilityError("Conflicting document revision")

        notices = []
        for doc, (rev, root) in latest.items():
            status = "A05" if root.find("docStatus") is None else _required(root, "docStatus/value")
            if status in ("A09", "A13"):
                continue
            if status != "A05" or not root.findall("TimeSeries"):
                raise AvailabilityError("Unknown status or missing series")
            published = _utc(datetime.fromisoformat(_required(root, "createdDateTime")))
            for ts in root.findall("TimeSeries"):
                notices.extend(_series(ts, kind, doc, rev, published))
        return tuple(notices)
    except (ValueError, OverflowError, ET.ParseError, BadZipFile, OSError,
            EOFError, NotImplementedError, zlib.error):
        raise AvailabilityError("Invalid ENTSO-E response") from None


def evaluate(notices: tuple[Notice, ...], now: datetime) -> ReactorAvailability:
    """Evaluate one reactor. Never add generator outages to reactor losses."""
    now = _utc(now)
    active = tuple(n for n in notices if n.start_utc <= now < n.end_utc)
    if len({n.reactor for n in active}) > 1:
        raise AvailabilityError("Mixed reactors")
    values = {n.available_mw for n in active if n.document_type == "A77"}
    if len(values) > 1:
        return ReactorAvailability("conflict", None, active)
    mw = next(iter(values), None)
    if mw == 0:
        status = "outage"
    elif mw is not None:
        status = "reported"
    elif active:
        status = "generator_report"
    else:
        status = "clear"
    return ReactorAvailability(status, mw, active)


class NuclearAvailabilityClient:
    """Use the integration's existing session and ENTSO-E key. No own polling."""

    def __init__(self, session: aiohttp.ClientSession, key: str) -> None:
        if not key.strip():
            raise AvailabilityError("Missing API key")
        self._session = session
        self._key = key.strip()

    async def _fetch(self, kind: str, now: datetime) -> tuple[Notice, ...]:
        params = {
            "securityToken": self._key,
            "documentType": kind,
            "biddingZone_Domain": SE3,
            "periodStart": (now - timedelta(days=7)).strftime("%Y%m%d%H%M"),
            "periodEnd": (now + timedelta(days=7)).strftime("%Y%m%d%H%M"),
        }
        try:
            async with self._session.get(
                API_URL, params=params, timeout=aiohttp.ClientTimeout(total=60),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    raise AvailabilityError(f"ENTSO-E HTTP {response.status}")
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    if len(body) + len(chunk) > MAX_BODY:
                        raise AvailabilityError("Oversized response")
                    body.extend(chunk)
        except (aiohttp.ClientError, OSError, TimeoutError):
            raise AvailabilityError("ENTSO-E connection failed") from None
        return await asyncio.to_thread(parse_response, bytes(body), kind)

    async def async_fetch(self, now: datetime | None = None) -> Snapshot:
        """Return both feeds, keeping partial evidence but never a false clear."""
        query_time = _utc(now or datetime.now(UTC))
        errors = {}
        notices = []
        for kind in ("A77", "A80"):
            try:
                notices.extend(await self._fetch(kind, query_time))
            except AvailabilityError as exc:
                errors[kind] = str(exc)
        as_of = _utc(now or datetime.now(UTC))
        reactors = {}
        for key in REACTORS.values():
            result = evaluate(tuple(n for n in notices if n.reactor == key), as_of)
            if errors and not result.notices:
                result = ReactorAvailability("unknown", None, ())
            reactors[key] = result
        boundary = min(
            (t for n in notices for t in (n.start_utc, n.end_utc) if t > as_of),
            default=None,
        )
        return Snapshot(as_of, reactors, errors, boundary)
