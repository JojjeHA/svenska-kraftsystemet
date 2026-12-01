"""Measured reactor generation published by Vattenfall and OKG.

Independent of Nord Pool UMM capacity/availability and ENTSO-E generation.
Vattenfall embeds JSON in its HTML; OKG publishes JSON from a Netlify function.
These are public website data sources, not contracted/stable public APIs.
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)
POLL_INTERVAL = timedelta(minutes=5)
MAX_MEASUREMENT_AGE = timedelta(minutes=30)
FUTURE_TOLERANCE = timedelta(minutes=3)
REQUEST_TIMEOUT = ClientTimeout(total=15)
LOCAL_TZ = ZoneInfo("Europe/Stockholm")

# A browser-style User-Agent resolved HTTP 403 for both Vattenfall pages
# in a standalone curl test. This is still experimental in Home Assistant.
VATTENFALL_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/158.0.0.0 Safari/537.36"
    ),
}

URLS = {
    "Forsmark": "https://karnkraft.vattenfall.se/forsmark/produktion/",
    "Ringhals": "https://karnkraft.vattenfall.se/ringhals/",
    "Oskarshamn": "https://okg.se/.netlify/functions/getReactorOutput",
}
UNITS = {
    "F1": "forsmark_1", "F2": "forsmark_2", "F3": "forsmark_3",
    "R3": "ringhals_3", "R4": "ringhals_4", "O3": "oskarshamn_3",
}
PLANT_UNITS = {
    "Forsmark": ("F1", "F2", "F3"),
    "Ringhals": ("R3", "R4"),
    "Oskarshamn": ("O3",),
}


@dataclass(frozen=True)
class GenerationReading:
    mw: float
    measured_at: datetime  # timezone-aware UTC
    source: str
    url: str
    percent: float | None = None
    received_at: datetime | None = None


def _utc_iso(value: str) -> datetime:
    """Parse ISO-8601 timestamp that explicitly has timezone information."""
    if not isinstance(value, str):
        raise ValueError("Missing timestamp")
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if date.tzinfo is None:
        raise ValueError("Timestamp has no timezone")
    return date.astimezone(timezone.utc)


def _mw(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError("Generation is not numeric")
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 2000:
        raise ValueError("Generation outside plausible single-reactor range")
    return number


def _fresh(measured: datetime, now: datetime) -> bool:
    age = now - measured
    return -FUTURE_TOLERANCE <= age <= MAX_MEASUREMENT_AGE


class _JsonDataParser(HTMLParser):
    """Collect only in-page JSON script nodes tagged data-json-data."""

    def __init__(self) -> None:
        super().__init__()
        self._capture = False
        self._parts: list[str] = []
        self.json_blobs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            attributes = dict(attrs)
            self._capture = (
                attributes.get("type") == "application/json"
                and "data-json-data" in attributes
            )
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._capture:
            self.json_blobs.append("".join(self._parts))
            self._capture = False
            self._parts = []


def parse_vattenfall(html: str, plant: str, *, now: datetime | None = None) -> dict[str, GenerationReading]:
    if plant not in ("Forsmark", "Ringhals"):
        raise ValueError("Unexpected Vattenfall site")
    now = now or datetime.now(timezone.utc)
    parser = _JsonDataParser()
    parser.feed(html)
    expected = set(PLANT_UNITS[plant])
    for blob in parser.json_blobs:
        try:
            data = json.loads(blob)
        except (TypeError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("powerPlant") != plant:
            continue
        measured = _utc_iso(data.get("timestamp"))
        if not _fresh(measured, now):
            raise ValueError(f"{plant} measurement is stale or in the future")
        items = data.get("blockProductionDataList")
        if not isinstance(items, list):
            raise ValueError("Missing block production list")
        result: dict[str, GenerationReading] = {}
        for item in items:
            if not isinstance(item, dict) or item.get("name") not in expected:
                continue
            name = item["name"]
            if name in result or item.get("unit") != "MW":
                raise ValueError("Duplicate block or invalid unit")
            percent = item.get("percent")
            if percent is not None:
                if isinstance(percent, bool) or not isinstance(percent, (float, int)) or not math.isfinite(percent):
                    raise ValueError("Invalid percent")
                percent = float(percent)
            result[name] = GenerationReading(
                mw=_mw(item.get("production")), measured_at=measured,
                source="Vattenfall", url=URLS[plant], percent=percent,
            )
        if set(result) != expected:
            raise ValueError(f"Incomplete {plant} response")
        return {UNITS[unit]: reading for unit, reading in result.items()}
    raise ValueError(f"No {plant} JSON production data in HTML")


def parse_okg(payload: object, *, now: datetime | None = None) -> dict[str, GenerationReading]:
    now = now or datetime.now(timezone.utc)
    if not isinstance(payload, dict):
        raise ValueError("OKG response is not an object")
    received = _utc_iso(payload.get("timestamp"))
    date_text = payload.get("valueDate")
    if not isinstance(date_text, str):
        raise ValueError("Missing OKG valueDate")
    local_date = datetime.fromisoformat(date_text)
    if local_date.tzinfo is None:
        # OKG gives local Swedish wall time separately from its UTC API timestamp.
        local_date = local_date.replace(tzinfo=LOCAL_TZ)
    measured = local_date.astimezone(timezone.utc)
    # A fresh HTTP response must not hide a frozen historical production value.
    if not _fresh(measured, now) or not _fresh(received, now):
        raise ValueError("OKG measurement or publication is stale")
    if abs((received - measured).total_seconds()) > MAX_MEASUREMENT_AGE.total_seconds():
        raise ValueError("OKG measurement and publication times disagree")
    return {
        "oskarshamn_3": GenerationReading(
            mw=_mw(payload.get("value")), measured_at=measured,
            source="OKG", url=URLS["Oskarshamn"], received_at=received,
        )
    }


class ReactorGenerationCoordinator(DataUpdateCoordinator[dict]):
    """Poll independent plants; failure of one never hides the other five."""

    def __init__(self, hass, session: ClientSession) -> None:
        super().__init__(hass, logger=_LOGGER,
                         name="Svenska kraftsystemet – reaktorproduktion",
                         update_interval=POLL_INTERVAL)
        self._session = session
        self.async_set_updated_data({"reactors": {key: None for key in UNITS.values()}})

    async def _load_plant(self, plant: str) -> dict[str, GenerationReading]:
        url = URLS[plant]
        headers = (
            {"Accept": "application/json"}
            if plant == "Oskarshamn"
            else VATTENFALL_HEADERS
        )
        async with self._session.get(url, timeout=REQUEST_TIMEOUT, headers=headers) as response:
            response.raise_for_status()
            if plant == "Oskarshamn":
                return parse_okg(await response.json(content_type=None))
            return parse_vattenfall(await response.text(), plant)

    async def _async_update_data(self) -> dict:
        results = await asyncio.gather(
            *(self._load_plant(plant) for plant in PLANT_UNITS),
            return_exceptions=True,
        )
        reactors = {key: None for key in UNITS.values()}
        errors: dict[str, str] = {}
        for plant, result in zip(PLANT_UNITS, results):
            if isinstance(result, Exception):
                errors[plant] = type(result).__name__
                _LOGGER.warning("Reactor production from %s unavailable: %s", plant, result)
            else:
                reactors.update(result)
        return {"reactors": reactors, "errors": errors}
