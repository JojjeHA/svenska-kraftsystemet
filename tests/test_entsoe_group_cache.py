
"""Tests for independent ENTSO-E group caching."""

from datetime import datetime, timedelta, timezone

import pytest


NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
MOMENT = NOW - timedelta(minutes=45)
VALUES = {"SE": 18000.0}


@pytest.fixture
def cache(load_module):
    """Create an empty cache for each test."""
    module = load_module("entsoe_group_cache")
    return module.EntsoeGroupCache()


def seed(cache, group="load"):
    """Store an initial valid measurement."""
    return cache.resolve(
        group, VALUES, MOMENT, NOW, valid=True
    )


def test_valid_measurement(cache):
    result = seed(cache)

    assert result["values"] == VALUES
    assert result["moment"] == MOMENT
    assert result["using_cached_data"] is False
    assert result["cache_age_minutes"] == 0.0
    assert result["data_age_minutes"] == 45.0
    assert result["last_successful_update_utc"] == NOW.isoformat()


def test_failure_without_previous_measurement(cache):
    result = cache.resolve(
        "load", {}, MOMENT, NOW, valid=False
    )

    assert result is None


def test_temporary_api_failure(cache):
    seed(cache)

    result = cache.resolve(
        "load", {}, MOMENT,
        NOW + timedelta(minutes=15),
        valid=False,
    )

    assert result["values"] == VALUES
    assert result["moment"] == MOMENT
    assert result["using_cached_data"] is True
    assert result["cache_age_minutes"] == 15.0
    assert result["data_age_minutes"] == 60.0
    assert result["last_successful_update_utc"] == NOW.isoformat()


@pytest.mark.parametrize(
    ("minutes", "available"),
    [(59, True), (60, False), (61, False)],
)
def test_cache_expiration(cache, minutes, available):
    seed(cache)

    result = cache.resolve(
        "load", {}, MOMENT,
        NOW + timedelta(minutes=minutes),
        valid=False,
    )

    assert (result is not None) is available


def test_repeated_valid_measurement(cache):
    seed(cache)

    checked_at = NOW + timedelta(minutes=15)

    result = cache.resolve(
        "load", VALUES, MOMENT,
        checked_at, valid=True,
    )

    assert result["moment"] == MOMENT
    assert result["using_cached_data"] is False
    assert result["cache_age_minutes"] == 0.0
    assert result["data_age_minutes"] == 60.0
    assert (
        result["last_successful_update_utc"]
        == checked_at.isoformat()
    )


def test_repeated_measurement_renews_verification(cache):
    seed(cache)

    checked_at = NOW + timedelta(minutes=45)

    cache.resolve(
        "load", VALUES, MOMENT,
        checked_at, valid=True,
    )

    result = cache.resolve(
        "load", {}, MOMENT,
        NOW + timedelta(minutes=75),
        valid=False,
    )

    assert result["using_cached_data"] is True
    assert result["cache_age_minutes"] == 30.0
    assert result["data_age_minutes"] == 120.0
    assert result["moment"] == MOMENT


def test_corrected_measurement_at_same_timestamp(cache):
    seed(cache)

    corrected = {"SE": 18100.0}

    result = cache.resolve(
        "load", corrected, MOMENT,
        NOW + timedelta(minutes=15),
        valid=True,
    )

    assert result["values"] == corrected
    assert result["moment"] == MOMENT
    assert result["using_cached_data"] is False


def test_older_measurement_cannot_replace_newer(cache):
    seed(cache)

    result = cache.resolve(
        "load",
        {"SE": 17000.0},
        MOMENT - timedelta(minutes=15),
        NOW + timedelta(minutes=15),
        valid=True,
    )

    assert result["values"] == VALUES
    assert result["moment"] == MOMENT
    assert result["using_cached_data"] is True
    assert result["last_successful_update_utc"] == NOW.isoformat()


def test_new_measurement_restores_normal_operation(cache):
    seed(cache)

    cache.resolve(
        "load", {}, MOMENT,
        NOW + timedelta(minutes=15),
        valid=False,
    )

    new_moment = MOMENT + timedelta(minutes=15)
    new_values = {"SE": 18500.0}

    result = cache.resolve(
        "load", new_values, new_moment,
        NOW + timedelta(minutes=30),
        valid=True,
    )

    assert result["values"] == new_values
    assert result["moment"] == new_moment
    assert result["using_cached_data"] is False
    assert result["cache_age_minutes"] == 0.0


@pytest.mark.parametrize(
    ("minutes", "available"),
    [(359, True), (360, True), (361, False)],
)
def test_absolute_measurement_age(cache, minutes, available):
    moment = NOW - timedelta(minutes=minutes)

    result = cache.resolve(
        "load", VALUES, moment, NOW, valid=True
    )

    assert (result is not None) is available


def test_cached_measurement_exceeds_absolute_age(cache):
    moment = NOW - timedelta(hours=5, minutes=45)

    cache.resolve(
        "load", VALUES, moment, NOW, valid=True
    )

    result = cache.resolve(
        "load", {}, moment,
        NOW + timedelta(minutes=16),
        valid=False,
    )

    assert result is None


def test_repeated_measurement_cannot_exceed_absolute_age(cache):
    moment = NOW - timedelta(hours=5, minutes=45)

    cache.resolve(
        "load", VALUES, moment, NOW, valid=True
    )

    result = cache.resolve(
        "load", VALUES, moment,
        NOW + timedelta(minutes=16),
        valid=True,
    )

    assert result is None


def test_future_measurement_is_rejected(cache):
    result = cache.resolve(
        "load", VALUES,
        NOW + timedelta(minutes=15),
        NOW, valid=True,
    )

    assert result is None


def test_negative_cache_age_is_rejected(cache):
    seed(cache)

    result = cache.resolve(
        "load", {}, MOMENT,
        NOW - timedelta(minutes=1),
        valid=False,
    )

    assert result is None


def test_groups_are_independent(cache):
    seed(cache, "load")

    production = {"SE": 20000.0}

    cache.resolve(
        "production", production,
        MOMENT, NOW, valid=True,
    )

    result = cache.resolve(
        "load", {}, MOMENT,
        NOW + timedelta(minutes=15),
        valid=False,
    )

    assert result["values"] == VALUES

    result = cache.resolve(
        "production", {}, MOMENT,
        NOW + timedelta(minutes=15),
        valid=False,
    )

    assert result["values"] == production


def test_cache_protects_original_values(cache):
    values = {"SE3_FI": {"export": 500.0, "import": 0.0}}

    result = cache.resolve(
        "national_flows", values,
        MOMENT, NOW, valid=True,
    )

    values["SE3_FI"]["export"] = 9999.0
    result["values"]["SE3_FI"]["export"] = 8888.0

    cached = cache.resolve(
        "national_flows", {}, MOMENT,
        NOW + timedelta(minutes=15),
        valid=False,
    )

    assert cached["values"]["SE3_FI"]["export"] == 500.0


def test_cache_is_not_persistent(cache, load_module):
    seed(cache)

    module = load_module("entsoe_group_cache")
    new_cache = module.EntsoeGroupCache()

    result = new_cache.resolve(
        "load", {}, MOMENT, NOW, valid=False
    )

    assert result is None
