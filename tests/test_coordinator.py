
"""Tests for Svenska kraftsystemet data coordinators."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components import svenska_kraftsystemet as integration
from custom_components.svenska_kraftsystemet.api import EntsoeAPIError
from custom_components.svenska_kraftsystemet.fingrid import (
    FingridAPIError,
    FrequencyReading,
)


NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)


class FrozenDateTime(datetime):
    """Provide deterministic UTC timestamps."""

    current = NOW

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls.current.replace(tzinfo=None)

        return cls.current.astimezone(tz)


def make_reading(moment=NOW, value=49.987):
    """Create a simulated frequency measurement."""

    return FrequencyReading(
        value=value,
        period_start_utc=moment - timedelta(minutes=1),
        period_end_utc=moment,
        published_at_utc=moment,
    )


@pytest.fixture
def frequency_environment(hass, monkeypatch):
    """Create a real HA coordinator with a simulated API client."""

    monkeypatch.setattr(FrozenDateTime, "current", NOW)
    monkeypatch.setattr(integration, "datetime", FrozenDateTime)

    client = AsyncMock()
    client.fetch_latest_frequency.return_value = make_reading()

    coordinator = integration.FingridFrequencyCoordinator(
        hass, client
    )

    return coordinator, client


async def test_successful_frequency_update(frequency_environment):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.data.value == 49.987
    assert coordinator.using_cached_data is False
    assert coordinator.last_successful_update_utc == NOW


async def test_transient_failure_preserves_reading(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()
    original = coordinator.data

    FrozenDateTime.current = NOW + timedelta(minutes=1)

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated connection failure",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.data == original
    assert coordinator.using_cached_data is True
    assert coordinator.last_successful_update_utc == NOW
    assert coordinator.data.period_end_utc == NOW


@pytest.mark.parametrize(
    ("seconds", "available"),
    [(299, True), (300, True), (301, False)],
)
async def test_frequency_cache_age_limit(
    frequency_environment, seconds, available
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(seconds=seconds)

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is available
    assert coordinator.using_cached_data is available


async def test_failure_without_previous_reading(
    frequency_environment,
):
    coordinator, client = frequency_environment

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.data is None
    assert coordinator.using_cached_data is False


@pytest.mark.parametrize("status", [401, 403])
async def test_authentication_error_clears_cache(
    frequency_environment, status
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=1)

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        f"Fingrid API returned HTTP {status}",
        retryable=False,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False
    assert coordinator.last_successful_update_utc is None
    assert coordinator._last_valid_reading is None

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False


async def test_permanent_validation_error(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Invalid frequency response",
        retryable=False,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False
    assert coordinator._last_valid_reading is None


@pytest.mark.parametrize("seconds", [-301, 1])
async def test_invalid_initial_measurement_age(
    frequency_environment, seconds
):
    coordinator, client = frequency_environment

    client.fetch_latest_frequency.return_value = make_reading(
        NOW + timedelta(seconds=seconds)
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.data is None
    assert coordinator.using_cached_data is False


async def test_older_measurement_preserves_newer_cache(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=1)

    client.fetch_latest_frequency.return_value = make_reading(
        NOW - timedelta(minutes=1),
        value=49.8,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is True
    assert coordinator.data.value == 49.987
    assert coordinator.data.period_end_utc == NOW
    assert coordinator.last_successful_update_utc == NOW


async def test_future_measurement_uses_valid_cache(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    client.fetch_latest_frequency.return_value = make_reading(
        NOW + timedelta(minutes=1),
        value=50.1,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is True
    assert coordinator.data.period_end_utc == NOW


async def test_repeated_measurement_preserves_timestamp(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=2)

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.period_end_utc == NOW
    assert (
        coordinator.last_successful_update_utc
        == FrozenDateTime.current
    )


async def test_repeated_measurement_expires(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=4)

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True

    FrozenDateTime.current = NOW + timedelta(
        minutes=5, seconds=1
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False


async def test_recovery_after_transient_failure(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=1)

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.using_cached_data is True

    FrozenDateTime.current = NOW + timedelta(minutes=2)

    client.fetch_latest_frequency.side_effect = None
    client.fetch_latest_frequency.return_value = make_reading(
        FrozenDateTime.current,
        value=50.012,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.value == 50.012
    assert (
        coordinator.data.period_end_utc
        == FrozenDateTime.current
    )
    assert (
        coordinator.last_successful_update_utc
        == FrozenDateTime.current
    )


async def test_recovery_after_cache_expiration(
    frequency_environment,
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=6)

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False

    client.fetch_latest_frequency.side_effect = None
    client.fetch_latest_frequency.return_value = make_reading(
        FrozenDateTime.current,
        value=50.02,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.value == 50.02


async def test_new_coordinator_has_no_persistent_cache(
    hass, frequency_environment
):
    coordinator, client = frequency_environment

    await coordinator.async_refresh()

    new_coordinator = integration.FingridFrequencyCoordinator(
        hass, client
    )

    client.fetch_latest_frequency.side_effect = FingridAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await new_coordinator.async_refresh()

    assert new_coordinator.last_update_success is False
    assert new_coordinator.data is None
    assert new_coordinator.using_cached_data is False


async def test_entsoe_successful_update(hass):
    client = AsyncMock()

    snapshot = {
        "production": {"SE": 20000.0},
        "load": {"SE": 18000.0},
        "errors": [],
    }

    client.collect.return_value = snapshot

    coordinator = integration.SwedishGridCoordinator(
        hass, client
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.data == snapshot


async def test_entsoe_failure_marks_coordinator_unavailable(hass):
    client = AsyncMock()

    coordinator = integration.SwedishGridCoordinator(
        hass, client
    )

    client.collect.side_effect = EntsoeAPIError(
        "No verified production, load or flow data"
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False


async def test_entsoe_error_converted_to_update_failed(hass):
    client = AsyncMock()

    coordinator = integration.SwedishGridCoordinator(
        hass, client
    )

    client.collect.side_effect = EntsoeAPIError(
        "Simulated API failure"
    )

    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_coordinators_are_independent(
    hass, frequency_environment
):
    frequency, fingrid_client = frequency_environment

    entsoe_client = AsyncMock()

    entsoe_client.collect.side_effect = EntsoeAPIError(
        "Simulated ENTSO-E failure"
    )

    entsoe = integration.SwedishGridCoordinator(
        hass, entsoe_client
    )

    await frequency.async_refresh()
    await entsoe.async_refresh()

    assert frequency.last_update_success is True
    assert frequency.data.value == 49.987
    assert entsoe.last_update_success is False
