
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
    assert entity.suggested_display_precision == 4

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
