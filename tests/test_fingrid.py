
"""Tests for Fingrid frequency parsing and API error handling."""

import asyncio
from datetime import datetime, timezone

import pytest
from aiohttp import ClientConnectionError


@pytest.fixture
def fingrid(load_module):
    return load_module("fingrid")


@pytest.fixture
def payload():
    """Return a valid simulated Fingrid response."""
    return {
        "datasetId": 177,
        "value": 49.987,
        "startTime": "2026-12-07T11:59:00Z",
        "endTime": "2026-12-07T12:00:00Z",
        "modifiedAtUTC": "2026-12-07T12:00:05Z",
    }


class FakeResponse:
    """Simulate an aiohttp response."""

    def __init__(self, status=200, payload=None, error=None):
        self.status = status
        self.payload = payload
        self.error = error

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def json(self, **kwargs):
        if self.error is not None:
            raise self.error

        return self.payload


class FakeSession:
    """Simulate an aiohttp session without network access."""

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))

        if self.error is not None:
            raise self.error

        return self.response


def test_valid_frequency_response(fingrid, payload):
    reading = fingrid.parse_frequency_response(payload)

    assert reading.value == 49.987

    assert reading.period_start_utc == datetime(
        2026, 12, 7, 11, 59, tzinfo=timezone.utc
    )

    assert reading.period_end_utc == datetime(
        2026, 12, 7, 12, 0, tzinfo=timezone.utc
    )

    assert reading.published_at_utc == datetime(
        2026, 12, 7, 12, 0, 5, tzinfo=timezone.utc
    )


def test_optional_publication_timestamp(fingrid, payload):
    payload.pop("modifiedAtUTC")

    reading = fingrid.parse_frequency_response(payload)

    assert reading.published_at_utc is None


def test_timestamp_normalized_to_utc(fingrid, payload):
    payload["startTime"] = "2026-12-07T13:59:00+02:00"
    payload["endTime"] = "2026-12-07T14:00:00+02:00"

    reading = fingrid.parse_frequency_response(payload)

    assert reading.period_end_utc == datetime(
        2026, 12, 7, 12, 0, tzinfo=timezone.utc
    )


@pytest.mark.parametrize("dataset_id", [None, 178, "177"])
def test_unexpected_dataset(fingrid, payload, dataset_id):
    payload["datasetId"] = dataset_id

    with pytest.raises(fingrid.FingridAPIError) as error:
        fingrid.parse_frequency_response(payload)

    assert error.value.retryable is False


@pytest.mark.parametrize("invalid_payload", [None, [], "invalid"])
def test_invalid_response_type(fingrid, invalid_payload):
    with pytest.raises(fingrid.FingridAPIError) as error:
        fingrid.parse_frequency_response(invalid_payload)

    assert error.value.retryable is False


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
        44.999,
        55.001,
    ],
)
def test_invalid_frequency_value(fingrid, payload, value):
    payload["value"] = value

    with pytest.raises(fingrid.FingridAPIError) as error:
        fingrid.parse_frequency_response(payload)

    assert error.value.retryable is False


@pytest.mark.parametrize("value", [45.0, 50.0, 55.0])
def test_frequency_validation_boundaries(
    fingrid, payload, value
):
    payload["value"] = value

    reading = fingrid.parse_frequency_response(payload)

    assert reading.value == value


@pytest.mark.parametrize(
    "field",
    ["startTime", "endTime", "modifiedAtUTC"],
)
def test_invalid_timestamp(fingrid, payload, field):
    payload[field] = "invalid-timestamp"

    with pytest.raises(fingrid.FingridAPIError) as error:
        fingrid.parse_frequency_response(payload)

    assert error.value.retryable is False


def test_timestamp_without_timezone(fingrid, payload):
    payload["endTime"] = "2026-12-07T12:00:00"

    with pytest.raises(
        fingrid.FingridAPIError,
        match="no timezone",
    ):
        fingrid.parse_frequency_response(payload)


@pytest.mark.parametrize(
    "end_time",
    [
        "2026-12-07T11:59:00Z",
        "2026-12-07T11:58:00Z",
    ],
)
def test_invalid_measurement_period(
    fingrid, payload, end_time
):
    payload["endTime"] = end_time

    with pytest.raises(
        fingrid.FingridAPIError,
        match="invalid measurement period",
    ):
        fingrid.parse_frequency_response(payload)


@pytest.mark.parametrize("key", ["", "   "])
def test_empty_api_key(fingrid, key):
    with pytest.raises(ValueError):
        fingrid.FingridClient(FakeSession(), key)


async def test_successful_api_request(fingrid, payload):
    session = FakeSession(
        response=FakeResponse(payload=payload)
    )

    client = fingrid.FingridClient(
        session, "test-key"
    )

    reading = await client.fetch_latest_frequency()

    assert reading.value == 49.987
    assert len(session.calls) == 1

    url, kwargs = session.calls[0]

    assert url == fingrid.FINGRID_FREQUENCY_URL
    assert "test-key" not in url
    assert kwargs["headers"]["x-api-key"] == "test-key"
    assert kwargs["headers"]["Accept"] == "application/json"
    assert kwargs["timeout"].total == 15


@pytest.mark.parametrize(
    "status",
    [408, 425, 429, 500, 502, 503, 504, 599],
)
async def test_transient_http_error(fingrid, status):
    session = FakeSession(
        response=FakeResponse(status=status)
    )

    client = fingrid.FingridClient(
        session, "test-key"
    )

    with pytest.raises(fingrid.FingridAPIError) as error:
        await client.fetch_latest_frequency()

    assert error.value.retryable is True
    assert str(status) in str(error.value)
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    "status",
    [400, 401, 403, 404, 422],
)
async def test_permanent_http_error(fingrid, status):
    session = FakeSession(
        response=FakeResponse(status=status)
    )

    client = fingrid.FingridClient(
        session, "test-key"
    )

    with pytest.raises(fingrid.FingridAPIError) as error:
        await client.fetch_latest_frequency()

    assert error.value.retryable is False
    assert str(status) in str(error.value)
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    "exception",
    [
        ClientConnectionError("Sensitive test-key"),
        asyncio.TimeoutError("Sensitive test-key"),
    ],
)
async def test_connection_failure(fingrid, exception):
    session = FakeSession(error=exception)

    client = fingrid.FingridClient(
        session, "test-key"
    )

    with pytest.raises(fingrid.FingridAPIError) as error:
        await client.fetch_latest_frequency()

    assert error.value.retryable is True
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    "exception",
    [
        ValueError("Invalid JSON"),
        TypeError("Invalid JSON"),
    ],
)
async def test_invalid_json(fingrid, exception):
    session = FakeSession(
        response=FakeResponse(error=exception)
    )

    client = fingrid.FingridClient(
        session, "test-key"
    )

    with pytest.raises(fingrid.FingridAPIError) as error:
        await client.fetch_latest_frequency()

    assert error.value.retryable is False
    assert "invalid JSON" in str(error.value)


async def test_invalid_payload_is_not_retryable(fingrid):
    session = FakeSession(
        response=FakeResponse(payload={})
    )

    client = fingrid.FingridClient(
        session, "test-key"
    )

    with pytest.raises(fingrid.FingridAPIError) as error:
        await client.fetch_latest_frequency()

    assert error.value.retryable is False
