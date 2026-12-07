
"""Tests for ENTSO-E collection and synchronized national flows."""

from datetime import datetime, timedelta, timezone

import pytest


NOW = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
LATEST = NOW - timedelta(minutes=45)
PREVIOUS = LATEST - timedelta(minutes=15)
STEP = timedelta(minutes=15)


class FrozenDateTime(datetime):
    """Provide deterministic UTC timestamps."""

    current = NOW

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls.current.replace(tzinfo=None)
        return cls.current.astimezone(tz)


def reading(moment, value, psr=None):
    """Create one simulated reporting interval."""
    return {
        "psr": psr,
        "business": None,
        "mw": value,
        "valid_from": moment,
        "valid_to": moment + STEP,
        "curve": "A01",
    }


@pytest.fixture
def environment(load_module, monkeypatch):
    """Create an ENTSO-E client with simulated API responses."""

    api = load_module("api")

    monkeypatch.setattr(FrozenDateTime, "current", NOW)
    monkeypatch.setattr(api, "datetime", FrozenDateTime)
    monkeypatch.setattr(api, "RETRY_BASE_DELAY_SECONDS", 0)

    client = api.EntsoeClient(None, "test-key")

    datasets = {}
    calls = []

    for area in api.SWEDISH_AREAS:
        datasets[("A75", area)] = [
            reading(moment, value, psr)
            for moment in (LATEST, PREVIOUS)
            for psr, value in (
                ("B12", 1000.0),
                ("B14", 500.0),
                ("B19", 300.0),
                ("B20", 100.0),
            )
        ]

    for area in (*api.SWEDISH_AREAS, "SE"):
        value = 6000.0 if area == "SE" else 1500.0

        datasets[("A65", area)] = [
            reading(LATEST, value),
            reading(PREVIOUS, value),
        ]

    for area, country in api.BORDERS:
        datasets[("A11", area, country)] = [
            reading(LATEST, 100.0),
            reading(PREVIOUS, 80.0),
        ]

        datasets[("A11", country, area)] = [
            reading(LATEST, 20.0),
            reading(PREVIOUS, 10.0),
        ]

    async def fake_request(
        *,
        document,
        period_start,
        period_end,
        area=None,
        source=None,
        dest=None,
    ):
        if document == "A11":
            key = (document, source, dest)
        else:
            key = (document, area)

        calls.append(key)

        result = datasets.get(key, [])

        if isinstance(result, Exception):
            raise result

        return result

    monkeypatch.setattr(client, "_request", fake_request)

    return api, client, datasets, calls


async def test_normal_collection(environment):
    api, client, datasets, calls = environment

    result = await client.collect()

    assert result["production_moment"] == LATEST
    assert result["load_moment"] == LATEST
    assert result["national_flow_moment"] == LATEST
    assert result["load"]["SE"] == 6000.0
    assert len(result["national_flows"]) == len(api.BORDERS)
    assert result["national_flow_using_cached_data"] is False
    assert result["national_flow_data_age_minutes"] == 45.0
    assert result["errors"] == []


async def test_no_additional_api_requests(environment):
    api, client, datasets, calls = environment

    await client.collect()

    expected = (
        len(api.SWEDISH_AREAS)
        + len(api.SWEDISH_AREAS)
        + 1
        + 2 * len(api.BORDERS)
    )

    assert len(calls) == expected
    assert len(set(calls)) == expected


async def test_delayed_border_uses_common_timestamp(environment):
    api, client, datasets, calls = environment

    area, country = api.BORDERS[0]
    key = f"{area}_{country}"

    datasets[("A11", area, country)] = [
        reading(PREVIOUS, 80.0)
    ]

    result = await client.collect()

    assert result["national_flow_moment"] == PREVIOUS
    assert result["flow_moments"][key] == PREVIOUS
    assert result["national_flow_using_cached_data"] is False
    assert result["national_flow_data_age_minutes"] == 60.0

    for pair in result["national_flows"].values():
        assert pair["export"] == 80.0
        assert pair["import"] == 10.0

    other_area, other_country = api.BORDERS[1]
    other_key = f"{other_area}_{other_country}"

    assert result["flow_moments"][other_key] == LATEST
    assert result["flows"][other_key]["export"] == 100.0


async def test_no_common_timestamp(environment):
    api, client, datasets, calls = environment

    first_area, first_country = api.BORDERS[0]
    second_area, second_country = api.BORDERS[1]

    datasets[("A11", first_area, first_country)] = [
        reading(PREVIOUS, 80.0)
    ]

    datasets[("A11", second_area, second_country)] = [
        reading(LATEST, 100.0)
    ]

    result = await client.collect()

    assert result["national_flow_moment"] is None
    assert result["national_flows"] == {}
    assert "national_flows_unavailable" in result["errors"]

    first_key = f"{first_area}_{first_country}"
    second_key = f"{second_area}_{second_country}"

    assert result["flow_moments"][first_key] == PREVIOUS
    assert result["flow_moments"][second_key] == LATEST


async def test_missing_direction_is_not_zero(environment):
    api, client, datasets, calls = environment

    area, country = api.BORDERS[0]
    key = f"{area}_{country}"

    datasets[("A11", country, area)] = []

    result = await client.collect()

    assert result["flows"][key]["export"] is None
    assert result["flows"][key]["import"] is None
    assert result["flow_moments"][key] is None
    assert result["national_flows"] == {}


async def test_zero_is_valid_measurement(environment):
    api, client, datasets, calls = environment

    area, country = api.BORDERS[0]
    key = f"{area}_{country}"

    datasets[("A11", country, area)] = [
        reading(LATEST, 0.0),
        reading(PREVIOUS, 0.0),
    ]

    result = await client.collect()

    assert result["national_flow_moment"] == LATEST
    assert result["national_flows"][key]["import"] == 0.0
    assert result["flows"][key]["import"] == 0.0


async def test_duplicate_reading_is_ambiguous(environment):
    api, client, datasets, calls = environment

    area, country = api.BORDERS[0]

    datasets[("A11", area, country)].append(
        reading(LATEST, 999.0)
    )

    result = await client.collect()

    assert result["national_flow_moment"] == PREVIOUS


async def test_national_cache_during_api_failure(environment):
    api, client, datasets, calls = environment

    initial = await client.collect()

    area, country = api.BORDERS[0]

    datasets[("A11", area, country)] = api.EntsoeAPIError(
        "Simulated connection failure",
        retryable=True,
    )

    FrozenDateTime.current = NOW + STEP

    result = await client.collect()

    assert result["national_flows"] == initial["national_flows"]
    assert result["national_flow_moment"] == LATEST
    assert result["national_flow_using_cached_data"] is True
    assert result["national_flow_cache_age_minutes"] == 15.0
    assert result["national_flow_data_age_minutes"] == 60.0
    assert (
        result["national_flow_last_successful_update_utc"]
        == NOW.isoformat()
    )


async def test_national_cache_expires(environment):
    api, client, datasets, calls = environment

    await client.collect()

    area, country = api.BORDERS[0]

    datasets[("A11", area, country)] = []

    FrozenDateTime.current = NOW + timedelta(minutes=60)

    result = await client.collect()

    assert result["national_flow_moment"] is None
    assert result["national_flows"] == {}
    assert "national_flows_unavailable" in result["errors"]

    assert result["load"]["SE"] == 6000.0
    assert result["production"]


async def test_repeated_snapshot_renews_verification(environment):
    api, client, datasets, calls = environment

    await client.collect()

    FrozenDateTime.current = NOW + STEP

    result = await client.collect()

    assert result["national_flow_moment"] == LATEST
    assert result["national_flow_using_cached_data"] is False
    assert result["national_flow_cache_age_minutes"] == 0.0
    assert result["national_flow_data_age_minutes"] == 60.0
    assert (
        result["national_flow_last_successful_update_utc"]
        == FrozenDateTime.current.isoformat()
    )


async def test_recovery_after_api_failure(environment):
    api, client, datasets, calls = environment

    await client.collect()

    area, country = api.BORDERS[0]
    request_key = ("A11", area, country)

    original = datasets[request_key]

    datasets[request_key] = []

    FrozenDateTime.current = NOW + STEP

    cached = await client.collect()

    assert cached["national_flow_using_cached_data"] is True

    datasets[request_key] = original

    new_moment = LATEST + STEP

    for area, country in api.BORDERS:
        datasets[("A11", area, country)].append(
            reading(new_moment, 120.0)
        )

        datasets[("A11", country, area)].append(
            reading(new_moment, 30.0)
        )

    FrozenDateTime.current = NOW + 2 * STEP

    result = await client.collect()

    assert result["national_flow_moment"] == new_moment
    assert result["national_flow_using_cached_data"] is False
    assert result["national_flow_cache_age_minutes"] == 0.0

    for pair in result["national_flows"].values():
        assert pair["export"] == 120.0
        assert pair["import"] == 30.0


async def test_production_and_load_remain_independent(environment):
    api, client, datasets, calls = environment

    datasets[("A65", "SE")] = [
        reading(PREVIOUS, 6000.0)
    ]

    result = await client.collect()

    assert result["production_moment"] == LATEST
    assert result["load_moment"] == PREVIOUS
    assert result["national_flow_moment"] == LATEST


async def test_flow_only_data_remains_available(environment):
    api, client, datasets, calls = environment

    for key in list(datasets):
        if key[0] in ("A75", "A65"):
            datasets[key] = []

    result = await client.collect()

    assert result["production"] == {}
    assert result["load"] == {}
    assert result["national_flow_moment"] == LATEST
    assert result["moment"] == LATEST
    assert len(result["national_flows"]) == len(api.BORDERS)


async def test_total_failure_without_cache(environment):
    api, client, datasets, calls = environment

    datasets.clear()

    with pytest.raises(
        api.EntsoeAPIError,
        match="No verified production",
    ):
        await client.collect()


async def test_total_failure_after_cache_expiration(environment):
    api, client, datasets, calls = environment

    await client.collect()

    datasets.clear()

    FrozenDateTime.current = NOW + timedelta(minutes=60)

    with pytest.raises(
        api.EntsoeAPIError,
        match="No verified production",
    ):
        await client.collect()


async def test_absolute_measurement_age_limit(environment):
    api, client, datasets, calls = environment

    await client.collect()

    FrozenDateTime.current = NOW + timedelta(
        hours=5,
        minutes=16,
    )

    with pytest.raises(
        api.EntsoeAPIError,
        match="No verified production",
    ):
        await client.collect()


async def test_transient_request_is_retried(
    environment,
    monkeypatch,
):
    api, client, datasets, calls = environment

    original_request = client._request
    attempts = 0

    async def flaky_request(**kwargs):
        nonlocal attempts

        if (
            kwargs["document"] == "A65"
            and kwargs.get("area") == "SE"
        ):
            attempts += 1

            if attempts == 1:
                raise api.EntsoeAPIError(
                    "Simulated HTTP 503",
                    retryable=True,
                )

        return await original_request(**kwargs)

    monkeypatch.setattr(client, "_request", flaky_request)

    result = await client.collect()

    assert attempts == 2
    assert result["load"]["SE"] == 6000.0
    assert result["load_using_cached_data"] is False
    assert result["errors"] == []


async def test_permanent_request_error_is_not_retried(environment):
    api, client, datasets, calls = environment

    key = ("A65", "SE")

    datasets[key] = api.EntsoeAPIError(
        "Simulated HTTP 401",
        retryable=False,
    )

    result = await client.collect()

    assert calls.count(key) == 1
    assert result["load_moment"] is None
    assert result["production_moment"] == LATEST
    assert result["national_flow_moment"] == LATEST
