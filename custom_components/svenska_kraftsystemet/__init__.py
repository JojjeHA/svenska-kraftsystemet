"""Svenska kraftsystemet custom integration."""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EntsoeClient, EntsoeAPIError
from .const import CONF_API_KEY, DOMAIN, SCAN_INTERVAL
from .installed_capacity import InstalledCapacityClient
from .installed_capacity_coordinator import InstalledCapacityCoordinator
from .nordpool import NordPoolRSSClient
from .nuclear import NuclearCoordinator
from .nuclear_availability import NuclearAvailabilityClient
from .reactor_generation import ReactorGenerationCoordinator
from .statnett import StatnettClient
from .statnett_coordinator import StatnettFrequencyCoordinator
from .strategic_reserve import StrategicReserveCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]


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
        hass, entry, NordPoolRSSClient(session),
        NuclearAvailabilityClient(session, entry.data[CONF_API_KEY]),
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
    async def _async_check_capacity_year(_now: datetime) -> None:
        """Request the daily capacity check on the Home Assistant event loop."""
        await capacity_coordinator.async_request_refresh()

    entry.async_on_unload(
        async_track_time_change(
            hass,
            _async_check_capacity_year,
            hour=0,
            minute=1,
            second=0,
        )
    )

    entry.async_create_background_task(
        hass,
        coordinator.async_refresh(),
        "Svenska kraftsystemet initial refresh",
    )

    entry.async_create_background_task(
        hass,
        nuclear_coordinator.async_refresh(),
        "Nuclear availability initial refresh",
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
