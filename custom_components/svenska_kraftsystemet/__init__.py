"""Svenska kraftsystemet custom integration."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EntsoeClient, EntsoeAPIError
from .config_flow import CONF_FINGRID_API_KEY
from .const import CONF_API_KEY, DOMAIN, SCAN_INTERVAL
from .fingrid import FingridAPIError, FingridClient, FrequencyReading
from .installed_capacity import InstalledCapacityClient
from .installed_capacity_coordinator import InstalledCapacityCoordinator
from .nordpool import NordPoolRSSClient
from .nuclear import NuclearCoordinator
from .reactor_generation import ReactorGenerationCoordinator
from .strategic_reserve import StrategicReserveCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]
FINGRID_SCAN_INTERVAL = timedelta(seconds=60)


class SwedishGridCoordinator(DataUpdateCoordinator[dict]):
    """Coordinate ENTSO-E updates without blocking HA startup."""

    def __init__(self, hass: HomeAssistant, client: EntsoeClient) -> None:
        super().__init__(hass, logger=_LOGGER, name="Svenska kraftsystemet",
                         update_interval=SCAN_INTERVAL)
        self.client = client

    async def _async_update_data(self) -> dict:
        try:
            return await self.client.collect()
        except EntsoeAPIError as exc:
            raise UpdateFailed(str(exc)) from exc


class FingridFrequencyCoordinator(DataUpdateCoordinator[FrequencyReading]):
    """Coordinate Fingrid frequency readings independently from ENTSO-E."""

    def __init__(self, hass: HomeAssistant, client: FingridClient) -> None:
        super().__init__(
            hass, logger=_LOGGER, name="Nordisk nätfrekvens (Fingrid)",
            update_interval=FINGRID_SCAN_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> FrequencyReading:
        try:
            return await self.client.fetch_latest_frequency()
        except FingridAPIError as exc:
            raise UpdateFailed(str(exc)) from exc


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply a newly entered Fingrid key by reloading only this integration."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up independent ENTSO-E, Fingrid, nuclear and G2 coordinators."""
    session = async_get_clientsession(hass)
    client = EntsoeClient(session, entry.data[CONF_API_KEY])
    coordinator = SwedishGridCoordinator(hass, client)

    coordinator.async_set_updated_data({
        "moment": None, "production": {}, "load": {}, "flows": {}, "errors": []
    })
    entry.runtime_data = coordinator

    fingrid_coordinator = None
    fingrid_key = (entry.options.get(CONF_FINGRID_API_KEY) or "").strip()
    if fingrid_key:
        fingrid_coordinator = FingridFrequencyCoordinator(
            hass, FingridClient(session, fingrid_key)
        )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = fingrid_coordinator

    nuclear_coordinator = NuclearCoordinator(hass, entry, NordPoolRSSClient(session))
    await nuclear_coordinator.async_restore()
    hass.data.setdefault(DOMAIN + "_nuclear", {})[entry.entry_id] = nuclear_coordinator

    generation_coordinator = ReactorGenerationCoordinator(hass, session)
    hass.data.setdefault(DOMAIN + "_reactor_generation", {})[entry.entry_id] = generation_coordinator

    strategic_reserve_coordinator = StrategicReserveCoordinator(hass, session)
    hass.data.setdefault(DOMAIN + "_strategic_reserve", {})[entry.entry_id] = strategic_reserve_coordinator

    capacity_client = InstalledCapacityClient(
        session, entry.data[CONF_API_KEY]
    )
    capacity_coordinator = InstalledCapacityCoordinator(
        hass, capacity_client
    )
    hass.data.setdefault(
        DOMAIN + "_installed_capacity", {}
    )[entry.entry_id] = capacity_coordinator

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Check every local midnight, not only on the seven-day polling schedule.
    # Within the same year, the coordinator returns its recent verified cache
    # without contacting ENTSO-E. The unsubscribe is removed on entry unload.
    entry.async_on_unload(async_track_time_change(
        hass,
        lambda _now: hass.async_create_task(
            capacity_coordinator.async_request_refresh(),
            "Svenska kraftsystemet capacity year check",
        ),
        hour=0, minute=1, second=0,
    ))

    entry.async_create_background_task(
        hass, coordinator.async_refresh(), "Svenska kraftsystemet initial refresh"
    )
    entry.async_create_background_task(
        hass, nuclear_coordinator.async_refresh(), "Nord Pool initial refresh"
    )
    entry.async_create_background_task(
        hass, generation_coordinator.async_refresh(), "Reactor generation initial refresh"
    )
    entry.async_create_background_task(
        hass, strategic_reserve_coordinator.async_refresh(), "Karlshamn G2 initial refresh"
    )
    entry.async_create_background_task(
        hass,
        capacity_coordinator.async_refresh(),
        "Installed capacity initial refresh",
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        hass.data.get(DOMAIN + "_nuclear", {}).pop(entry.entry_id, None)
        hass.data.get(DOMAIN + "_reactor_generation", {}).pop(entry.entry_id, None)
        hass.data.get(DOMAIN + "_strategic_reserve", {}).pop(entry.entry_id, None)
        hass.data.get(DOMAIN + "_installed_capacity", {}).pop(entry.entry_id, None)
    return unloaded
