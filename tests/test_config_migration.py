"""Tests for migration from Fingrid to Statnett."""

import pytest

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.svenska_kraftsystemet import async_migrate_entry
from custom_components.svenska_kraftsystemet.config_flow import (
    SwedishGridConfigFlow,
)
from custom_components.svenska_kraftsystemet.const import (
    DOMAIN,
    CONF_API_KEY,
)


@pytest.mark.parametrize(
    ("legacy_data", "legacy_options"),
    [
        ({}, {}),
        ({"fingrid_api_key": "old-key"}, {}),
        ({}, {"fingrid_api_key": "old-key"}),
        (
            {"fingrid_api_key": "old-data-key"},
            {"fingrid_api_key": "old-options-key"},
        ),
    ],
)
async def test_migrate_version_one(
    hass, legacy_data, legacy_options
):
    """Remove obsolete credentials and preserve unrelated settings."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Svenska kraftsystemet",
        unique_id="se_entsoe",
        version=1,
        data={
            CONF_API_KEY: "test-entsoe-key",
            "other_data": "preserved",
            **legacy_data,
        },
        options={
            "other_option": True,
            **legacy_options,
        },
    )

    entry.add_to_hass(hass)

    original_entry_id = entry.entry_id
    original_unique_id = entry.unique_id
    original_title = entry.title

    assert await async_migrate_entry(hass, entry) is True

    assert entry.version == 2

    assert dict(entry.data) == {
        CONF_API_KEY: "test-entsoe-key",
        "other_data": "preserved",
    }

    assert dict(entry.options) == {
        "other_option": True,
    }

    assert entry.entry_id == original_entry_id
    assert entry.unique_id == original_unique_id
    assert entry.title == original_title


async def test_version_two_is_unchanged(hass):
    """Do not modify an already migrated configuration."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        data={
            CONF_API_KEY: "test-entsoe-key",
        },
        options={
            "other_option": True,
        },
    )

    entry.add_to_hass(hass)

    original_data = dict(entry.data)
    original_options = dict(entry.options)

    assert await async_migrate_entry(hass, entry) is True

    assert entry.version == 2
    assert dict(entry.data) == original_data
    assert dict(entry.options) == original_options


async def test_migration_is_idempotent(hass):
    """Repeated migration must not change the migrated entry."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        data={
            CONF_API_KEY: "test-entsoe-key",
        },
        options={
            "fingrid_api_key": "old-key",
        },
    )

    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry) is True

    migrated_data = dict(entry.data)
    migrated_options = dict(entry.options)

    assert await async_migrate_entry(hass, entry) is True

    assert entry.version == 2
    assert dict(entry.data) == migrated_data
    assert dict(entry.options) == migrated_options


async def test_future_version_is_rejected(hass):
    """Do not downgrade an unsupported configuration version."""

    entry = MockConfigEntry(
        domain=DOMAIN,
        version=3,
        data={
            CONF_API_KEY: "test-entsoe-key",
        },
        options={
            "other_option": True,
        },
    )

    entry.add_to_hass(hass)

    original_data = dict(entry.data)
    original_options = dict(entry.options)

    assert await async_migrate_entry(hass, entry) is False

    assert entry.version == 3
    assert dict(entry.data) == original_data
    assert dict(entry.options) == original_options


def test_config_flow_version():
    """New installations must use the current configuration version."""

    assert SwedishGridConfigFlow.VERSION == 2
