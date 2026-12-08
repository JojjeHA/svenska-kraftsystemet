"""Tests for the Statnett frequency API client."""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest


@pytest.fixture
def statnett(load_module):
    return load_module("statnett")


@pytest.fixture
def payload():
    return {
        "StartPointUTC": 1796753700000.0,
        "EndPointUTC": 1796753702000.0,
        "PeriodTickMs": 1000,
        "Measurements": [
            49.9909,
            49.9906,
            49.9998,
        ],
    }


def test_valid_response(statnett, payload):
    reading = statnett.parse_frequency_response(payload)

    assert reading.value == 49.9998
    assert reading.period_end_utc == datetime.fromtimestamp(
        payload["EndPointUTC"] / 1000,
        tz=timezone.utc,
    )
    assert reading.period_start_utc == reading.period_end_utc
    assert reading.published_at_utc is None


@pytest.mark.parametrize(
    "timestamp_type",
    [int, float],
)
def test_valid_timestamp_formats(
    statnett, payload, timestamp_type
):
    payload["StartPointUTC"] = timestamp_type(
        payload["StartPointUTC"]
    )
    payload["EndPointUTC"] = timestamp_type(
        payload["EndPointUTC"]
    )

    reading = statnett.parse_frequency_response(payload)

    assert reading.value == 49.9998
    assert reading.period_end_utc == datetime.fromtimestamp(
        1796753702000 / 1000,
        tz=timezone.utc,
    )
    assert reading.period_start_utc == reading.period_end_utc


def test_single_measurement(statnett, payload):
    payload["StartPointUTC"] = payload["EndPointUTC"]
    payload["Measurements"] = [50.0012]

    reading = statnett.parse_frequency_response(payload)

    assert reading.value == 50.0012


@pytest.mark.parametrize(
    "value",
    [45, 50, 55, 49.9999, 50.0001],
)
def test_valid_frequency(statnett, payload, value):
    payload["Measurements"][-1] = value

    reading = statnett.parse_frequency_response(payload)

    assert reading.value == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        "50.0",
        float("nan"),
        float("inf"),
        float("-inf"),
        44.9999,
        55.0001,
        0,
    ],
)
def test_invalid_frequency(statnett, payload, value):
    payload["Measurements"][-1] = value

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


@pytest.mark.parametrize(
    "value",
    [None, [], "invalid", 50],
)
def test_invalid_response(statnett, value):
    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(value)


@pytest.mark.parametrize(
    "field",
    ["StartPointUTC", "EndPointUTC"],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        0,
        -1,
        "1796753700000",
        1.5,
        1796753700000.5,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_timestamp(
    statnett, payload, field, value
):
    payload[field] = value

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


def test_reversed_timestamps(statnett, payload):
    payload["StartPointUTC"] = (
        payload["EndPointUTC"] + 1000
    )

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


@pytest.mark.parametrize(
    "tick",
    [None, True, 0, 500, 10000, 60000, "1000"],
)
def test_invalid_tick(statnett, payload, tick):
    payload["PeriodTickMs"] = tick

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


def test_unaligned_timestamps(statnett, payload):
    payload["EndPointUTC"] += 500

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


@pytest.mark.parametrize(
    "measurements",
    [[50.0], [50.0] * 4],
)
def test_incorrect_measurement_count(
    statnett, payload, measurements
):
    payload["Measurements"] = measurements

    with pytest.raises(statnett.StatnettAPIError):
        statnett.parse_frequency_response(payload)


def test_empty_measurements(statnett, payload):
    payload["Measurements"] = []

    with pytest.raises(
        statnett.StatnettAPIError
    ) as exc:
        statnett.parse_frequency_response(payload)

    assert exc.value.retryable is True


def make_session(payload=None, status=200):
    response = MagicMock()
    response.status = status
    response.json = AsyncMock(return_value=payload)

    context = MagicMock()
    context.__aenter__ = AsyncMock(
        return_value=response
    )
    context.__aexit__ = AsyncMock(
        return_value=False
    )

    session = MagicMock()
    session.get.return_value = context

    return session, response


async def test_successful_request(statnett, payload):
    session, _ = make_session(payload)
    client = statnett.StatnettClient(session)

    reading = await client.fetch_latest_frequency()

    assert reading.value == 49.9998
    session.get.assert_called_once()

    args, kwargs = session.get.call_args

    assert args[0] == statnett.STATNETT_FREQUENCY_URL
    assert kwargs["timeout"].total == 15
    assert kwargs["headers"] == {
        "Accept": "application/json"
    }

    from_time = datetime.fromisoformat(
        kwargs["params"]["From"].replace(
            "Z", "+00:00"
        )
    )

    age = (
        datetime.now(timezone.utc) - from_time
    ).total_seconds()

    assert 180 <= age < 185


@pytest.mark.parametrize(
    "status",
    [408, 425, 429, 500, 502, 503, 504, 599],
)
async def test_transient_http_error(statnett, status):
    session, _ = make_session(status=status)
    client = statnett.StatnettClient(session)

    with pytest.raises(
        statnett.StatnettAPIError
    ) as exc:
        await client.fetch_latest_frequency()

    assert exc.value.retryable is True


@pytest.mark.parametrize(
    "status",
    [400, 401, 403, 404, 422],
)
async def test_permanent_http_error(statnett, status):
    session, _ = make_session(status=status)
    client = statnett.StatnettClient(session)

    with pytest.raises(
        statnett.StatnettAPIError
    ) as exc:
        await client.fetch_latest_frequency()

    assert exc.value.retryable is False


@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ClientConnectionError("Connection failed"),
        TimeoutError("Request timed out"),
    ],
)
async def test_connection_error(statnett, error):
    session = MagicMock()
    session.get.side_effect = error

    client = statnett.StatnettClient(session)

    with pytest.raises(
        statnett.StatnettAPIError
    ) as exc:
        await client.fetch_latest_frequency()

    assert exc.value.retryable is True


async def test_invalid_json(statnett):
    session, response = make_session()
    response.json.side_effect = ValueError(
        "Invalid JSON"
    )

    client = statnett.StatnettClient(session)

    with pytest.raises(
        statnett.StatnettAPIError
    ) as exc:
        await client.fetch_latest_frequency()

    assert exc.value.retryable is False
