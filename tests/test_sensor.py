
"""Tests for sensor availability, synchronized flows and diagnostics."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.svenska_kraftsystemet import (
    SwedishGridCoordinator,
    sensor,
)
from custom_components.svenska_kraftsystemet.statnett import (
    FrequencyReading,
)
from custom_components.svenska_kraftsystemet.statnett_coordinator import (
    StatnettFrequencyCoordinator,
)


NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
MOMENT = NOW - timedelta(minutes=45)
PREVIOUS = MOMENT - timedelta(minutes=15)
@pytest.fixture
def entry():
    return SimpleNamespace(entry_id="test-entry")


@pytest.fixture
def clock(monkeypatch):
    """Provide deterministic sensor evaluation time."""
    clock = SimpleNamespace(now=NOW)

    monkeypatch.setattr(
        sensor.dt_util,
        "utcnow",
        lambda: clock.now,
    )

    return clock


@pytest.fixture
def grid_data():
    """Create independent border and national snapshots."""

    flows = {
        f"{area}_{country}": {
            "export": 100.0,
            "import": 20.0,
        }
        for area, country in sensor.BORDERS
    }

    national_flows = {
        f"{area}_{country}": {
            "export": 80.0,
            "import": 10.0,
        }
        for area, country in sensor.BORDERS
    }

    production = {
        area: {
            "B12": 1000.0,
            "B14": 500.0,
            "B19": 300.0,
            "B20": 100.0,
        }
        for area in sensor.SWEDISH_AREAS
    }

    return {
        "moment": MOMENT,
        "production": production,
        "production_moment": MOMENT,
        "production_using_cached_data": False,
        "production_cache_age_minutes": 0.0,
        "production_last_successful_update_utc": NOW.isoformat(),
        "load": {"SE": 6000.0},
        "load_moment": MOMENT,
        "load_using_cached_data": False,
        "load_cache_age_minutes": 0.0,
        "load_last_successful_update_utc": NOW.isoformat(),
        "flows": flows,
        "flow_moments": {
            key: MOMENT for key in flows
        },
        "flow_using_cached_data": {
            key: False for key in flows
        },
        "flow_cache_age_minutes": {
            key: 0.0 for key in flows
        },
        "flow_last_successful_update_utc": {
            key: NOW.isoformat() for key in flows
        },
        "national_flows": national_flows,
        "national_flow_moment": PREVIOUS,
        "national_flow_using_cached_data": False,
        "national_flow_cache_age_minutes": 0.0,
        "national_flow_last_successful_update_utc": NOW.isoformat(),
        "errors": [],
    }
@pytest.fixture
def grid_environment(hass, entry, clock, grid_data):
    coordinator = SwedishGridCoordinator(
        hass, AsyncMock()
    )

    coordinator.async_set_updated_data(grid_data)

    def create(key, getter):
        return sensor.SwedishGridSensor(
            coordinator,
            entry,
            key,
            key,
            getter,
        )

    return coordinator, create, grid_data


@pytest.mark.parametrize(
    ("key", "getter", "per_border"),
    [
        (
            "total_export",
            lambda d: sensor._total_flows(d, "export"),
            80.0,
        ),
        (
            "total_import",
            lambda d: sensor._total_flows(d, "import"),
            10.0,
        ),
        (
            "total_net",
            sensor._total_net,
            70.0,
        ),
    ],
)
async def test_national_totals_use_synchronized_snapshot(
    grid_environment, key, getter, per_border
):
    coordinator, create, data = grid_environment

    entity = create(key, getter)

    assert entity.available is True
    assert entity.native_value == (
        per_border * len(sensor.BORDERS)
    )

    attrs = entity.extra_state_attributes

    assert attrs["data_group"] == "border_flows_total"
    assert attrs["data_time_utc"] == PREVIOUS.isoformat()
    assert attrs["data_age_minutes"] == 60.0
    assert attrs["using_cached_data"] is False
    assert attrs["cache_age_minutes"] == 0.0
    assert (
        attrs["last_successful_update_utc"]
        == NOW.isoformat()
    )


async def test_individual_border_uses_own_snapshot(
    grid_environment,
):
    coordinator, create, data = grid_environment

    area, country = sensor.BORDERS[0]
    key = f"{area}_{country}"

    entity = create(
        f"export_{key}",
        lambda d: sensor._border(d, key, "export"),
    )

    assert entity.available is True
    assert entity.native_value == 100.0

    attrs = entity.extra_state_attributes

    assert attrs["data_group"] == "border_flow"
    assert attrs["data_time_utc"] == MOMENT.isoformat()
    assert attrs["data_age_minutes"] == 45.0


@pytest.mark.parametrize(
    "missing",
    ["border", "export", "import", "timestamp"],
)
async def test_incomplete_national_snapshot_is_unavailable(
    grid_environment, missing
):
    coordinator, create, data = grid_environment

    area, country = sensor.BORDERS[0]
    key = f"{area}_{country}"

    if missing == "border":
        data["national_flows"].pop(key)
    elif missing == "timestamp":
        data["national_flow_moment"] = None
    else:
        data["national_flows"][key][missing] = None

    coordinator.async_set_updated_data(data)

    for getter in (
        lambda d: sensor._total_flows(d, "export"),
        lambda d: sensor._total_flows(d, "import"),
        sensor._total_net,
    ):
        entity = create("total_net", getter)

        assert entity.native_value is None
        assert entity.available is False


async def test_missing_national_snapshot_has_no_legacy_fallback(
    grid_environment,
):
    coordinator, create, data = grid_environment

    data.pop("national_flows")
    data.pop("national_flow_moment")

    coordinator.async_set_updated_data(data)

    entity = create(
        "total_export",
        lambda d: sensor._total_flows(d, "export"),
    )

    assert data["flows"]
    assert entity.native_value is None
    assert entity.available is False


async def test_zero_flow_is_available(grid_environment):
    coordinator, create, data = grid_environment

    for pair in data["national_flows"].values():
        pair["export"] = 0.0
        pair["import"] = 0.0

    coordinator.async_set_updated_data(data)

    entity = create("total_net", sensor._total_net)

    assert entity.native_value == 0.0
    assert entity.available is True


async def test_negative_net_flow_is_valid(grid_environment):
    coordinator, create, data = grid_environment

    for pair in data["national_flows"].values():
        pair["export"] = 10.0
        pair["import"] = 80.0

    coordinator.async_set_updated_data(data)

    entity = create("total_net", sensor._total_net)

    assert entity.native_value == (
        -70.0 * len(sensor.BORDERS)
    )
    assert entity.available is True


async def test_national_cache_diagnostics(
    grid_environment, clock
):
    coordinator, create, data = grid_environment

    clock.now = NOW + timedelta(minutes=15)

    data["national_flow_using_cached_data"] = True
    data["national_flow_cache_age_minutes"] = 15.0

    coordinator.async_set_updated_data(data)

    entity = create("total_net", sensor._total_net)

    attrs = entity.extra_state_attributes

    assert entity.available is True
    assert attrs["using_cached_data"] is True
    assert attrs["cache_age_minutes"] == 15.0
    assert attrs["data_age_minutes"] == 75.0
    assert attrs["data_time_utc"] == PREVIOUS.isoformat()
    assert (
        attrs["last_successful_update_utc"]
        == NOW.isoformat()
    )


async def test_border_cache_diagnostics(
    grid_environment, clock
):
    coordinator, create, data = grid_environment

    area, country = sensor.BORDERS[0]
    key = f"{area}_{country}"

    clock.now = NOW + timedelta(minutes=15)

    data["flow_using_cached_data"][key] = True
    data["flow_cache_age_minutes"][key] = 15.0

    coordinator.async_set_updated_data(data)

    entity = create(
        f"net_{key}",
        lambda d: sensor._border_net(d, key),
    )

    attrs = entity.extra_state_attributes

    assert entity.native_value == 80.0
    assert entity.available is True
    assert attrs["using_cached_data"] is True
    assert attrs["cache_age_minutes"] == 15.0
    assert attrs["data_age_minutes"] == 60.0
    assert attrs["data_time_utc"] == MOMENT.isoformat()


async def test_production_and_load_diagnostics(
    grid_environment, clock
):
    coordinator, create, data = grid_environment

    clock.now = NOW + timedelta(minutes=15)

    data["load_using_cached_data"] = True
    data["load_cache_age_minutes"] = 15.0

    coordinator.async_set_updated_data(data)

    production = create(
        "production_total",
        sensor._total_production,
    )

    load = create(
        "load_SE",
        lambda d: d.get("load", {}).get("SE"),
    )

    assert production.native_value == 7600.0
    assert load.native_value == 6000.0

    assert (
        production.extra_state_attributes["using_cached_data"]
        is False
    )

    attrs = load.extra_state_attributes

    assert attrs["data_group"] == "consumption"
    assert attrs["using_cached_data"] is True
    assert attrs["cache_age_minutes"] == 15.0
    assert attrs["data_age_minutes"] == 60.0


async def test_production_balance_with_matching_timestamps(
    grid_environment,
):
    coordinator, create, data = grid_environment

    entity = create(
        "production_minus_consumption",
        sensor._production_minus_consumption,
    )

    assert entity.available is True
    assert entity.native_value == 1600.0

    attrs = entity.extra_state_attributes

    assert attrs["data_time_utc"] == MOMENT.isoformat()
    assert attrs["production_time_utc"] == MOMENT.isoformat()
    assert attrs["consumption_time_utc"] == MOMENT.isoformat()


async def test_production_balance_rejects_mixed_timestamps(
    grid_environment,
):
    coordinator, create, data = grid_environment

    data["load_moment"] = PREVIOUS

    coordinator.async_set_updated_data(data)

    entity = create(
        "production_minus_consumption",
        sensor._production_minus_consumption,
    )

    assert entity.native_value is None
    assert entity.available is False

    attrs = entity.extra_state_attributes

    assert attrs["data_time_utc"] is None
    assert attrs["production_time_utc"] == MOMENT.isoformat()
    assert attrs["consumption_time_utc"] == PREVIOUS.isoformat()


async def test_coordinator_failure_overrides_grid_value(
    grid_environment,
):
    coordinator, create, data = grid_environment

    entity = create("total_net", sensor._total_net)

    assert entity.available is True

    coordinator.last_update_success = False

    assert entity.available is False


async def test_grid_sensor_unique_id_is_preserved(
    grid_environment,
):
    coordinator, create, data = grid_environment

    entity = create("total_net", sensor._total_net)

    assert entity.unique_id == "test-entry_total_net"

@pytest.fixture
def frequency_environment(hass, entry, clock):
    coordinator = StatnettFrequencyCoordinator(
        hass, AsyncMock()
    )

    reading = FrequencyReading(
        value=49.9876,
        period_start_utc=NOW,
        period_end_utc=NOW,
        published_at_utc=None,
    )

    coordinator.last_successful_update_utc = NOW
    coordinator.async_set_updated_data(reading)

    entity = sensor.NordicFrequencySensor(
        coordinator, entry
    )

    return coordinator, entity, reading


async def test_frequency_sensor_value_and_attributes(
    frequency_environment,
):
    coordinator, entity, reading = frequency_environment

    assert entity.available is True
    assert entity.native_value == 49.9876
    assert entity.native_unit_of_measurement == "Hz"
    assert entity.unique_id == "test-entry_nordic_frequency"
    assert entity.suggested_display_precision == 2

    attrs = entity.extra_state_attributes

    assert attrs["source"] == "Statnett"
    assert "dataset_id" not in attrs
    assert attrs["is_live"] is False
    assert attrs["update_interval_seconds"] == 30
    assert attrs["using_cached_data"] is False
    assert attrs["cache_age_minutes"] == 0.0
    assert attrs["data_age_minutes"] == 0.0
    assert attrs["data_age_seconds"] == 0.0
    assert attrs["data_time_utc"] == NOW.isoformat()
    assert attrs["measurement_start_utc"] == NOW.isoformat()
    assert attrs["measurement_time_utc"] == NOW.isoformat()
    assert attrs["published_at_utc"] is None


async def test_frequency_sensor_device_identity(
    frequency_environment,
):
    coordinator, entity, reading = frequency_environment

    device = entity.device_info

    assert device["identifiers"] == {
        (sensor.DOMAIN, "test-entry_fingrid")
    }
    assert device["name"] == "Nordisk nätfrekvens"
    assert device["manufacturer"] == "Statnett"
    assert device["model"] == "Nordic grid frequency"

    assert entity.unique_id == "test-entry_nordic_frequency"


async def test_frequency_sensor_cache_attributes(
    frequency_environment, clock
):
    coordinator, entity, reading = frequency_environment

    clock.now = NOW + timedelta(minutes=2)
    coordinator.using_cached_data = True

    assert entity.available is True
    assert entity.native_value == 49.9876

    attrs = entity.extra_state_attributes

    assert attrs["using_cached_data"] is True
    assert attrs["cache_age_minutes"] == 2.0
    assert attrs["data_age_minutes"] == 2.0
    assert attrs["data_age_seconds"] == 120.0
    assert attrs["data_time_utc"] == NOW.isoformat()
    assert (
        attrs["last_successful_update_utc"]
        == NOW.isoformat()
    )


async def test_frequency_sensor_age_in_seconds(
    frequency_environment, clock
):
    coordinator, entity, reading = frequency_environment

    clock.now = NOW + timedelta(seconds=1.8)

    attrs = entity.extra_state_attributes

    assert entity.available is True
    assert attrs["data_age_seconds"] == 1.8
    assert attrs["data_age_minutes"] == 0.0


@pytest.mark.parametrize(
    ("seconds", "available"),
    [
        (-1, False),
        (0, True),
        (299, True),
        (300, True),
        (301, False),
    ],
)
async def test_frequency_sensor_measurement_age(
    frequency_environment, clock, seconds, available
):
    coordinator, entity, reading = frequency_environment

    clock.now = NOW + timedelta(seconds=seconds)

    assert entity.available is available


async def test_frequency_coordinator_failure_overrides_value(
    frequency_environment,
):
    coordinator, entity, reading = frequency_environment

    coordinator.last_update_success = False

    assert entity.available is False


async def test_frequency_sensor_without_reading(
    frequency_environment,
):
    coordinator, entity, reading = frequency_environment

    coordinator.last_successful_update_utc = None
    coordinator.async_set_updated_data(None)

    assert entity.native_value is None
    assert entity.available is False

    attrs = entity.extra_state_attributes

    assert attrs["data_time_utc"] is None
    assert attrs["data_age_minutes"] is None
    assert attrs["data_age_seconds"] is None
    assert attrs["cache_age_minutes"] is None
    assert attrs["last_successful_update_utc"] is None
