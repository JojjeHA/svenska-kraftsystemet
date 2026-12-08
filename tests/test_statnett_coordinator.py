"""Tests for the Statnett frequency coordinator."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from custom_components.svenska_kraftsystemet import (
    statnett_coordinator as module,
)
from custom_components.svenska_kraftsystemet.statnett import (
    FrequencyReading,
    StatnettAPIError,
)


NOW = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)


class FrozenDateTime(datetime):
    """Provide deterministic UTC timestamps."""

    current = NOW

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls.current.replace(tzinfo=None)

        return cls.current.astimezone(tz)


def make_reading(moment=NOW, value=49.9909):
    return FrequencyReading(
        value=value,
        period_start_utc=moment,
        period_end_utc=moment,
        published_at_utc=None,
    )


@pytest.fixture
def environment(hass, monkeypatch):
    monkeypatch.setattr(FrozenDateTime, "current", NOW)
    monkeypatch.setattr(module, "datetime", FrozenDateTime)

    client = AsyncMock()
    client.fetch_latest_frequency.return_value = make_reading()

    coordinator = module.StatnettFrequencyCoordinator(
        hass, client
    )

    return coordinator, client


def test_update_interval(environment):
    coordinator, _ = environment

    assert coordinator.update_interval == timedelta(seconds=30)


async def test_successful_update(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.data.value == 49.9909
    assert coordinator.using_cached_data is False
    assert coordinator.last_successful_update_utc == NOW

    client.fetch_latest_frequency.assert_awaited_once()


async def test_transient_failure_preserves_reading(environment):
    coordinator, client = environment

    await coordinator.async_refresh()
    original = coordinator.data

    FrozenDateTime.current = NOW + timedelta(seconds=30)

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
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
async def test_cache_age_limit(environment, seconds, available):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(seconds=seconds)

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is available
    assert coordinator.using_cached_data is available


async def test_failure_without_previous_reading(environment):
    coordinator, client = environment

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.data is None
    assert coordinator.using_cached_data is False


@pytest.mark.parametrize(
    "status",
    [400, 401, 403, 404],
)
async def test_permanent_http_error_clears_cache(
    environment, status
):
    coordinator, client = environment

    await coordinator.async_refresh()

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        f"Statnett API returned HTTP {status}",
        retryable=False,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False
    assert coordinator.last_successful_update_utc is None
    assert coordinator._last_valid_reading is None

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False


async def test_permanent_validation_error(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Invalid frequency response",
        retryable=False,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False
    assert coordinator._last_valid_reading is None


@pytest.mark.parametrize(
    "seconds",
    [-301, 1],
)
async def test_invalid_initial_measurement_age(
    environment, seconds
):
    coordinator, client = environment

    client.fetch_latest_frequency.return_value = make_reading(
        NOW + timedelta(seconds=seconds)
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.data is None
    assert coordinator.using_cached_data is False


async def test_older_measurement_preserves_newer_cache(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(seconds=30)

    client.fetch_latest_frequency.return_value = make_reading(
        NOW - timedelta(seconds=10),
        value=49.8,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is True
    assert coordinator.data.value == 49.9909
    assert coordinator.data.period_end_utc == NOW
    assert coordinator.last_successful_update_utc == NOW


async def test_future_measurement_uses_valid_cache(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    client.fetch_latest_frequency.return_value = make_reading(
        NOW + timedelta(seconds=10),
        value=50.1,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is True
    assert coordinator.data.period_end_utc == NOW


async def test_repeated_measurement_preserves_timestamp(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(seconds=30)

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.period_end_utc == NOW
    assert (
        coordinator.last_successful_update_utc
        == FrozenDateTime.current
    )


async def test_repeated_measurement_expires(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=4)

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True

    FrozenDateTime.current = NOW + timedelta(seconds=301)

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False
    assert coordinator.using_cached_data is False


async def test_recovery_after_transient_failure(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(seconds=30)

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.using_cached_data is True

    FrozenDateTime.current = NOW + timedelta(seconds=60)

    client.fetch_latest_frequency.side_effect = None
    client.fetch_latest_frequency.return_value = make_reading(
        FrozenDateTime.current,
        value=50.0123,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.value == 50.0123
    assert (
        coordinator.data.period_end_utc
        == FrozenDateTime.current
    )
    assert (
        coordinator.last_successful_update_utc
        == FrozenDateTime.current
    )


async def test_recovery_after_cache_expiration(environment):
    coordinator, client = environment

    await coordinator.async_refresh()

    FrozenDateTime.current = NOW + timedelta(minutes=6)

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is False

    client.fetch_latest_frequency.side_effect = None
    client.fetch_latest_frequency.return_value = make_reading(
        FrozenDateTime.current,
        value=50.0234,
    )

    await coordinator.async_refresh()

    assert coordinator.last_update_success is True
    assert coordinator.using_cached_data is False
    assert coordinator.data.value == 50.0234


async def test_new_coordinator_has_no_persistent_cache(
    hass, environment
):
    coordinator, client = environment

    await coordinator.async_refresh()

    new_coordinator = module.StatnettFrequencyCoordinator(
        hass, client
    )

    client.fetch_latest_frequency.side_effect = StatnettAPIError(
        "Simulated timeout",
        retryable=True,
    )

    await new_coordinator.async_refresh()

    assert new_coordinator.last_update_success is False
    assert new_coordinator.data is None
    assert new_coordinator.using_cached_data is False
