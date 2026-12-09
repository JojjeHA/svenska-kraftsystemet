"""Coordinator for Nordic grid frequency from Statnett."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .statnett import (
    FrequencyReading,
    StatnettAPIError,
    StatnettClient,
)


_LOGGER = logging.getLogger(__name__)

STATNETT_SCAN_INTERVAL = timedelta(seconds=30)
STATNETT_MAX_MEASUREMENT_AGE = timedelta(minutes=5)


class StatnettFrequencyCoordinator(
    DataUpdateCoordinator[FrequencyReading]
):
    """Coordinate Statnett frequency with bounded cache fallback."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: StatnettClient,
    ) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Nordisk nätfrekvens (Statnett)",
            update_interval=STATNETT_SCAN_INTERVAL,
        )

        self.client = client
        self._last_valid_reading: FrequencyReading | None = None
        self.last_successful_update_utc: datetime | None = None
        self.using_cached_data = False

    @staticmethod
    def _reading_is_valid(
        reading: FrequencyReading,
        now: datetime,
    ) -> bool:
        """Check the absolute age of the measurement."""

        age = now - reading.period_end_utc

        return (
            timedelta(0)
            <= age
            <= STATNETT_MAX_MEASUREMENT_AGE
        )

    def _cached_reading(
        self,
        now: datetime,
        reason: str,
    ) -> FrequencyReading | None:
        """Return the last valid reading without renewing its timestamps."""

        reading = self._last_valid_reading

        if (
            reading is None
            or not self._reading_is_valid(reading, now)
        ):
            self.using_cached_data = False
            return None

        if not self.using_cached_data:
            _LOGGER.warning(
                "Statnett update interrupted; "
                "using last valid reading: %s",
                reason,
            )

        self.using_cached_data = True

        return reading

    async def _async_update_data(self) -> FrequencyReading:
        """Fetch, validate and cache the latest frequency reading."""

        try:
            reading = await self.client.fetch_latest_frequency()

        except StatnettAPIError as exc:

            if exc.retryable:
                cached = self._cached_reading(
                    datetime.now(timezone.utc),
                    str(exc),
                )

                if cached is not None:
                    return cached

            else:
                # Permanent errors must not be hidden by cached data.
                self._last_valid_reading = None
                self.last_successful_update_utc = None
                self.using_cached_data = False

            raise UpdateFailed(str(exc)) from exc

        now = datetime.now(timezone.utc)

        if not self._reading_is_valid(reading, now):
            cached = self._cached_reading(
                now,
                "Statnett returned an outdated or future measurement",
            )

            if cached is not None:
                return cached

            raise UpdateFailed(
                "Statnett measurement is outside the allowed age limit"
            )

        previous = self._last_valid_reading

        if (
            previous is not None
            and reading.period_end_utc < previous.period_end_utc
        ):
            cached = self._cached_reading(
                now,
                "Statnett returned an older measurement",
            )

            if cached is not None:
                return cached

            raise UpdateFailed(
                "Statnett returned an older measurement"
            )

        if self.using_cached_data:
            _LOGGER.info(
                "Statnett valid measurements restored"
            )

        self._last_valid_reading = reading
        self.last_successful_update_utc = now
        self.using_cached_data = False

        return reading
