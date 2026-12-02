"""Diagnostic-only Home Assistant sensors for Karlshamn G2."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .strategic_reserve import StrategicReserveCoordinator, CONTRACTS


class _ReserveBase(CoordinatorEntity[StrategicReserveCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, name, suffix):
        super().__init__(coordinator)
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_strategic_reserve_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_strategic_reserve")},
            name="Strategisk reserv – Karlshamn G2",
            manufacturer="Nord Pool UMM / Svenska kraftnät",
            model="G2 UMM diagnostics (experimental)",
        )

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        return {
            "source": "Nord Pool UMM",
            "contract_active": data.get("contract_active"),
            "last_fetch_utc": data.get("last_fetch_utc"),
            "possibly_incomplete": data.get("possibly_incomplete"),
            "source_errors": data.get("source_errors", []),
            "note": "Diagnostic beta; G2 UMM is not proof of reserve activation",
        }


class StrategicReserveStatusSensor(_ReserveBase):
    _attr_icon = "mdi:transmission-tower"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "Driftstatus", "status")

    @property
    def native_value(self):
        # Compute contract status on property access, including midnight/date roll.
        from datetime import datetime, timezone
        from .strategic_reserve import contract_at
        active, _ = contract_at(datetime.now(timezone.utc))
        return "Okänd" if active else "Utanför avtalsperiod"

    @property
    def extra_state_attributes(self):
        value = super().extra_state_attributes
        value.update({
            "classification_verified": False,
            "future_states": ["Höjd beredskap", "Minimidrift", "Aktiverad"],
            "contract_periods_local": [
                {"start": a.isoformat(), "end_exclusive": b.isoformat(), "capacity_mw": mw}
                for a, b, mw in CONTRACTS
            ],
        })
        return value


class StrategicReserveCapacitySensor(_ReserveBase):
    _attr_icon = "mdi:flash"
    _attr_native_unit_of_measurement = "MW"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "Kontrakterad effekt", "contracted_mw")

    @property
    def native_value(self):
        from datetime import datetime, timezone
        from .strategic_reserve import contract_at
        _, capacity = contract_at(datetime.now(timezone.utc))
        return capacity


class StrategicReserveMessageSensor(_ReserveBase):
    _attr_icon = "mdi:message-text-outline"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry, "Senaste G2-UMM", "latest_umm")

    @property
    def native_value(self):
        messages = (self.coordinator.data or {}).get("messages", [])
        if not messages:
            return "Ingen träff"
        from email.utils import parsedate_to_datetime
        try:
            return parsedate_to_datetime(messages[0]["published"]).date().isoformat()
        except (ValueError, TypeError, IndexError):
            return "Okänt datum"

    @property
    def extra_state_attributes(self):
        attrs = super().extra_state_attributes
        messages = (self.coordinator.data or {}).get("messages", [])
        attrs["matched_message_count"] = len(messages)
        if messages:
            latest = messages[0]
            attrs.update({
                "message_id": latest["id"],
                "revision": latest["revision"],
                "message_url": latest["url"],
                "published_utc": latest["published"],
                "message_status": latest["status"],
                "message_type": latest["type"],
                "message_title": latest["title"],
                "remarks": latest["remarks"],
                "publisher": latest["publisher"],
                "recent_messages": [
                    {"id": m["id"], "revision": m["revision"],
                     "published": m["published"], "url": m["url"],
                     "status": m["status"], "type": m["type"]}
                    for m in messages[:5]
                ],
            })
        return attrs
