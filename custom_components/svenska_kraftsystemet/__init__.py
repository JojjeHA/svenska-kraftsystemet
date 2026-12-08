"""Svenska kraftsystemet custom integration."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EntsoeClient, EntsoeAPIError
from .const import CONF_API_KEY, DOMAIN, SCAN_INTERVAL
from .fingrid import FingridAPIError, FingridClient, FrequencyReading
from .installed_capacity import InstalledCapacityClient
from .installed_capacity_coordinator import InstalledCapacityCoordinator
from .nordpool import NordPoolRSSClient
from .nuclear import NuclearCoordinator
from .reactor_generation import ReactorGenerationCoordinator
from .statnett import StatnettClient
from .statnett_coordinator import StatnettFrequencyCoordinator
from .strategic_reserve import StrategicReserveCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]

FINGRID_SCAN_INTERVAL = timedelta(seconds=60)
FINGRID_MAX_MEASUREMENT_AGE = timedelta(minutes=5)


class SwedishGridCoordinator(DataUpdateCoordinator[dict]):
    """Coordinate ENTSO-E updates without blocking HA startup."""

    def __init__(self, hass: HomeAssistant, client: EntsoeClient) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Svenska kraftsystemet",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict:
        try:
            return await self.client.collect()
        except EntsoeAPIError as exc:
            raise UpdateFailed(str(exc)) from exc


class FingridFrequencyCoordinator(DataUpdateCoordinator[FrequencyReading]):
    """Legacy coordinator retained temporarily during Statnett migration."""

    def __init__(self, hass: HomeAssistant, client: FingridClient) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Nordisk nätfrekvens (Fingrid)",
            update_interval=FINGRID_SCAN_INTERVAL,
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
        age = now - reading.period_end_utc
        return timedelta(0) <= age <= FINGRID_MAX_MEASUREMENT_AGE

    def _cached_reading(
        self,
        now: datetime,
        reason: str,
    ) -> FrequencyReading | None:
        """Return the last valid reading without renewing its timestamps."""
        reading = self._last_valid_reading

        if reading is None or not self._reading_is_valid(reading, now):
            self.using_cached_data = False
            return None

        if not self.using_cached_data:
            _LOGGER.warning(
                "Fingrid update interrupted; using last valid reading: %s",
                reason,
            )

        self.using_cached_data = True
        return reading

    async def _async_update_data(self) -> FrequencyReading:
        try:
            reading = await self.client.fetch_latest_frequency()

        except FingridAPIError as exc:
            if exc.retryable:
                cached = self._cached_reading(
                    datetime.now(timezone.utc),
                    str(exc),
                )
                if cached is not None:
                    return cached
            else:
                self._last_valid_reading = None
                self.last_successful_update_utc = None
                self.using_cached_data = False

            raise UpdateFailed(str(exc)) from exc

        now = datetime.now(timezone.utc)

        if not self._reading_is_valid(reading, now):
            cached = self._cached_reading(
                now,
                "Fingrid returned an outdated or future measurement",
            )
            if cached is not None:
                return cached

            raise UpdateFailed(
                "Fingrid measurement is outside the allowed age limit"
            )

        previous = self._last_valid_reading

        if (
            previous is not None
            and reading.period_end_utc < previous.period_end_utc
        ):
            cached = self._cached_reading(
                now,
                "Fingrid returned an older measurement",
            )
            if cached is not None:
                return cached

            raise UpdateFailed(
                "Fingrid returned an older measurement"
            )

        if self.using_cached_data:
            _LOGGER.info(
                "Fingrid valid measurements restored"
            )

        self._last_valid_reading = reading
        self.last_successful_update_utc = now
        self.using_cached_data = False

        return reading

async def async_migrate_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Migrate existing entries to the Statnett configuration."""

    if entry.version > 2:
        _LOGGER.error(
            "Unsupported configuration version: %s",
            entry.version,
        )
        return False

    if entry.version == 1:
        data = dict(entry.data)
        options = dict(entry.options)

        # Remove obsolete Fingrid credentials while preserving
        # ENTSO-E credentials and all unrelated settings.
        data.pop("fingrid_api_key", None)
        options.pop("fingrid_api_key", None)

        hass.config_entries.async_update_entry(
            entry,
            data=data,
            options=options,
            version=2,
        )

        _LOGGER.info(
            "Configuration migrated to version 2 (Statnett)"
        )

    return True
async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    """Set up independent Svenska kraftsystemet coordinators."""

    session = async_get_clientsession(hass)
    client = EntsoeClient(session, entry.data[CONF_API_KEY])
    coordinator = SwedishGridCoordinator(hass, client)

    coordinator.async_set_updated_data({
        "moment": None,
        "production": {},
        "load": {},
        "flows": {},
        "errors": [],
    })

    entry.runtime_data = coordinator

    frequency_coordinator = StatnettFrequencyCoordinator(
        hass,
        StatnettClient(session),
    )

    hass.data.setdefault(
        DOMAIN, {}
    )[entry.entry_id] = frequency_coordinator

    nuclear_coordinator = NuclearCoordinator(
        hass, entry, NordPoolRSSClient(session)
    )
    await nuclear_coordinator.async_restore()

    hass.data.setdefault(
        DOMAIN + "_nuclear", {}
    )[entry.entry_id] = nuclear_coordinator

    generation_coordinator = ReactorGenerationCoordinator(
        hass, session
    )

    hass.data.setdefault(
        DOMAIN + "_reactor_generation", {}
    )[entry.entry_id] = generation_coordinator

    strategic_reserve_coordinator = StrategicReserveCoordinator(
        hass, session
    )

    hass.data.setdefault(
        DOMAIN + "_strategic_reserve", {}
    )[entry.entry_id] = strategic_reserve_coordinator

    capacity_client = InstalledCapacityClient(
        session, entry.data[CONF_API_KEY]
    )

    capacity_coordinator = InstalledCapacityCoordinator(
        hass, capacity_client
    )

    hass.data.setdefault(
        DOMAIN + "_installed_capacity", {}
    )[entry.entry_id] = capacity_coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry, PLATFORMS
    )

    # Check every local midnight, not only on the seven-day polling schedule.
    # Within the same year, the coordinator returns its recent verified cache
    # without contacting ENTSO-E. The unsubscribe is removed on entry unload.
    entry.async_on_unload(async_track_time_change(
        hass,
        lambda _now: hass.async_create_task(
            capacity_coordinator.async_request_refresh(),
            "Svenska kraftsystemet capacity year check",
        ),
        hour=0,
        minute=1,
        second=0,
    ))

    entry.async_create_background_task(
        hass,
        coordinator.async_refresh(),
        "Svenska kraftsystemet initial refresh",
    )

    entry.async_create_background_task(
        hass,
        nuclear_coordinator.async_refresh(),
        "Nord Pool initial refresh",
    )

    entry.async_create_background_task(
        hass,
        generation_coordinator.async_refresh(),
        "Reactor generation initial refresh",
    )

    entry.async_create_background_task(
        hass,
        strategic_reserve_coordinator.async_refresh(),
        "Karlshamn G2 initial refresh",
    )

    entry.async_create_background_task(
        hass,
        capacity_coordinator.async_refresh(),
        "Installed capacity initial refresh",
    )

    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(
        entry, PLATFORMS
    )

    if unloaded:
        hass.data.get(
            DOMAIN, {}
        ).pop(entry.entry_id, None)

        hass.data.get(
            DOMAIN + "_nuclear", {}
        ).pop(entry.entry_id, None)

        hass.data.get(
            DOMAIN + "_reactor_generation", {}
        ).pop(entry.entry_id, None)

        hass.data.get(
            DOMAIN + "_strategic_reserve", {}
        ).pop(entry.entry_id, None)

        hass.data.get(
            DOMAIN + "_installed_capacity", {}
        ).pop(entry.entry_id, None)

    return unloaded
