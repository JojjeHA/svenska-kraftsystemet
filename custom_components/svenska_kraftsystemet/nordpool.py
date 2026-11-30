"""Standalone Nord Pool UMM RSS reader (not yet connected to Home Assistant).

The feed contains published *availability messages*, not measured generation.
An absent message must never be interpreted as proof of full production.

This first version deliberately returns the individual messages and production
units rather than inferring a reactor's current operating status. RSS results
can be limited, cancelled, revised, or missing older ongoing events.
"""

from __future__ import annotations

import asyncio
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode

from aiohttp import ClientError, ClientSession, ClientTimeout

_LOGGER = logging.getLogger(__name__)
RSS_URL = "https://ummrss.nordpoolgroup.com/messages/"
REQUEST_TIMEOUT = 20
MAX_RESPONSE_BYTES = 3_000_000
MAX_FEED_ITEMS = 1000

# Swedish bidding zones, verified against ENTSO-E's existing area mapping.
SWEDISH_AREA_CODES = (
    "10Y1001A1001A44P",  # SE1
    "10Y1001A1001A45N",  # SE2
    "10Y1001A1001A46L",  # SE3
    "10Y1001A1001A47J",  # SE4
)
SWEDISH_AREAS = frozenset({"SE1", "SE2", "SE3", "SE4"})

# These are the two participants selected in the user's RSS test.
# They MUST NOT be interpreted as a complete list of Swedish nuclear operators.
TEST_MARKET_PARTICIPANTS = ("A00090512.SE", "A0007502C.DE")


class NordPoolRSSException(Exception):
    """Safe-to-log failure fetching or parsing the UMM feed."""


@dataclass(frozen=True)
class ProductionUnit:
    """Reported capacity during the period described by the UMM."""

    name: str
    eic: str | None
    area: str
    fuel_type: str
    installed_mw: float | None
    available_mw: float | None
    unavailable_mw: float | None
    start_text: str | None
    stop_text: str | None


@dataclass(frozen=True)
class NordPoolMessage:
    """One UMM revision, as published in RSS."""

    message_id: str
    revision: int
    title: str
    url: str | None
    published_rss: str | None
    status: str | None
    unavailability_type: str | None
    reason_code: str | None
    reason: str | None
    remarks: str | None
    publisher: str | None
    units: tuple[ProductionUnit, ...]


@dataclass(frozen=True)
class NordPoolFeed:
    """Parsed messages; truncated feeds must not be treated as complete."""

    messages: tuple[NordPoolMessage, ...]
    possibly_truncated: bool


class _TableReader(HTMLParser):
    """Extract rows from HTML tables embedded in RSS description text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._table_depth = 0
        self._rows: list[list[str]] | None = None
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table":
            self._table_depth += 1
            if self._table_depth == 1:
                self._rows = []
        elif self._table_depth == 1 and tag == "tr":
            self._row = []
        elif self._table_depth == 1 and tag in ("th", "td"):
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append("\n")

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("th", "td") and self._cell is not None:
            if self._row is not None:
                self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._rows is not None and self._row:
                self._rows.append(self._row)
            self._row = None
        elif tag == "table" and self._table_depth:
            self._table_depth -= 1
            if self._table_depth == 0 and self._rows is not None:
                self.tables.append(self._rows)
                self._rows = None


def _capacity_mw(value: str | None) -> float | None:
    if not value:
        return None
    text = value.replace("\u00a0", " ").strip()
    match = re.fullmatch(r"([+-]?[\d\s.,]+)\s*MW", text, re.IGNORECASE)
    if not match:
        return None
    number = match.group(1).replace(" ", "")
    # Nord Pool's examples use integer MW; support decimal comma and dot.
    if "," in number and "." in number:
        number = number.replace(",", "") if number.rfind(".") > number.rfind(",") else number.replace(".", "").replace(",", ".")
    elif "," in number:
        number = number.replace(",", ".")
    try:
        return float(number)
    except ValueError:
        return None


def _message_id_and_revision(guid: str) -> tuple[str, int]:
    matched = re.fullmatch(r"([0-9a-fA-F-]{36})_(\d+)", guid.strip())
    if matched:
        return matched.group(1).lower(), int(matched.group(2))
    # Unknown ID format: preserve it rather than fabricating a revision.
    return guid.strip(), 0


def _description_data(description: str) -> tuple[dict[str, str], tuple[ProductionUnit, ...]]:
    # ElementTree already decodes XML entities in <description> for us.
    reader = _TableReader()
    reader.feed(description)
    metadata: dict[str, str] = {}
    units: list[ProductionUnit] = []

    for table in reader.tables:
        if not table:
            continue
        header = [cell.lower().strip() for cell in table[0]]
        if "unit eic" in header and "fuel type" in header:
            columns = {name: idx for idx, name in enumerate(header)}
            for row in table[1:]:
                def field(name: str) -> str:
                    index = columns.get(name)
                    return row[index] if index is not None and index < len(row) else ""

                if field("fuel type").casefold() != "nuclear":
                    continue
                area = field("area").upper()
                if area not in SWEDISH_AREAS:
                    continue
                units.append(ProductionUnit(
                    name=field("unit name"),
                    eic=field("unit eic") or None,
                    area=area,
                    fuel_type=field("fuel type"),
                    installed_mw=_capacity_mw(field("installed capacity")),
                    available_mw=_capacity_mw(field("available capacity")),
                    unavailable_mw=_capacity_mw(field("unavailable capacity")),
                    start_text=field("from") or None,
                    stop_text=field("to") or None,
                ))
        else:
            for row in table:
                if len(row) >= 2 and row[0].strip().endswith(":"):
                    metadata[row[0].strip().rstrip(":").casefold()] = row[1].strip()

    return metadata, tuple(units)


def parse_nordpool_rss(content: bytes) -> NordPoolFeed:
    """Return Swedish nuclear UMMs from an RSS document, unaggregated.

    Does not infer any current plant state, including for plants omitted by RSS.
    """
    if len(content) > MAX_RESPONSE_BYTES:
        raise NordPoolRSSException("Nord Pool RSS response is too large")
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        raise NordPoolRSSException("Nord Pool returned invalid RSS XML") from None
    if root.tag != "rss":
        raise NordPoolRSSException("Nord Pool response is not RSS")
    items = root.findall("./channel/item")
    result: list[NordPoolMessage] = []
    for item in items:
        title = item.findtext("title", default="")
        description = item.findtext("description", default="")
        metadata, units = _description_data(description)
        if not units:
            continue
        # Only production outages. Exclude 'other market information'.
        if "unavailability of electricity facilities" not in title.casefold() or "production" not in title.casefold():
            continue
        message_id, revision = _message_id_and_revision(item.findtext("guid", default=""))
        result.append(NordPoolMessage(
            message_id=message_id,
            revision=revision,
            title=title,
            url=item.findtext("link"),
            published_rss=item.findtext("pubDate"),
            status=metadata.get("status"),
            unavailability_type=metadata.get("type of unavailability"),
            reason_code=metadata.get("reason code"),
            reason=metadata.get("reason for the unavailability"),
            remarks=metadata.get("remarks"),
            publisher=metadata.get("publisher"),
            units=units,
        ))
    return NordPoolFeed(messages=tuple(result), possibly_truncated=len(items) >= MAX_FEED_ITEMS)


class NordPoolRSSClient:
    """Read filtered UMM RSS with a shared Home Assistant aiohttp session."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session

    @staticmethod
    def build_url(now: datetime | None = None) -> str:
        """Use a moving event window, not the fixed dates of the exported link.

        Includes long outages started within the past year and future revisions.
        This is a discovery window, NOT a guarantee of exhaustive coverage.
        """
        instant = now or datetime.now(timezone.utc)
        if instant.tzinfo is None:
            raise ValueError("now must be timezone-aware")
        instant = instant.astimezone(timezone.utc)

        def iso(dt: datetime) -> str:
            return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")

        params: list[tuple[str, str]] = [
            *(('areas', code) for code in SWEDISH_AREA_CODES),
            *(('marketParticipants', code) for code in TEST_MARKET_PARTICIPANTS),
            ('publicationStartDate', '1969-12-31T23:00:00.000Z'),
            ('eventStartDate', iso(instant - timedelta(days=365))),
            ('eventStopDate', iso(instant + timedelta(days=365))),
            ('limit', str(MAX_FEED_ITEMS)),
        ]
        return RSS_URL + '?' + urlencode(params)

    async def fetch_messages(self) -> NordPoolFeed:
        """Fetch the latest RSS snapshot; never log the full URL or body."""
        try:
            async with self._session.get(
                self.build_url(), timeout=ClientTimeout(total=REQUEST_TIMEOUT),
                headers={"Accept": "application/rss+xml, application/xml, text/xml"},
            ) as response:
                if response.status != 200:
                    raise NordPoolRSSException(f"Nord Pool RSS returned HTTP {response.status}")
                content = await response.read()
        except (ClientError, asyncio.TimeoutError):
            raise NordPoolRSSException("Nord Pool RSS connection or timeout error") from None
        return parse_nordpool_rss(content)
