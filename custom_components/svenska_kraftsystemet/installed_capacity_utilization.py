"""Indicative utilization of ENTSO-E reported installed capacity."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .installed_capacity_sensor import CAPACITY_LABELS, DISCLAIMER


class InstalledCapacityUtilizationSensor(CoordinatorEntity, SensorEntity):
    """Compare current national generation with reported installed capacity."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:percent"

    def __init__(
        self,
        production_coordinator,
        capacity_coordinator,
        entry,
        group: str,
        production_getter: Callable,
    ) -> None:
        super().__init__(production_coordinator)
        self._capacity_coordinator = capacity_coordinator
        self._group = group
        self._production_getter = production_getter

        self._attr_name = (
            f"Nyttjandegrad av installerad effekt "
            f"{CAPACITY_LABELS[group]}"
        )
        self._attr_unique_id = (
            f"{entry.entry_id}_installed_capacity_utilization_{group}"
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Sveriges elsystem",
            manufacturer="ENTSO-E Transparency Platform",
            model="Swedish power data",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        # React to daily capacity updates as well as production updates.
        self.async_on_remove(
            self._capacity_coordinator.async_add_listener(
                self.async_write_ha_state
            )
        )

    def _values(self):
        production_data = self.coordinator.data or {}
        capacity_data = self._capacity_coordinator.data or {}

        # Do not combine data from different reporting years.
        if capacity_data.get("year") != dt_util.now().year:
            return None, None

        if (
            not self.coordinator.last_update_success
            or not self._capacity_coordinator.last_update_success
        ):
            return None, None

        production = self._production_getter(
            production_data, self._group
        )
        capacity = capacity_data.get(
            "capacity_mw", {}
        ).get(self._group)

        if (
            not isinstance(production, (int, float))
            or not isinstance(capacity, (int, float))
            or capacity <= 0
        ):
            return None, None

        return production, capacity

    @property
    def native_value(self):
        production, capacity = self._values()
        if production is None:
            return None

        # Do not clamp values at 100%; incomplete capacity
        # reporting can otherwise be concealed.
        return round(100 * production / capacity, 1)

    @property
    def available(self):
        return self.native_value is not None

    @property
    def extra_state_attributes(self):
        production, capacity = self._values()
        data = self._capacity_coordinator.data or {}
        production_data = self.coordinator.data or {}
        moment = production_data.get("production_moment", production_data.get("moment"))

        return {
            "current_production_mw": production,
            "reported_installed_capacity_mw": capacity,
            "capacity_reporting_year": data.get("year"),
            "production_time_utc": (
                moment.isoformat()
                if isinstance(moment, datetime)
                else None
            ),
            "using_cached_capacity": data.get(
                "using_cached_data", False
            ),
            "capacity_last_verified_utc": data.get(
                "last_successful_update_utc"
            ),
            "calculation": "production_mw / capacity_mw * 100",
            "indicative": True,
            "disclaimer": DISCLAIMER,
        }
