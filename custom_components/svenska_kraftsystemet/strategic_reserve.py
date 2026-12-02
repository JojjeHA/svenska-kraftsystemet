"""Experimental Karlshamn G2 strategic-reserve UMM diagnostics.

Independent of nuclear UMM and generation coordinators. A G2 UMM about a
production outage, standby, or market availability is NOT proof that the
strategic reserve has been activated. This module never infers activation.
"""
from __future__ import annotations

import asyncio
import html
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)
RSS_URL = "https://ummrss.nordpoolgroup.com/messages/"
SE4_EIC = "10Y1001A1001A47J"
SYDKRAFT_PARTICIPANT = "A0002764O.SE"
G2_EIC = "46WGU0000000018W"  # From observed G2 production UMM; verify in live messages.
G2_PLANT_EIC = "46WPU0000000005Z"
LOCAL_TZ = ZoneInfo("Europe/Stockholm")
CONTRACTS = ((
    datetime(2026, 11, 16, tzinfo=LOCAL_TZ),
    datetime(2027, 3, 16, tzinfo=LOCAL_TZ),  # exclusive; covers 15 March
    330,
),)
POLL_INTERVAL = timedelta(minutes=5)
REQUEST_TIMEOUT = ClientTimeout(total=20)
MAX_BYTES = 3_000_000
LIMIT = 500


def contract_at(now: datetime) -> tuple[bool, int]:
    now = now.astimezone(LOCAL_TZ)
    for start, stop, capacity in CONTRACTS:
        if start <= now < stop:
            return True, capacity
    return False, 0


class _Tables(HTMLParser):
    """Read HTML tables within the RSS item's description."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self.depth = 0
        self.rows: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.depth += 1
            if self.depth == 1:
                self.rows = []
        elif self.depth == 1 and tag == 'tr':
            self.row = []
        elif self.depth == 1 and tag in ('td', 'th'):
            self.cell = []
        elif tag == 'br' and self.cell is not None:
            self.cell.append(' ')

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            if self.row is not None:
                self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            if self.rows is not None and self.row:
                self.rows.append(self.row)
            self.row = None
        elif tag == 'table' and self.depth:
            self.depth -= 1
            if self.depth == 0 and self.rows is not None:
                self.tables.append(self.rows)
                self.rows = None


def _normalize(s: str) -> str:
    return ' '.join(html.unescape(s).casefold().replace('-', ' ').split())


def _g2_text(s: str) -> bool:
    # Match G2/Unit 2 only in the context of Karlshamn (not Öresundsverket).
    value = _normalize(s)
    return bool(re.search(r'karlshamn|karshamn', value) and
                re.search(r'\b(?:g\s*2|unit\s*2|block\s*2)\b', value))


def _read_message(item) -> dict | None:
    title = item.findtext('title') or ''
    description = item.findtext('description') or ''
    reader = _Tables()
    reader.feed(description)
    metadata: dict[str, str] = {}
    g2_unit = False
    unit_summary = None
    for table in reader.tables:
        if not table:
            continue
        header = [str(x).strip().casefold() for x in table[0]]
        if 'unit eic' in header and 'unit name' in header:
            cols = {key: i for i, key in enumerate(header)}
            for row in table[1:]:
                field = lambda name: row[cols[name]] if name in cols and cols[name] < len(row) else ''
                eic = field('unit eic').upper()
                name = field('unit name')
                if (eic == G2_EIC or _g2_text(name)) and field('area').upper() == 'SE4':
                    g2_unit = True
                    unit_summary = {
                        'name': name, 'eic': eic,
                        'installed_capacity': field('installed capacity'),
                        'available_capacity': field('available capacity'),
                        'unavailable_capacity': field('unavailable capacity'),
                        'from': field('from'), 'to': field('to'),
                    }
        else:
            for row in table:
                if len(row) >= 2 and row[0].strip().endswith(':'):
                    metadata[row[0].strip().rstrip(':').casefold()] = row[1].strip()
    remarks = metadata.get('remarks', '')
    market_text = ' '.join((title, remarks))
    publisher = metadata.get('publisher', '')
    if not g2_unit:
        # Market-info UMMs may not contain production units or EICs.
        # Require explicit G2 name AND Sydkraft publisher AND SE4 context.
        if not (_g2_text(market_text)
                and 'sydkraft thermal power' in publisher.casefold()
                and ('SE4' in (metadata.get('areas', '').upper()) or 'SE4' in title.upper())):
            return None
    guid = item.findtext('guid') or ''
    match = re.fullmatch(r'(.+?)_(\d+)', guid)
    message_id, revision = (match.group(1), int(match.group(2))) if match else (guid, 0)
    return {
        'id': message_id, 'revision': revision,
        'title': title, 'url': item.findtext('link') or None,
        'published': item.findtext('pubDate') or None,
        'status': metadata.get('status', ''),
        'publisher': publisher, 'remarks': remarks,
        'event_start': metadata.get('event start') or unit_summary and unit_summary['from'],
        'event_stop': metadata.get('event stop') or unit_summary and unit_summary['to'],
        'unit': unit_summary,
        'type': 'production' if g2_unit else 'market_information',
    }


def parse_g2_feed(payload: bytes) -> tuple[list[dict], bool]:
    if len(payload) > MAX_BYTES:
        raise ValueError('UMM feed too large')
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise ValueError('Invalid UMM RSS XML') from exc
    if root.tag != 'rss':
        raise ValueError('Not an RSS feed')
    items = root.findall('./channel/item')
    messages = [m for item in items if (m := _read_message(item)) is not None]
    return messages, len(items) >= LIMIT


def build_url(now: datetime, participant: bool) -> str:
    now = now.astimezone(timezone.utc)
    iso = lambda date: date.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    params = [('areas', SE4_EIC)]
    if participant:
        params.append(('marketParticipants', SYDKRAFT_PARTICIPANT))
    params.extend([
        ('publicationStartDate', '1969-12-31T23:00:00.000Z'),
        ('eventStartDate', iso(now-timedelta(days=7))),
        ('eventStopDate', iso(now+timedelta(days=7))),
        ('limit', str(LIMIT)),
    ])
    return RSS_URL + '?' + urlencode(params)


class StrategicReserveCoordinator(DataUpdateCoordinator[dict]):
    """Two independent UMM searches, conservative state and diagnostics."""
    def __init__(self, hass, session: ClientSession):
        super().__init__(hass, logger=_LOGGER,
                         name='Strategisk reserv – Karlshamn G2',
                         update_interval=POLL_INTERVAL)
        self._session = session
        active, capacity = contract_at(datetime.now(timezone.utc))
        self.async_set_updated_data({
            'state': 'Okänd' if active else 'Utanför avtalsperiod',
            'contract_active': active, 'contracted_mw': capacity,
            'messages': [], 'last_fetch_utc': None,
            'possibly_incomplete': None, 'source_errors': [],
        })

    async def _fetch(self, now, participant):
        async with self._session.get(
            build_url(now, participant), timeout=REQUEST_TIMEOUT,
            headers={'Accept': 'application/rss+xml, application/xml, text/xml'},
        ) as response:
            response.raise_for_status()
            return parse_g2_feed(await response.read())

    async def _async_update_data(self):
        now = datetime.now(timezone.utc)
        active, capacity = contract_at(now)
        results = await asyncio.gather(self._fetch(now, True), self._fetch(now, False),
                                       return_exceptions=True)
        combined: dict[str, dict] = {}
        errors = []
        truncated = False
        for label, result in zip(('sydkraft', 'se4'), results):
            if isinstance(result, Exception):
                errors.append(f'{label}: {type(result).__name__}')
                _LOGGER.warning('G2 UMM diagnostics %s failed: %s', label, result)
                continue
            messages, is_truncated = result
            truncated |= is_truncated
            for msg in messages:
                current = combined.get(msg['id'])
                if current is None or msg['revision'] > current['revision']:
                    combined[msg['id']] = msg
        if len(errors) == len(results):
            raise UpdateFailed('Both G2 UMM feeds failed')
        from email.utils import parsedate_to_datetime
        def publication(m):
            try:
                return parsedate_to_datetime(m['published']).timestamp()
            except (TypeError, ValueError, IndexError):
                return 0
        messages = sorted(combined.values(), key=publication, reverse=True)
        # No inferred activation or deactivation. State classification requires
        # a separately verified real UMM example with explicit semantics.
        return {
            'state': 'Okänd' if active else 'Utanför avtalsperiod',
            'contract_active': active, 'contracted_mw': capacity,
            'messages': messages[:20], 'last_fetch_utc': now.isoformat(),
            'possibly_incomplete': truncated or bool(errors),
            'source_errors': errors,
        }
