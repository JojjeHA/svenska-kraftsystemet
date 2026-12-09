
"""Statnett API client for Nordic grid frequency."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from aiohttp import ClientError, ClientSession, ClientTimeout


STATNETT_FREQUENCY_URL = (
    "https://driftsdata.statnett.no/restapi/Frequency/BySecond"
)

STATNETT_TIMEOUT_SECONDS = 15
STATNETT_LOOKBACK_MINUTES = 3
STATNETT_PERIOD_TICK_MS = 1000

TRANSIENT_HTTP_STATUSES = frozenset({
    408, 425, 429, 500, 502, 503, 504, 599
})


class StatnettAPIError(Exception):
    """A safe-to-log Statnett retrieval or validation error."""

    def __init__(
        self, message: str, *, retryable: bool = False
    ) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class FrequencyReading:
    """A published frequency reading with source timestamps."""

    value: float
    period_start_utc: datetime
    period_end_utc: datetime
    published_at_utc: datetime | None = None


def _parse_utc_timestamp(
    value: object, field: str
) -> datetime:
    """Convert a Unix timestamp in milliseconds to UTC."""

    if type(value) not in (int, float) or value <= 0:
        raise StatnettAPIError(
            f"Statnett response has invalid {field}"
        )

    if isinstance(value, float) and (
        not math.isfinite(value)
        or not value.is_integer()
    ):
        raise StatnettAPIError(
            f"Statnett response has invalid {field}"
        )

    try:
        return datetime.fromtimestamp(
            value / 1000,
            tz=timezone.utc,
        )
    except (ValueError, OverflowError, OSError):
        raise StatnettAPIError(
            f"Statnett response has invalid {field}"
        ) from None


def parse_frequency_response(
    payload: object,
) -> FrequencyReading:
    """Validate a Statnett time series and extract its latest value."""

    if not isinstance(payload, dict):
        raise StatnettAPIError(
            "Unexpected Statnett response"
        )

    start_ms = payload.get("StartPointUTC")
    end_ms = payload.get("EndPointUTC")
    tick_ms = payload.get("PeriodTickMs")
    measurements = payload.get("Measurements")

    start = _parse_utc_timestamp(
        start_ms, "StartPointUTC"
    )
    end = _parse_utc_timestamp(
        end_ms, "EndPointUTC"
    )

    if start > end:
        raise StatnettAPIError(
            "Statnett response has an invalid measurement period"
        )

    if (
        type(tick_ms) is not int
        or tick_ms != STATNETT_PERIOD_TICK_MS
    ):
        raise StatnettAPIError(
            "Statnett response has an unexpected measurement interval"
        )

    if not isinstance(measurements, list) or not measurements:
        raise StatnettAPIError(
            "Statnett response contains no measurements",
            retryable=True,
        )

    duration_ms = end_ms - start_ms

    if duration_ms % tick_ms != 0:
        raise StatnettAPIError(
            "Statnett measurement timestamps are not aligned"
        )

    expected_count = duration_ms // tick_ms + 1

    if len(measurements) != expected_count:
        raise StatnettAPIError(
            "Statnett measurement count does not match timestamps"
        )

    value = measurements[-1]

    if isinstance(value, bool) or not isinstance(
        value, (int, float)
    ):
        raise StatnettAPIError(
            "Statnett frequency value is not numeric"
        )

    try:
        value = float(value)
    except (ValueError, OverflowError):
        raise StatnettAPIError(
            "Statnett frequency value is invalid"
        ) from None

    if not math.isfinite(value) or not 45 <= value <= 55:
        raise StatnettAPIError(
            "Statnett frequency value is outside validation bounds"
        )

    return FrequencyReading(
        value=value,
        period_start_utc=end,
        period_end_utc=end,
        published_at_utc=None,
    )


class StatnettClient:
    """Fetch Nordic grid frequency using a shared HA aiohttp session."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session

    async def fetch_latest_frequency(self) -> FrequencyReading:
        """Fetch the latest published frequency measurement."""

        now = datetime.now(timezone.utc)

        from_time = (
            now - timedelta(minutes=STATNETT_LOOKBACK_MINUTES)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

        try:
            async with self._session.get(
                STATNETT_FREQUENCY_URL,
                params={"From": from_time},
                headers={
                    "Accept": "application/json",
                },
                timeout=ClientTimeout(
                    total=STATNETT_TIMEOUT_SECONDS
                ),
            ) as response:

                if response.status != 200:
                    raise StatnettAPIError(
                        f"Statnett API returned HTTP {response.status}",
                        retryable=(
                            response.status in TRANSIENT_HTTP_STATUSES
                        ),
                    )

                payload = await response.json(
                    content_type=None
                )

        except (ClientError, asyncio.TimeoutError):
            raise StatnettAPIError(
                "Statnett connection or timeout error",
                retryable=True,
            ) from None

        except (ValueError, TypeError):
            raise StatnettAPIError(
                "Statnett returned invalid JSON"
            ) from None

        return parse_frequency_response(payload)
