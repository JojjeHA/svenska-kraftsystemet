
"""Sensors for ENTSO-E reported Swedish electricity system data."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from .strategic_reserve_sensor import (
    StrategicReserveStatusSensor,
    StrategicReserveCapacitySensor,
    StrategicReserveMessageSensor,
)
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import SwedishGridCoordinator
from .statnett_coordinator import (
    StatnettFrequencyCoordinator,
    STATNETT_MAX_MEASUREMENT_AGE,
)
from .nuclear import NuclearCoordinator, REACTORS
from .reactor_generation import ReactorGenerationCoordinator, PLANT_UNITS, UNITS, MAX_MEASUREMENT_AGE
from .const import DOMAIN, BORDERS, PRODUCTION_TYPES
from .api import generation_snapshot_complete
from .installed_capacity_sensor import InstalledCapacitySensor
from .installed_capacity_utilization import InstalledCapacityUtilizationSensor

PRODUCTION_ENABLED_BY_DEFAULT = frozenset({
    "B04",  # Natural gas
    "B12",  # Reservoir hydro
    "B14",  # Nuclear
    "B16",  # Solar
    "B19",  # Onshore wind
    "B20",  # Other
})

PRODUCTION_NAMES_SV = {
    "B01": "Biomassa", "B02": "Brunkol", "B03": "Kolbaserad gas",
    "B04": "Naturgas", "B05": "Stenkol", "B06": "Olja",
    "B07": "Oljeskiffer", "B08": "Torv", "B09": "Geotermisk energi",
    "B10": "Pumpkraft", "B11": "Vattenkraft (strömmande)",
    "B12": "Vattenkraft (magasin)", "B13": "Havsenergi",
    "B14": "Kärnkraft", "B15": "Övrig förnybar energi",
    "B16": "Solkraft", "B17": "Avfall", "B18": "Havsbaserad vindkraft",
    "B19": "Landbaserad vindkraft", "B20": "Övrigt",
}

# These sets are mutually exclusive; together they cover every known PSR type.
GENERATION_GROUPS = {
    "nuclear": frozenset({"B14"}),
    "hydro": frozenset({"B11", "B12"}),
    "wind": frozenset({"B18", "B19"}),
}
GENERATION_GROUPS["other"] = frozenset(PRODUCTION_TYPES).difference(
    *(GENERATION_GROUPS.values())
)

SWEDISH_AREAS = ("SE1", "SE2", "SE3", "SE4")


def _number(value):
    return round(value, 2) if isinstance(value, (float, int)) else None


def _readings(data):
    """Flatten Swedish bidding-zone PSR readings from the same coordinator snapshot.

    An absent PSR is unknown, *not* an observed zero. A missing zone or an
    explicitly ambiguous value or missing core production group makes
    derived totals unavailable.
    """
    production = data.get("production", {})
    if not generation_snapshot_complete(production):
        return None
    readings = []
    for area in SWEDISH_AREAS:
        for code, value in production[area].items():
            if code in PRODUCTION_TYPES:
                if value is None:
                    return None
                readings.append((code, value))
    return readings


def _production(data, code):
    # Preserve the existing per-category behavior and entity IDs.
    production = data.get("production", {})
    if not generation_snapshot_complete(production):
        return None
    vals = [p[code] for p in production.values() if code in p]
    return _number(sum(vals)) if vals and all(v is not None for v in vals) else None


def _group_production(data, name):
    readings = _readings(data)
    if readings is None:
        return None
    values = [mw for code, mw in readings if code in GENERATION_GROUPS[name]]
    return _number(sum(values)) if values else None


def _total_production(data):
    readings = _readings(data)
    return _number(sum(mw for _, mw in readings)) if readings else None


def _generation_share(data, name):
    group = _group_production(data, name)
    total = _total_production(data)
    if group is None or total is None or total <= 0:
        return None
    return _number(100 * group / total)


def _production_minus_consumption(data):
    # Production and consumption must refer to the same reporting interval.
    # Fall back to the shared timestamp for older coordinator data.
    production_time = data.get("production_moment", data.get("moment"))
    consumption_time = data.get("load_moment", data.get("moment"))

    if (
        production_time is None
        or consumption_time is None
        or production_time != consumption_time
    ):
        return None

    production = _total_production(data)
    consumption = _number(data.get("load", {}).get("SE"))

    if production is None or consumption is None:
        return None

    return _number(production - consumption)


def _border(data, key, direction):
    return _number(data.get("flows", {}).get(key, {}).get(direction))


def _border_net(data, key):
    pair = data.get("flows", {}).get(key, {})
    if pair.get("export") is None or pair.get("import") is None:
        return None
    return _number(pair["export"] - pair["import"])


def _total_flows(data, direction):
    """Calculate national flows from a synchronized national snapshot."""
    flows = data.get("national_flows", {})
    moment = data.get("national_flow_moment")

    if moment is None or len(flows) != len(BORDERS):
        return None

    values = []

    for area, other in BORDERS:
        key = f"{area}_{other}"
        pair = flows.get(key, {})

        # Both directions must be available for every border.
        if pair.get("export") is None or pair.get("import") is None:
            return None

        values.append(pair[direction])

    return _number(sum(values))


def _total_net(data):
    exp, imp = _total_flows(data, "export"), _total_flows(data, "import")
    return _number(exp - imp) if exp is not None and imp is not None else None


class SwedishGridSensor(CoordinatorEntity[SwedishGridCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(
        self, coordinator, entry, key, name, getter, *,
        enabled_default=True, unit="MW", device_class=SensorDeviceClass.POWER,
        calculated=False,
    ):
        super().__init__(coordinator)
        self._key = key
        self._getter = getter
        self._calculated = calculated
        self._attr_name = name
        self._attr_entity_registry_enabled_default = enabled_default
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        # Existing unique IDs are preserved across updates.
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Sveriges elsystem",
            manufacturer="ENTSO-E Transparency Platform",
            model="Swedish power data",
        )

    @property
    def native_value(self):
        return self._getter(self.coordinator.data or {})

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        key = self._key
        group = "production"
        moment = data.get("production_moment", data.get("moment"))
        cached = data.get(
            "production_using_cached_data",
            data.get("using_cached_data", False),
        )
        age = data.get(
            "production_cache_age_minutes",
            data.get("cache_age_minutes"),
        )
        verified = data.get(
            "production_last_successful_update_utc",
            data.get("last_successful_update_utc"),
        )

        if key.startswith("load_"):
            group = "consumption"
            moment = data.get("load_moment", data.get("moment"))
            cached = data.get(
                "load_using_cached_data",
                data.get("using_cached_data", False),
            )
            age = data.get(
                "load_cache_age_minutes",
                data.get("cache_age_minutes"),
            )
            verified = data.get(
                "load_last_successful_update_utc",
                data.get("last_successful_update_utc"),
            )

        elif key == "production_minus_consumption":
            group = "production_and_consumption"
            prod_moment = data.get("production_moment", data.get("moment"))
            load_moment = data.get("load_moment", data.get("moment"))

            moment = (
                prod_moment
                if prod_moment is not None and prod_moment == load_moment
                else None
            )

            cached = bool(
                data.get(
                    "production_using_cached_data",
                    data.get("using_cached_data", False),
                )
                or data.get(
                    "load_using_cached_data",
                    data.get("using_cached_data", False),
                )
            )

            ages = [
                v for v in (
                    data.get("production_cache_age_minutes"),
                    data.get("load_cache_age_minutes"),
                ) if isinstance(v, (int, float))
            ]

            age = max(ages, default=None)

            # A combined result has two independently verified sources.
            verified = None

        elif key in ("total_export", "total_import", "total_net"):
            group = "border_flows_total"
            moment = data.get("national_flow_moment")
            cached = data.get("national_flow_using_cached_data", False)
            age = data.get("national_flow_cache_age_minutes")
            verified = data.get(
                "national_flow_last_successful_update_utc"
            )

        elif key.startswith(("export_", "import_", "net_")):
            border = key.split("_", 1)[1]

            if border in {f"{area}_{other}" for area, other in BORDERS}:
                group = "border_flow"
                moments = data.get("flow_moments")

                if moments is not None:
                    moment = moments.get(border)
                    cached = data.get(
                        "flow_using_cached_data", {}
                    ).get(border, False)
                    age = data.get(
                        "flow_cache_age_minutes", {}
                    ).get(border)
                    verified = data.get(
                        "flow_last_successful_update_utc", {}
                    ).get(border)

        # Calculate actual measurement age at state evaluation.
        # The original reporting timestamp is never renewed by cache use.
        data_age = (
            round(
                (dt_util.utcnow() - moment).total_seconds() / 60,
                1,
            )
            if moment is not None else None
        )

        attrs = {
            "data_group": group,
            "data_time_utc": moment.isoformat() if moment is not None else None,
            "source": "ENTSO-E Transparency Platform",
            "is_live": False,
            "using_cached_data": cached,
            "cache_age_minutes": age,
            "data_age_minutes": data_age,
            "last_successful_update_utc": verified,
            "note": (
                "Cached group data: values may be stale"
                if cached else "Reported data; may be delayed or incomplete"
            ),
        }

        if key == "production_minus_consumption":
            prod_moment = data.get("production_moment", data.get("moment"))
            load_moment = data.get("load_moment", data.get("moment"))
            attrs["production_time_utc"] = prod_moment.isoformat() if prod_moment else None
            attrs["consumption_time_utc"] = load_moment.isoformat() if load_moment else None
            attrs["production_using_cached_data"] = data.get("production_using_cached_data", False)
            attrs["load_using_cached_data"] = data.get("load_using_cached_data", False)

        if self._calculated:
            readings = _readings(data)
            attrs["reported_psr_types"] = (
                sorted({code for code, _ in readings}) if readings is not None else []
            )
            attrs["calculation_basis"] = (
                "Reported production in SE1-SE4; unreported categories are not assumed zero"
            )

        return attrs


class NordicFrequencySensor(
    CoordinatorEntity[StatnettFrequencyCoordinator],
    SensorEntity,
):
    """Published Nordic synchronous-area frequency from Statnett."""

    _attr_has_entity_name = False
    _attr_name = "Nordisk nätfrekvens"
    _attr_icon = "mdi:sine-wave"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "Hz"
    _attr_suggested_display_precision = 2

    MAX_MEASUREMENT_AGE = STATNETT_MAX_MEASUREMENT_AGE

    def __init__(
        self,
        coordinator: StatnettFrequencyCoordinator,
        entry,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = (
            f"{entry.entry_id}_nordic_frequency"
        )

        # Preserve the legacy device identifier for existing installations.
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_fingrid")},
            name="Nordisk nätfrekvens",
            manufacturer="Statnett",
            model="Nordic grid frequency",
        )

    @property
    def available(self):
        reading = self.coordinator.data

        if not super().available or reading is None:
            return False

        age = dt_util.utcnow() - reading.period_end_utc

        return (
            timedelta(0)
            <= age
            <= self.MAX_MEASUREMENT_AGE
        )

    @property
    def native_value(self):
        reading = self.coordinator.data

        return reading.value if reading is not None else None

    @property
    def extra_state_attributes(self):
        reading = self.coordinator.data
        cached = self.coordinator.using_cached_data
        verified = self.coordinator.last_successful_update_utc
        now = dt_util.utcnow()

        attrs = {
            "source": "Statnett",
            "is_live": False,
            "update_interval_seconds": 30,
            "using_cached_data": cached,
            "last_successful_update_utc": (
                verified.isoformat()
                if verified is not None else None
            ),
            "cache_age_minutes": (
                round(
                    (now - verified).total_seconds() / 60,
                    1,
                )
                if cached and verified is not None
                else 0.0 if self.available else None
            ),
            "data_age_minutes": None,
            "data_age_seconds": None,
            "data_time_utc": None,
            "note": (
                "Cached frequency reading: values may be stale"
                if cached
                else "Published frequency measurement"
            ),
        }

        if reading is None:
            return attrs

        age_seconds = (
            now - reading.period_end_utc
        ).total_seconds()

        attrs.update({
            "measurement_start_utc": (
                reading.period_start_utc.isoformat()
            ),
            "measurement_time_utc": (
                reading.period_end_utc.isoformat()
            ),
            "data_time_utc": (
                reading.period_end_utc.isoformat()
            ),
            "published_at_utc": (
                reading.published_at_utc.isoformat()
                if reading.published_at_utc else None
            ),
            "data_age_minutes": round(
                age_seconds / 60,
                1,
            ),
            "data_age_seconds": round(
                age_seconds,
                1,
            ),
        })

        return attrs


class NuclearReactorSensor(CoordinatorEntity[NuclearCoordinator], SensorEntity):
    """A single reported capacity or status value for a Swedish reactor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key, label, field):
        super().__init__(coordinator)
        self._reactor = key
        self._field = field
        self._attr_name = label
        self._attr_unique_id = f"{entry.entry_id}_nordpool_{key}_{field}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_nuclear_{key}")},
            name=REACTORS[key],
            manufacturer="Nord Pool", model="UMM nuclear availability",
        )
        if field in ("installed_mw", "available_mw", "unavailable_mw"):
            self._attr_native_unit_of_measurement = "MW"
            self._attr_device_class = SensorDeviceClass.POWER
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if field == "availability_pct":
            self._attr_native_unit_of_measurement = "%"
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        d = (self.coordinator.data or {}).get("reactors", {}).get(self._reactor, {})
        if self._field == "availability_pct":
            available = d.get("available_mw")
            installed = d.get("reported_nominal_mw", d.get("installed_mw"))
            if available is None or not installed:
                return None
            return round(100 * available / installed, 1)
        return d.get(self._field)

    @property
    def available(self):
        # A missing UMM value means unknown, not a broken entity.
        # CoordinatorEntity still reports unavailable on a polling failure.
        return super().available

    @property
    def extra_state_attributes(self):
        d = (self.coordinator.data or {}).get("reactors", {}).get(self._reactor, {})
        return {
            "source": (("Nord Pool UMM" if d.get("installed_source") else
                        "Kraftproducentens publicerade referensvärde")
                       if self._field == "installed_mw" else d.get("availability_source")),
            "measured_generation": False,
            "availability_source": d.get("availability_source"),
            "partial_data": d.get("partial", True),
            "entsoe_status": d.get("entsoe_status"),
            "entsoe_checked_utc": (self.coordinator.data or {}).get("entsoe_checked_utc"),
            "entsoe_errors": (self.coordinator.data or {}).get("entsoe_errors", {}),
            "generator_reports": d.get("generator_reports", []),
            "reported_nominal_mw": d.get("reported_nominal_mw"),
            "document_id": d.get("document_id"),
            "business_type": d.get("business_type"),
            "note": "Reported capacity, not actual generation",
            "event_start": d.get("event_start"),
            "event_end": d.get("event_end"),
            "reason": d.get("reason"), "remarks": d.get("remarks"),
            "message_url": d.get("message_url"),
            "message_revision": d.get("revision"),
            "published_utc": d.get("published_utc"),
            "installed_source_message_id": d.get("installed_source"),
            "installed_capacity_source": (
                "Nord Pool UMM"
                if d.get("installed_source")
                else "Kraftproducentens publicerade referensvärde"
            ),
            "feed_truncated": (self.coordinator.data or {}).get("feed_truncated"),
            "last_fetch_utc": (self.coordinator.data or {}).get("last_fetch_utc"),
        }


class NuclearInstalledTotalSensor(CoordinatorEntity[NuclearCoordinator], SensorEntity):
    _attr_name = "Installerad effekt totalt"
    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = "MW"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, entry):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_nordpool_installed_total"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_nuclear_total")},
            name="Svensk kärnkraft", manufacturer="Nord Pool", model="UMM",
        )

    @property
    def native_value(self):
        reactors = (self.coordinator.data or {}).get("reactors", {})
        values = [reactors.get(k, {}).get("installed_mw") for k in REACTORS]
        return round(sum(values), 1) if all(v is not None for v in values) else None

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        reactors = (self.coordinator.data or {}).get("reactors", {})
        return {"source": "Nord Pool UMM", "complete": self.native_value is not None,
                "verified_units": [REACTORS[k] for k in REACTORS if reactors.get(k, {}).get("installed_mw") is not None]}


class ReactorActualGenerationSensor(CoordinatorEntity[ReactorGenerationCoordinator], SensorEntity):
    """Actual generation, distinct from Nord Pool UMM availability."""

    _attr_has_entity_name = True
    _attr_name = "Aktuell produktion"
    _attr_native_unit_of_measurement = "MW"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_measured_generation_{key}"
        # Attach to the same reactor device as Nord Pool availability sensors.
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_nuclear_{key}")},
            name=REACTORS[key],
        )

    def _reading(self):
        return (self.coordinator.data or {}).get("reactors", {}).get(self._key)

    @property
    def available(self):
        reading = self._reading()
        if not super().available or reading is None:
            return False
        age = dt_util.utcnow() - reading.measured_at
        return timedelta(minutes=-3) <= age <= MAX_MEASUREMENT_AGE

    @property
    def native_value(self):
        reading = self._reading()
        return round(reading.mw, 3) if reading is not None else None

    @property
    def extra_state_attributes(self):
        reading = self._reading()
        if reading is None:
            return {"measured_generation": True, "source": None}
        return {
            "source": reading.source,
            "source_url": reading.url,
            "measured_generation": True,
            "measurement_time_utc": reading.measured_at.isoformat(),
            "published_at_utc": reading.received_at.isoformat() if reading.received_at else None,
            "percent_of_source_reference": reading.percent,
        }


class ReactorProductionTotalSensor(CoordinatorEntity[ReactorGenerationCoordinator], SensorEntity):
    """Sum only when every required reactor has fresh measured data."""

    _attr_native_unit_of_measurement = "MW"
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0
    _attr_has_entity_name = False

    def __init__(self, coordinator, entry, key, label, reactors):
        super().__init__(coordinator)
        self._reactors = tuple(reactors)
        self._attr_name = label
        self._attr_unique_id = f"{entry.entry_id}_measured_generation_total_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_nuclear_total")},
            name="Svensk kärnkraft",
        )

    def _readings(self):
        data = (self.coordinator.data or {}).get("reactors", {})
        readings = [data.get(key) for key in self._reactors]
        if any(reading is None for reading in readings):
            return None
        now = dt_util.utcnow()
        if any(not timedelta(minutes=-3) <= now - reading.measured_at <= MAX_MEASUREMENT_AGE
               for reading in readings):
            return None
        return readings

    @property
    def native_value(self):
        readings = self._readings()
        return round(sum(r.mw for r in readings), 3) if readings is not None else None

    @property
    def available(self):
        return super().available and self._readings() is not None

    @property
    def extra_state_attributes(self):
        readings = self._readings()
        return {
            "measured_generation": True,
            "source": "Vattenfall + OKG" if len(self._reactors) == 6 else
                      ("OKG" if self._reactors == ("oskarshamn_3",) else "Vattenfall"),
            "complete": readings is not None,
            "included_reactors": list(self._reactors),
            "oldest_measurement_time_utc": min(r.measured_at for r in readings).isoformat()
                if readings else None,
        }


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    sensors = []

    for code in PRODUCTION_TYPES:
        name = PRODUCTION_NAMES_SV.get(code, PRODUCTION_TYPES[code])
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"production_{code}",
            f"Rapporterad produktion {name}",
            lambda d, code=code: _production(d, code),
            enabled_default=(code in PRODUCTION_ENABLED_BY_DEFAULT),
        ))

    # Derived readings: no helpers, extra API calls or YAML templates required.
    # Labels intentionally say "reported" because ENTSO-E may omit categories.
    for group, label in (
        ("nuclear", "Kärnkraft"),
        ("hydro", "Vattenkraft"),
        ("wind", "Vindkraft"),
        ("other", "Övrig"),
    ):
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"group_{group}",
            f"Rapporterad produktion {label} totalt",
            lambda d, group=group: _group_production(d, group),
            calculated=True,
        ))
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"share_{group}",
            f"Andel rapporterad produktion {label}",
            lambda d, group=group: _generation_share(d, group),
            unit="%", device_class=None, calculated=True,
        ))

    sensors.append(SwedishGridSensor(
        coordinator, entry, "reported_production_total",
        "Summa rapporterad produktion", _total_production,
        calculated=True,
    ))
    sensors.append(SwedishGridSensor(
        coordinator, entry, "production_minus_consumption",
        "Rapporterad produktion minus förbrukning",
        _production_minus_consumption, calculated=True,
    ))

    for area in ("SE1", "SE2", "SE3", "SE4", "SE"):
        name = "Sverige" if area == "SE" else area
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"load_{area}",
            f"Elförbrukning {name}",
            lambda d, area=area: _number(d.get("load", {}).get(area)),
        ))

    for area, other in BORDERS:
        key = f"{area}_{other}"
        for direction, label in (("export", "Export"), ("import", "Import")):
            sensors.append(SwedishGridSensor(
                coordinator, entry, f"{direction}_{key}",
                f"{label} {area} {other}",
                lambda d, key=key, direction=direction: _border(d, key, direction),
                enabled_default=False,
            ))
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"net_{key}",
            f"Nettoexport {area} {other}",
            lambda d, key=key: _border_net(d, key),
            enabled_default=False,
        ))

    for direction, label in (("export", "Export Sverige"), ("import", "Import Sverige")):
        sensors.append(SwedishGridSensor(
            coordinator, entry, f"total_{direction}", label,
            lambda d, direction=direction: _total_flows(d, direction),
        ))
    sensors.append(SwedishGridSensor(
        coordinator, entry, "total_net", "Nettoexport Sverige", _total_net,
    ))

    # Statnett frequency uses an independent coordinator.
    frequency_coordinator = hass.data.get(
        DOMAIN, {}
    ).get(entry.entry_id)

    if frequency_coordinator is not None:
        sensors.append(
            NordicFrequencySensor(
                frequency_coordinator,
                entry,
            )
        )

    nuclear_coordinator = hass.data.get(DOMAIN + "_nuclear", {}).get(entry.entry_id)
    if nuclear_coordinator is not None:
        for reactor in REACTORS:
            for label, field in (
                ("Installerad effekt", "installed_mw"),
                ("Tillgänglig effekt", "available_mw"),
                ("Otillgänglig effekt", "unavailable_mw"),
                ("Tillgänglighet", "availability_pct"),
                ("Driftstatus", "status"),
            ):
                sensors.append(NuclearReactorSensor(nuclear_coordinator, entry, reactor, label, field))
        sensors.append(NuclearInstalledTotalSensor(nuclear_coordinator, entry))

    generation_coordinator = hass.data.get(DOMAIN + "_reactor_generation", {}).get(entry.entry_id)
    if generation_coordinator is not None:
        for reactor in REACTORS:
            sensors.append(ReactorActualGenerationSensor(generation_coordinator, entry, reactor))
        for plant, units in PLANT_UNITS.items():
            sensors.append(ReactorProductionTotalSensor(
                generation_coordinator, entry, plant.lower(),
                f"{plant} aktuell produktion totalt", (UNITS[u] for u in units),
            ))
        sensors.append(ReactorProductionTotalSensor(
            generation_coordinator, entry, "sweden",
            "Svensk kärnkraft aktuell produktion totalt", REACTORS,
        ))

    reserve_coordinator = hass.data.get(DOMAIN + "_strategic_reserve", {}).get(entry.entry_id)
    if reserve_coordinator is not None:
        sensors.extend([
            StrategicReserveStatusSensor(reserve_coordinator, entry),
            StrategicReserveCapacitySensor(reserve_coordinator, entry),
            StrategicReserveMessageSensor(reserve_coordinator, entry),
        ])

    # ENTSO-E 14.1.B – reported installed capacity in Sweden.
    capacity_coordinator = hass.data.get(
        DOMAIN + "_installed_capacity", {}
    ).get(entry.entry_id)

    if capacity_coordinator is not None:
        for group in ("nuclear", "hydro", "wind", "other", None):
            sensors.append(
                InstalledCapacitySensor(capacity_coordinator, entry, group)
            )

        for group in ("nuclear", "hydro", "wind", "other"):
            sensors.append(
                InstalledCapacityUtilizationSensor(
                    coordinator,
                    capacity_coordinator,
                    entry,
                    group,
                    _group_production,
                )
            )
    async_add_entities(sensors)

    # Register the sensor before its first request so that
    # Statnett errors cannot prevent other sensors from being created.
    if frequency_coordinator is not None:
        entry.async_create_background_task(
            hass,
            frequency_coordinator.async_refresh(),
            "Statnett frequency initial refresh",
        )
