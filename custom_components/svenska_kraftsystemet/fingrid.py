
"""Fingrid Open Data client for Nordic grid frequency.

Distinguish transient retrieval failures from permanent API and
response validation errors.

API keys are sent only in the x-api-key request header, never in a URL or log.
"""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from aiohttp import ClientError, ClientSession, ClientTimeout

FINGRID_FREQUENCY_URL = "https://data.fingrid.fi/api/datasets/177/data/latest"
FINGRID_DATASET_ID = 177
FINGRID_TIMEOUT_SECONDS = 15

TRANSIENT_HTTP_STATUSES = frozenset({
    408, 425, 429, 500, 502, 503, 504, 599
})


class FingridAPIError(Exception):
    """A safe-to-log Fingrid retrieval or response validation error."""

    def __init__(
        self, message: str, *, retryable: bool = False
    ) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class FrequencyReading:
    """A reported frequency reading, including its original UTC timestamps."""

    value: float
    period_start_utc: datetime
    period_end_utc: datetime
    published_at_utc: datetime | None


def _parse_utc_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise FingridAPIError(f"Fingrid response has no valid {field}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise FingridAPIError(f"Fingrid response has invalid {field}") from None
    if parsed.tzinfo is None:
        raise FingridAPIError(f"Fingrid response has no timezone in {field}")
    return parsed.astimezone(timezone.utc)


def parse_frequency_response(payload: object) -> FrequencyReading:
    """Validate the newest row from Fingrid frequency dataset 177."""
    if not isinstance(payload, dict) or payload.get("datasetId") != FINGRID_DATASET_ID:
        raise FingridAPIError("Unexpected Fingrid dataset response")

    value = payload.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FingridAPIError("Fingrid frequency value is not numeric")
    value = float(value)
    if not math.isfinite(value) or not 45 <= value <= 55:
        raise FingridAPIError("Fingrid frequency value is outside validation bounds")

    start = _parse_utc_timestamp(payload.get("startTime"), "startTime")
    end = _parse_utc_timestamp(payload.get("endTime"), "endTime")
    if start >= end:
        raise FingridAPIError("Fingrid response has an invalid measurement period")

    modified = payload.get("modifiedAtUTC")
    published = (
        _parse_utc_timestamp(modified, "modifiedAtUTC")
        if modified is not None else None
    )

    return FrequencyReading(
        value=value,
        period_start_utc=start,
        period_end_utc=end,
        published_at_utc=published,
    )


class FingridClient:
    """Fetch the latest frequency reading using a shared HA aiohttp session."""

    def __init__(self, session: ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key.strip()
        if not self._api_key:
            raise ValueError("A Fingrid API key is required")

    async def fetch_latest_frequency(self) -> FrequencyReading:
        try:
            async with self._session.get(
                FINGRID_FREQUENCY_URL,
                headers={
                    "x-api-key": self._api_key,
                    "Accept": "application/json",
                },
                timeout=ClientTimeout(total=FINGRID_TIMEOUT_SECONDS),
            ) as response:
                if response.status != 200:
                    raise FingridAPIError(
                        f"Fingrid API returned HTTP {response.status}",
                        retryable=(
                            response.status in TRANSIENT_HTTP_STATUSES
                        ),
                    )
                payload = await response.json(content_type=None)

        except (ClientError, asyncio.TimeoutError):
            # Avoid logging exception details that might contain sensitive headers.
            raise FingridAPIError(
                "Fingrid connection or timeout error",
                retryable=True,
            ) from None

        except (ValueError, TypeError):
            raise FingridAPIError(
                "Fingrid returned invalid JSON"
            ) from None

        return parse_frequency_response(payload)
