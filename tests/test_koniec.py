"""Co się dzieje, gdy ostrzeżenie zniknie z listy trwających. Bez instalowania HA."""

import asyncio
from datetime import datetime, timedelta, timezone
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
if "aiohttp" not in sys.modules:
    sys.modules["aiohttp"] = types.ModuleType("aiohttp")
    vars(sys.modules["aiohttp"]).update(
        ClientError=OSError, ClientSession=object, ClientTimeout=object
    )
if "alarm_gov_pl" not in sys.modules:
    sys.modules["alarm_gov_pl"] = types.ModuleType("alarm_gov_pl")
    sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
api = importlib.import_module("alarm_gov_pl.api")
koniec = importlib.import_module("alarm_gov_pl.koniec")
logic = importlib.import_module("alarm_gov_pl.logic")

START = datetime(2026, 12, 26, 18, 24, tzinfo=timezone.utc)


def alert(name, minute=0, kind="Alert", refs=None, state="Published", hours=6, **more):
    sent = START + timedelta(minutes=minute)
    return {
        "identifier": name,
        "msgType": kind,
        "state": state,
        "capStatus": "Actual",
        "priority": "P4" if kind == "Cancel" else "P1",
        "headline": f"Ostrzeżenie {name}",
        "areaDesc": "woj. lubelskie",
        "sentAt": sent.isoformat(),
        "expiresAt": (START + timedelta(hours=hours)).isoformat(),
        **({"references": f"x,{refs},y"} if refs else {}),
        **more,
    }


class Server:
    def __init__(self):
        self.all, self.down = {}, False

    def put(self, *alerts):
        self.all |= {a["identifier"]: a for a in alerts}

    async def status(self, name):
        if self.down:
            raise api.AlarmGovPlError("brak odpowiedzi")
        if name not in self.all:
            raise api.AlarmGovPlNotFound(name)
        return self.all[name]

    details = status

    async def recent(self):
        if self.down:
            raise api.AlarmGovPlError("brak odpowiedzi")
        return [
            {k: v for k, v in a.items() if k != "references"} for a in self.all.values()
        ]


class EndingTest(unittest.TestCase):
    def setUp(self):
        self.server = Server()
        self.ends = koniec.Endings(self.server)
        self.seen = {}

    def poll(self, minute, *listed):
        """Jeden odczyt. Zwraca zdarzenia i to, co widać na ekranie."""
        now = START + timedelta(minutes=minute)
        listed = list(listed)
        self.server.put(*listed)
        events, self.seen = logic.find_events(listed, self.seen, now, False, "P4")
        ended, kept = asyncio.run(
            self.ends.check(self.seen, listed, now, lambda *_: None)
        )
        shown = logic.active_alerts(listed + kept, now, False, "P4")
        self.events = events + ended
        return (
            [(e.type, e.original_id) for e in self.events],
            [a["identifier"] for a in shown],
        )

    def test_real_run(self):
        a = alert("a")
        self.assertEqual(self.poll(1, a), ([("new", None)], ["a"]))
        self.server.put({**a, "state": "Updated"})
        b = alert("b", 7, "Update", "a")
        self.assertEqual(self.poll(8, b), ([("updated", "a")], ["b"]))
        self.server.put({**b, "state": "Cancelled"}, alert("c", 36, "Cancel", "b"))
        self.assertEqual(self.poll(37), ([("cancelled", "b")], []))
        self.assertEqual(self.events[0].priority, "P1")
        self.assertEqual(self.events[0].alert["headline"], "Ostrzeżenie c")
        self.assertEqual(self.events[0].original_headline, "Ostrzeżenie b")
        self.assertEqual(self.poll(38), ([], []))

    def test_cancelled_while_off(self):
        a = alert("a")
        self.poll(1, a)
        self.ends = koniec.Endings(self.server)  # restart
        self.server.put({**a, "state": "Cancelled"}, alert("c", 5, "Cancel", "a"))
        self.assertEqual(self.poll(60), ([("cancelled", "a")], []))

    def test_changed_and_cancelled_between_polls(self):
        a = alert("a")
        self.poll(1, a)
        self.server.put(
            {**a, "state": "Updated"},
            alert("b", 2, "Update", "a", "Cancelled"),
            alert("c", 3, "Cancel", "b"),
        )
        self.assertEqual(self.poll(4), ([("cancelled", "a")], []))

    def test_text_comes_later(self):
        a = alert("a")
        self.poll(1, a)
        self.server.put({**a, "state": "Cancelled"})
        self.assertEqual(self.poll(2), ([], ["a"]))
        self.server.put(alert("c", 2, "Cancel", "a"))
        self.assertEqual(self.poll(3), ([("cancelled", "a")], []))

    def test_text_never_comes(self):
        a = alert("a")
        self.poll(1, a)
        self.server.put({**a, "state": "Cancelled"})
        self.poll(2)
        self.assertEqual(self.poll(4), ([("cancelled", "a")], []))
        self.assertIn("odwołane", self.events[0].alert["instruction"])
        self.assertFalse(logic.is_exercise(self.events[0].alert))

    def test_quiet_end(self):
        self.poll(1, alert("a", hours=1))
        self.assertEqual(self.poll(61), ([], []))
        self.assertTrue(self.seen["a"]["closed"])

    def test_cancelled_just_before_end(self):
        a = alert("a", hours=1)
        self.poll(1, a)
        self.server.put({**a, "state": "Cancelled"}, alert("c", 59, "Cancel", "a"))
        self.assertEqual(self.poll(61), ([("cancelled", "a")], []))

    def test_extended_under_the_same_number(self):
        a = alert("a", hours=1)
        self.poll(1, a)
        self.server.put(alert("a", hours=3))
        self.assertEqual(self.poll(61), ([], ["a"]))

    def test_still_valid_but_not_listed(self):
        a = alert("a")
        self.poll(1, a)
        for minute in range(2, 40):
            self.assertEqual(self.poll(minute), ([], ["a"]))
        self.assertEqual(self.poll(40, a), ([], ["a"]))

    def test_unknown_to_server(self):
        self.poll(1, alert("a"))
        self.server.all.clear()
        for minute in range(2, 12):
            self.assertEqual(self.poll(minute), ([], ["a"]))
        self.assertEqual(self.poll(12), ([("cancelled", "a")], []))
        self.assertIn("zniknęło", self.events[0].alert["instruction"])
        self.assertEqual(self.poll(13), ([], []))

    def test_unknown_comes_back(self):
        a = alert("a")
        self.poll(1, a)
        self.server.all.clear()
        self.poll(2)
        self.poll(9)
        self.assertEqual(self.poll(10, a), ([], ["a"]))
        self.server.all.clear()
        self.assertEqual(self.poll(13), ([], ["a"]))  # liczy od nowa

    def test_no_answer_is_not_an_end(self):
        a = alert("a", hours=1)
        self.poll(1, a)
        self.server.down = True
        for minute in range(2, 60):
            self.assertEqual(self.poll(minute), ([], ["a"]))
        self.assertEqual(self.poll(61), ([], []))
        self.server.down = False
        self.server.put({**a, "state": "Cancelled"}, alert("c", 50, "Cancel", "a"))
        self.assertEqual(self.poll(70), ([("cancelled", "a")], []))

    def test_changed_to_another_area(self):
        a = alert("a")
        self.poll(1, a)
        self.server.put({**a, "state": "Updated"}, alert("b", 2, "Update", "a"))
        self.assertEqual(self.poll(3), ([("updated", "a")], []))
        self.assertEqual(self.poll(4), ([], []))

    def test_long_ago(self):
        a = alert("a", hours=1)
        self.poll(1, a)
        self.server.put({**a, "state": "Cancelled"}, alert("c", 50, "Cancel", "a"))
        self.assertEqual(self.poll(60 * 24), ([], []))

    def test_entries_from_older_version(self):
        self.seen = {
            "a": {
                "at": START.isoformat(),
                "notified": True,
                "priority": "P1",
                "headline": "a",
            }
        }
        self.assertEqual(self.poll(1), ([], []))

    def test_cancel_and_all_clear_are_not_watched(self):
        self.poll(1, alert("n", spo13Closure="notice"), alert("c", 0, "Cancel", "z"))
        self.assertEqual(koniec.missing(self.seen, []), [])


if __name__ == "__main__":
    unittest.main()
