"""Independent coordinator for reported Swedish installed generation capacity."""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .installed_capacity import InstalledCapacityClient, InstalledCapacityError

_LOGGER = logging.getLogger(__name__)

# ENTSO-E 14.1.B reports annual data. A daily refresh also handles year changes.
CAPACITY_UPDATE_INTERVAL = timedelta(days=1)


class InstalledCapacityCoordinator(DataUpdateCoordinator[dict]):
    """Fetch annual capacity independently from quarter-hourly ENTSO-E data."""

    def __init__(self, hass: HomeAssistant, client: InstalledCapacityClient) -> None:
        super().__init__(
            hass,
            logger=_LOGGER,
            name="Svenska kraftsystemet – installerad effekt",
            update_interval=CAPACITY_UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> dict:
        year = dt_util.now().year  # Swedish local year follows Home Assistant timezone.
        try:
            return await self.client.fetch_year(year)
        except InstalledCapacityError as exc:
            raise UpdateFailed(str(exc)) from exc
