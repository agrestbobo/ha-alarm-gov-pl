"""Testy reguł na sekwencji zbudowanej z prawdziwych komunikatów z 20.12.2026."""

from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import unittest

_PATH = Path(__file__).parents[1] / "custom_components/alarm_gov_pl/logic.py"
_SPEC = importlib.util.spec_from_file_location("logic", _PATH)
logic = importlib.util.module_from_spec(_SPEC)
sys.modules["logic"] = logic
_SPEC.loader.exec_module(logic)

ALARM = {
    "identifier": "PL-CAP-RCB-20261220T192450-B1894E03",
    "state": "Published",
    "capStatus": "Actual",
    "msgType": "Alert",
    "sentAt": "2026-12-20T18:24:50.659Z",
    "headline": "Zagrożenie atakiem z powietrza",
    "priority": "P1",
    "expiresAt": "2026-12-21T06:24:27.754Z",
}
CANCEL = {
    "identifier": "PL-CAP-RCB-20261220T192822-C2711D36",
    "state": "Published",
    "capStatus": "Actual",
    "msgType": "Cancel",
    "spo13Closure": "sync",
    "sentAt": "2026-12-20T18:28:22.564Z",
    "headline": "ODWOŁANIE: Zagrożenie atakiem z powietrza",
    "priority": "P4",
    "expiresAt": "2026-12-21T18:28:22.564Z",
    "references": "rcb-pl.alarm.gov.pl,PL-CAP-RCB-20261220T192450-B1894E03,2026-12-20T19:24:50+01:00",
}
NOTICE = {
    "identifier": "PL-CAP-RCB-20261220T192826-5D6289E0",
    "state": "Published",
    "capStatus": "Actual",
    "msgType": "Alert",
    "spo13Closure": "notice",
    "sentAt": "2026-12-20T18:28:26.357Z",
    "headline": "Odwołanie ostrzeżenia przed atakiem z powietrza",
    "priority": "P2",
    "expiresAt": "2026-12-20T19:27:59.921Z",
}
NOW = datetime(2026, 12, 20, 18, 29, tzinfo=timezone.utc)


def run(alerts, seen=None, now=NOW, exercises=False, level="P4"):
    events, seen = logic.find_events(alerts, seen or {}, now, exercises, level)
    return [event.type for event in events], events, seen


class LogicTest(unittest.TestCase):
    def test_full_sequence_once(self):
        types, _, seen = run([ALARM])
        self.assertEqual(types, ["new"])
        self.assertEqual(run([ALARM], seen)[0], [])
        types, events, seen = run([NOTICE, CANCEL], seen)
        self.assertEqual(types, ["cancelled", "all_clear"])
        self.assertEqual(events[0].priority, "P1")
        self.assertEqual(events[0].original_headline, ALARM["headline"])
        self.assertEqual(run([NOTICE, CANCEL], seen)[0], [])

    def test_notice_and_cancel_are_not_active(self):
        self.assertEqual(logic.active_alerts([NOTICE, CANCEL], NOW, False, "P4"), [])
        self.assertEqual(logic.active_alerts([ALARM, CANCEL], NOW, False, "P4"), [])
        self.assertEqual(logic.active_alerts([ALARM], NOW, False, "P4"), [ALARM])

    def test_exercise_and_its_cancel_are_silent(self):
        exercise = {**ALARM, "capStatus": "Exercise"}
        types, _, seen = run([exercise])
        self.assertEqual(types, [])
        self.assertEqual(run([{**CANCEL, "capStatus": "Exercise"}], seen)[0], [])
        self.assertEqual(logic.active_alerts([exercise], NOW, False, "P4"), [])
        self.assertEqual(run([exercise], exercises=True)[0], ["new"])

    def test_level_filter_keeps_cancel_of_reported(self):
        low = {**ALARM, "priority": "P3"}
        types, _, seen = run([low], level="P2")
        self.assertEqual(types, [])
        self.assertEqual(run([CANCEL], seen, level="P2")[0], [])
        _, _, seen = run([ALARM], level="P2")
        self.assertEqual(run([CANCEL], seen, level="P2")[0], ["cancelled"])

    def test_update_replaces_alert(self):
        update = {
            **ALARM,
            "identifier": "PL-CAP-RCB-20261220T192600-AAAAAAAA",
            "msgType": "Update",
            "sentAt": "2026-12-20T18:26:00Z",
            "references": CANCEL["references"],
        }
        _, _, seen = run([ALARM])
        self.assertEqual(run([ALARM, update], seen)[0], ["updated"])
        self.assertEqual(
            logic.active_alerts([ALARM, update], NOW, False, "P4"), [update]
        )

    def test_expired_is_ignored(self):
        late = NOW + timedelta(days=2)
        self.assertEqual(run([ALARM], now=late)[0], [])
        self.assertEqual(logic.active_alerts([ALARM], late, False, "P4"), [])

    def test_unknown_level_and_missing_time_are_not_lost(self):
        odd = {**ALARM, "priority": "P0", "expiresAt": None}
        self.assertEqual(run([odd], level="P1")[0], ["new"])
        self.assertEqual(logic.active_alerts([odd], NOW, False, "P1"), [odd])

    def test_order_most_urgent_first(self):
        low = {**ALARM, "identifier": "X-LOW", "priority": "P3"}
        self.assertEqual(
            [a["priority"] for a in logic.active_alerts([low, ALARM], NOW, False, "P4")],
            ["P1", "P3"],
        )

    def test_coverage(self):
        self.assertEqual(logic.coverage(["3064"])["scope"], "powiat")
        self.assertEqual(logic.coverage(["3064011"])["scope"], "powiat")
        self.assertEqual(logic.coverage(["30"])["voivodeships"], ["wielkopolskie"])
        self.assertEqual(logic.coverage(["18", "1863"])["scope"], "wojewodztwo")
        both = logic.coverage(["3064", "0805"])
        self.assertEqual(both["scope"], "wojewodztwo")
        self.assertEqual(both["voivodeship_codes"], ["08", "30"])
        self.assertEqual(logic.coverage(["PL"])["scope"], "kraj")
        self.assertEqual(logic.coverage(list(logic.VOIVODESHIPS))["scope"], "kraj")
        self.assertEqual(logic.coverage([])["scope"], "nieznany")

    def test_city_counties(self):
        self.assertEqual(len(logic.CITY_COUNTIES), 66)
        self.assertEqual(logic.CITY_COUNTIES["3064"], "Poznań")
        self.assertTrue(all(k[:2] in logic.VOIVODESHIPS for k in logic.CITY_COUNTIES))

    def test_old_entries_are_forgotten(self):
        _, _, seen = run([ALARM])
        self.assertEqual(run([], seen, now=NOW + timedelta(days=8))[2], {})


if __name__ == "__main__":
    unittest.main()
