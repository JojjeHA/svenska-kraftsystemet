"""Home Assistant sensors for reported installed generation capacity in Sweden.

Values are based on ENTSO-E Transparency Platform article 14.1.B and
may omit smaller production units. They must not be described as complete
national installed capacity.
"""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .installed_capacity_coordinator import InstalledCapacityCoordinator


CAPACITY_LABELS = {
    "nuclear": "Kärnkraft",
    "hydro": "Vattenkraft",
    "wind": "Vindkraft",
    "other": "Övrig produktion",
}

DISCLAIMER = (
    "ENTSO-E 14.1.B omfattar normalt produktionsenheter från 100 MW. "
    "Mindre enheter kan förekomma, men fullständig täckning garanteras inte. "
    "Rapporterad installerad effekt kan understiga Sveriges faktiska kapacitet."
)


class InstalledCapacitySensor(CoordinatorEntity[InstalledCapacityCoordinator], SensorEntity):
    """Reported installed capacity for one national group or their total."""

    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "MW"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_icon = "mdi:transmission-tower"

    def __init__(self, coordinator: InstalledCapacityCoordinator, entry, group: str | None):
        super().__init__(coordinator)
        self._group = group
        key = group if group is not None else "total"
        label = CAPACITY_LABELS[group] if group is not None else "Sverige totalt"
        self._attr_name = f"Rapporterad installerad effekt {label}"
        self._attr_unique_id = f"{entry.entry_id}_installed_capacity_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Sveriges elsystem",
            manufacturer="ENTSO-E Transparency Platform",
            model="Swedish power data",
        )

    def _current_year_data(self) -> dict:
        """Never expose last year's MW while a new-year fetch is pending."""
        data = self.coordinator.data or {}
        return data if data.get("year") == dt_util.now().year else {}

    @property
    def native_value(self) -> float | None:
        data = self._current_year_data()
        if self._group is None:
            value = data.get("total_mw")
        else:
            value = data.get("capacity_mw", {}).get(self._group)
        return round(value, 2) if isinstance(value, (int, float)) else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict:
        data = self._current_year_data()
        counts = data.get("unit_counts", {})
        return {
            "source": "ENTSO-E Transparency Platform 14.1.B",
            "reporting_year": data.get("year"),
            "reported_unit_count": (
                data.get("unit_count") if self._group is None
                else counts.get(self._group)
            ),
            "capacity_scope": "reported_units_only",
            "complete_national_capacity": False,
            "using_cached_data": data.get("using_cached_data", False),
            "cache_age_hours": data.get("cache_age_hours"),
            "last_successful_update_utc": data.get("last_successful_update_utc"),
            "disclaimer": DISCLAIMER,
        }
