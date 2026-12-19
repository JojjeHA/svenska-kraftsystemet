"""Cross-source behaviour for the six existing nuclear devices."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.svenska_kraftsystemet import nuclear as n, sensor
from custom_components.svenska_kraftsystemet import nuclear_availability as na
from custom_components.svenska_kraftsystemet.nordpool import NordPoolFeed

NOW = datetime(2026, 12, 14, 11, tzinfo=timezone.utc)
KEY = "ringhals_4"


def report(mw=None, generator=False, errors=None):
    records = []
    for kind, value in (("A77", mw), ("A80", 0 if generator else None)):
        if value is not None:
            gen = kind == "A80"
            records.append(na.Notice(
                kind, kind + "-id", 1, NOW, KEY, "G41" if gen else None,
                "G41" if gen else None, "A54", "Steam leakage",
                565 if gen else 1134, value, NOW, NOW + timedelta(hours=1),
            ))
    rows = {key: na.evaluate((), NOW) for key in n.REACTORS}
    rows[KEY] = na.evaluate(tuple(records), NOW)
    return na.Snapshot(NOW, rows, errors or {}, None)


def merged(data, pool=None, truncated=False):
    row = dict(available_mw=pool, unavailable_mw=None, installed_mw=1134,
               status="Oplanerat avbrott" if pool is not None else "Okänd")
    snapshot = {"feed_truncated": truncated, "reactors": {KEY: row}}
    n.merge_availability(snapshot, data)
    return row


def test_clear_is_not_full_capacity():
    row = merged(report())
    assert row["status"] == "Ingen rapporterad driftbegränsning"
    assert row["available_mw"] is None
    assert row["unavailable_mw"] is None


@pytest.mark.parametrize("cut, errors", [(True, {}), (None, {}), (False, {"A77": "503"}),
                                          (False, {"A80": "599"})])
def test_no_false_clear(cut, errors):
    assert merged(report(errors=errors), truncated=cut)["status"] == "Ofullständigt underlag"


def test_reactor_outage_includes_generator_detail():
    row = merged(report(0, True))
    assert row["available_mw"] == 0
    assert row["unavailable_mw"] == 1134
    assert row["generator_reports"][0]["nominal_mw"] == 565
    assert row["status"] == "Rapporterat driftstopp"


def test_generator_only():
    row = merged(report(generator=True))
    assert row["status"] == "G41 otillgänglig"
    assert row["available_mw"] is row["unavailable_mw"] is None


def test_conflicting_reactor_reports():
    row = merged(report(500), pool=700)
    assert row["status"] == "Motstridiga kapacitetsuppgifter"
    assert row["available_mw"] is None


def test_pool_survives_entsoe_failure():
    row = merged(report(errors={"A77": "503", "A80": "503"}), pool=500)
    assert row["available_mw"] == 500
    assert row["availability_source"] == "Nord Pool UMM"
    assert row["partial"]


async def test_entsoe_survives_pool_failure(hass):
    entry = SimpleNamespace(entry_id="test")
    pool = AsyncMock()
    pool.fetch_messages.side_effect = n.NordPoolRSSException("offline")
    client = AsyncMock()
    client.async_fetch.return_value = report(567)
    coordinator = n.NuclearCoordinator(hass, entry, pool, client)
    await coordinator.async_refresh()
    entity = sensor.NuclearReactorSensor(coordinator, entry, KEY, "Tillgänglighet", "availability_pct")
    assert entity.unique_id == "test_nordpool_ringhals_4_availability_pct"
    assert entity.native_value == 50
    assert entity.extra_state_attributes["source"] == "ENTSO-E A77"
    assert entity.extra_state_attributes["partial_data"]
    pool.fetch_messages.side_effect = None
    pool.fetch_messages.return_value = NordPoolFeed((), False)
    client.async_fetch.return_value = report()
    await coordinator.async_refresh()
    assert entity.native_value is None
    assert not entity.extra_state_attributes["partial_data"]
