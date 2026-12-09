"""Tests for Svenska kraftsystemet data coordinators."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components import svenska_kraftsystemet as integration
from custom_components.svenska_kraftsystemet.api import EntsoeAPIError
from custom_components.svenska_kraftsystemet.statnett import (
    FrequencyReading,
    StatnettAPIError,
)
from custom_components.svenska_kraftsystemet.statnett_coordinator import (
    StatnettFrequencyCoordinator,
)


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


async def test_coordinators_are_independent(hass):
    statnett_client = AsyncMock()

    now = datetime.now(timezone.utc)

    statnett_client.fetch_latest_frequency.return_value = (
        FrequencyReading(
            value=49.9876,
            period_start_utc=now,
            period_end_utc=now,
            published_at_utc=None,
        )
    )

    frequency = StatnettFrequencyCoordinator(
        hass, statnett_client
    )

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
    assert frequency.data.value == 49.9876
    assert entsoe.last_update_success is False


async def test_statnett_failure_does_not_affect_entsoe(hass):
    statnett_client = AsyncMock()

    statnett_client.fetch_latest_frequency.side_effect = (
        StatnettAPIError(
            "Simulated Statnett connection failure",
            retryable=True,
        )
    )

    frequency = StatnettFrequencyCoordinator(
        hass, statnett_client
    )

    entsoe_client = AsyncMock()

    snapshot = {
        "production": {"SE": 20000.0},
        "load": {"SE": 18000.0},
        "errors": [],
    }

    entsoe_client.collect.return_value = snapshot

    entsoe = integration.SwedishGridCoordinator(
        hass, entsoe_client
    )

    await frequency.async_refresh()
    await entsoe.async_refresh()

    assert frequency.last_update_success is False
    assert frequency.data is None
    assert entsoe.last_update_success is True
    assert entsoe.data == snapshot
