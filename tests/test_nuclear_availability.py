"""Offline regression tests. Run with pytest or unittest discovery."""

import asyncio
import importlib.util
import sys
import unittest
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock, patch
from zipfile import ZIP_DEFLATED, ZipFile

# Import only the standalone client, without starting Home Assistant.
PATH = (Path(__file__).resolve().parents[1] / "custom_components"
        / "svenska_kraftsystemet" / "nuclear_availability.py")
spec = importlib.util.spec_from_file_location("_test_nuclear_availability_client", PATH)
na = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = na
spec.loader.exec_module(na)

NOW = datetime(2026, 12, 14, 11, tzinfo=timezone.utc)
EMPTY = b"""<Acknowledgement_MarketDocument><Reason><code>999</code>
<text>No matching data found for query</text></Reason></Acknowledgement_MarketDocument>"""
R4 = "46WPU0000000014Y"


def archive(*documents):
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as zipped:
        for i, data in enumerate(documents):
            zipped.writestr(f"{i}.xml", data)
    return stream.getvalue()


def document(kind="A77", doc="one", rev=1, status="", eic=R4, points=((1, 0),),
             start=None, end=None, nominal=None, curve="A03", psr="B14"):
    """Reduced examples based on SE3 XML, including dotted IEC element names."""
    gen = kind == "A80"
    start = start or ("2026-12-14T10:15Z" if gen else "2026-12-01T05:00Z")
    end = end or ("2026-12-16T12:00Z" if gen else "2026-12-14T12:00Z")
    if nominal is None:
        nominal = 565 if gen else 1134
    prefix = "production_RegisteredResource.pSRType.powerSystemResources."
    generator = (f"<{prefix}mRID>46WGU0000000148J</{prefix}mRID>"
                 f"<{prefix}name>Ringhals block 4 G41</{prefix}name>" if gen else "")
    state = f"<docStatus><value>{status}</value></docStatus>" if status else ""
    rows = "".join(f"<Point><position>{i}</position><quantity>{q}</quantity></Point>"
                   for i, q in points)
    return f"""<Unavailability_MarketDocument
    xmlns="urn:iec62325.351:tc57wg16:451-6:outagedocument:3:0">
    <mRID>{doc}</mRID><revisionNumber>{rev}</revisionNumber><type>{kind}</type>
    <createdDateTime>2026-12-01T04:30:00Z</createdDateTime>{state}
    <TimeSeries><businessType>A54</businessType>
    <biddingZone_Domain.mRID>10Y1001A1001A46L</biddingZone_Domain.mRID>
    <quantity_Measure_Unit.name>MAW</quantity_Measure_Unit.name>
    <curveType>{curve}</curveType>
    <production_RegisteredResource.mRID>{eic}</production_RegisteredResource.mRID>
    <production_RegisteredResource.pSRType.psrType>{psr}</production_RegisteredResource.pSRType.psrType>
    {generator}<{prefix}nominalP unit="MAW">{nominal}</{prefix}nominalP>
    <Available_Period><timeInterval><start>{start}</start><end>{end}</end></timeInterval>
    <resolution>PT1M</resolution>{rows}</Available_Period>
    <Reason><text>Ångläckage</text></Reason></TimeSeries>
    </Unavailability_MarketDocument>""".encode()


class ParsingTests(unittest.TestCase):
    def test_ringhals_overlap(self):
        both = (na.parse_response(document(rev=5), "A77")
                + na.parse_response(document("A80", rev=3), "A80"))
        result = na.evaluate(both, NOW)
        self.assertEqual((result.status, result.available_mw), ("outage", 0))
        self.assertEqual(len(result.notices), 2)
        gen = result.notices[1]
        self.assertEqual(gen.generator_id, "46WGU0000000148J")
        self.assertEqual(gen.generator_name, "Ringhals block 4 G41")
        self.assertEqual(gen.nominal_mw, 565)
        self.assertEqual(gen.reason, "Ångläckage")
        self.assertEqual(both[0].end_utc - gen.start_utc, timedelta(minutes=105))
        after = na.evaluate(both, both[0].end_utc)
        self.assertEqual(after.status, "generator_report")
        self.assertIsNone(after.available_mw)
        self.assertEqual(na.evaluate(both, gen.end_utc).status, "clear")

    def test_forsmark_2_block_curve(self):
        data = document(eic="46WPU0000000016U", start="2026-12-05T19:35Z",
                        end="2026-12-08T22:55Z", points=((1, 750), (3326, 500), (4076, 430)))
        notices = na.parse_response(data, "A77")
        self.assertEqual(notices[0].reactor, "forsmark_2")
        for clock, expected in [("02:59", 750), ("03:00", 500), ("15:29", 500),
                                ("15:30", 430), ("22:55", None)]:
            now = datetime.fromisoformat(f"2026-12-08T{clock}+00:00")
            self.assertEqual(na.evaluate(notices, now).available_mw, expected)

    def test_all_reactors(self):
        for suffix, key in [("15W", "forsmark_1"), ("16U", "forsmark_2"),
                            ("17S", "forsmark_3"), ("121", "ringhals_3"),
                            ("14Y", "ringhals_4"), ("61P", "oskarshamn_3")]:
            notice, = na.parse_response(document(eic="46WPU00000000" + suffix), "A77")
            self.assertEqual(notice.reactor, key)

    def test_other_fuel(self):
        self.assertEqual(na.parse_response(document(psr="B01", eic="other"), "A77"), ())

    def test_cancelled_and_withdrawn(self):
        for status in ("A09", "A13"):
            data = archive(document(rev=2, status=status), document())
            self.assertEqual(na.parse_response(data, "A77"), ())

    def test_latest_revision_moved_out_of_window(self):
        data = archive(document(), document(rev=2, end="2026-12-10T00:00Z"))
        self.assertEqual(na.evaluate(na.parse_response(data, "A77"), NOW).status, "clear")

    def test_duplicate(self):
        self.assertEqual(len(na.parse_response(archive(document(), document()), "A77")), 1)

    def test_conflicting_documents(self):
        data = archive(document(), document(doc="other", points=((1, 800),)))
        result = na.evaluate(na.parse_response(data, "A77"), NOW)
        self.assertEqual(result.status, "conflict")
        self.assertIsNone(result.available_mw)

    def test_partial_and_timezones(self):
        notices = na.parse_response(document(points=((1, 800),), status="A05"), "A77")
        now = NOW.astimezone(timezone(timedelta(hours=1)))
        self.assertEqual(na.evaluate(notices, now).available_mw, 800)
        self.assertEqual(na.evaluate(notices, notices[0].start_utc).status, "reported")
        with self.assertRaises(na.AvailabilityError):
            na.evaluate(notices, NOW.replace(tzinfo=None))

    def test_fixed_curve(self):
        data = document(curve="A01", start="2026-12-14T11:58Z", points=((1, 0), (2, 400)))
        self.assertEqual(len(na.parse_response(data, "A77")), 2)

    def test_invalid_inputs(self):
        for data in [b"", b"PKbroken", b"<html/>", b"<!DOCTYPE x><x/>", archive(),
                     archive(document(), b"broken"), document("A80"), document(eic="unknown"),
                     document(status="A99"), document(curve="A01"), document(curve="A99"),
                     document(start="2026-12-14T13:00Z"), document(start="2026-12-14T10:00"),
                     document().replace(b"MAW", b"MWH"), document(points=()),
                     document(points=((2, 0),)), document(points=((1, 0), (1, 1))),
                     archive(document(), document(points=((1, 20),))),
                     EMPTY.replace(b"No matching data found", b"Invalid query"),
                     *(document(points=((1, q),)) for q in (-1, 1200, "NaN", "inf", "x"))]:
            with self.subTest(sample=data[:24]), self.assertRaises(na.AvailabilityError):
                na.parse_response(data, "A77")

    def test_archive_limits(self):
        data = archive(document())
        for field in ("MAX_TOTAL", "MAX_XML", "MAX_BODY", "PAGE_SIZE"):
            with patch.object(na, field, 1), self.assertRaises(na.AvailabilityError):
                na.parse_response(data, "A77")


def response(body, status=200):
    async def chunks(size):
        yield body[:10]
        yield body[10:]
    context = MagicMock()
    reply = context.__aenter__.return_value
    reply.status = status
    reply.content.iter_chunked = chunks
    return context


class ClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = MagicMock()
        self.client = na.NuclearAvailabilityClient(self.session, "dummy")

    async def test_query_and_empty_success(self):
        self.session.get.side_effect = [response(EMPTY), response(EMPTY)]
        snapshot = await self.client.async_fetch(NOW)
        self.assertFalse(snapshot.errors)
        self.assertEqual(len(snapshot.reactors), 6)
        for result in snapshot.reactors.values():
            self.assertEqual(result.status, "clear")
            self.assertIsNone(result.available_mw)
        calls = self.session.get.call_args_list
        self.assertEqual([c.kwargs["params"]["documentType"] for c in calls], ["A77", "A80"])
        for call in calls:
            params = call.kwargs["params"]
            self.assertEqual(params["securityToken"], "dummy")
            self.assertEqual(params["periodStart"], "202612071100")
            self.assertEqual(params["periodEnd"], "202612211100")
            self.assertEqual(params["biddingZone_Domain"], na.SE3)
            self.assertFalse(call.kwargs["allow_redirects"])

    async def test_partial_failure(self):
        self.session.get.side_effect = [response(archive(document())), response(b"", 599)]
        snapshot = await self.client.async_fetch(NOW)
        self.assertIn("A80", snapshot.errors)
        self.assertEqual(snapshot.reactors["ringhals_4"].available_mw, 0)
        self.assertEqual(snapshot.reactors["forsmark_1"].status, "unknown")
        self.assertEqual(snapshot.next_change_utc, NOW + timedelta(hours=1))

    async def test_no_stale_result(self):
        self.session.get.side_effect = [response(document()), response(EMPTY),
                                        TimeoutError("dummy"), response(b"bad")]
        await self.client.async_fetch(NOW)
        snapshot = await self.client.async_fetch(NOW)
        self.assertEqual(len(snapshot.errors), 2)
        self.assertNotIn("dummy", repr(snapshot))
        self.assertIsNone(snapshot.reactors["ringhals_4"].available_mw)

    async def test_cancel_propagates(self):
        self.session.get.side_effect = asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            await self.client.async_fetch(NOW)

    async def test_stream_limit(self):
        self.session.get.side_effect = [response(EMPTY), response(EMPTY)]
        with patch.object(na, "MAX_BODY", 12):
            self.assertEqual(len((await self.client.async_fetch(NOW)).errors), 2)


if __name__ == "__main__":
    unittest.main()
