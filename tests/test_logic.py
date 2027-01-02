"""Testy reguł na sekwencji zbudowanej z prawdziwych komunikatów z 20.12.2026."""

from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import sys
import unittest

_PATH = Path(__file__).parents[1] / "custom_components/alarm_gov_pl/logic.py"
_SPEC = importlib.util.spec_from_file_location("logic", _PATH)
logic = importlib.util.module_from_spec(_SPEC)
sys.modules["logic"] = logic
_SPEC.loader.exec_module(logic)
_PLACES = importlib.util.spec_from_file_location("miejsca", _PATH.parent / "miejsca.py")
miejsca = importlib.util.module_from_spec(_PLACES)
_PLACES.loader.exec_module(miejsca)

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
    def test_another_still_lasts(self):
        """26.12.2026: nowy P1 o 22:03, a stary odwołany o 22:05."""
        area = lambda *codes: {"geocodes": [{"value": code} for code in codes]}  # noqa: E731
        fresh = {**ALARM, "identifier": "nowe", **area("0602", "0664")}
        fire = {**ALARM, "identifier": "pozar", "priority": "P3", **area("0602")}
        cancel = {**CANCEL, **area("0602", "0603", "0604")}
        still = logic.still_active
        self.assertEqual(still(cancel, "P1", [fresh, fire])["identifier"], "nowe")
        self.assertIsNone(still({**CANCEL, **area("1201")}, "P1", [fresh]))
        self.assertIsNone(still(cancel, "P1", [fire]))  # to nie jest powód do obaw
        self.assertEqual(still(cancel, "P3", [fire])["identifier"], "pozar")
        drill = {**fresh, "capStatus": "Exercise"}
        self.assertIsNone(still(cancel, "P1", [drill]))
        whole = {**fresh, **area("06")}
        self.assertEqual(still(cancel, "P1", [whole])["identifier"], "nowe")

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
            [
                a["priority"]
                for a in logic.active_alerts([low, ALARM], NOW, False, "P4")
            ],
            ["P1", "P3"],
        )

    def test_accounts_and_people(self):
        me = logic.clean_account({}, {"areas": ["3064", 5], "level": "P9", "badge": 0})
        self.assertEqual(me, {"areas": ["3064"], "level": "P4", "badge": True})
        observed = ["PL", "3064", "3021"]
        self.assertEqual(logic.my_areas(me, observed), ["3064"])
        default = logic.clean_account({}, {})
        self.assertEqual(logic.my_areas(default, observed), ["3064", "3021"])
        self.assertTrue(logic.at_home("3064", ["30"]))
        self.assertTrue(logic.at_home("3021", ["3021011"]))
        self.assertFalse(logic.at_home("1201", ["PL", "3064"]))
        bad = {"travel": 1, "travel_wait": 99, "summary_time": "25:00"}
        bad |= {"summary_days": [6, 0, 9], "phone": "notify.x"}
        person = logic.clean_person({}, bad)
        self.assertEqual(
            (person["travel"], person["travel_wait"], person["summary_time"]),
            (False, 30, "07:00"),
        )
        self.assertEqual((person["summary_days"], person["phone"]), ([0, 6], ""))
        phone = logic.clean_person(person, {"phone": "mobile_app_x"})
        self.assertEqual(phone["phone"], "mobile_app_x")
        self.assertEqual(logic.clean_person(phone, {"phone": ""})["phone"], "")

    def test_safety_and_drill(self):
        safety = logic.clean_safety({}, {"on": 1, "level": "P3", "remind": 99})
        self.assertEqual(safety, {"on": False, "level": "P1", "who": [], "remind": 30})
        bad = {"week": 0, "day": 7, "time": "7:00", "owner": 5}
        self.assertEqual(logic.clean_drill({}, bad), logic.DRILL)
        good = logic.clean_drill({}, {"week": 4, "day": 0, "time": "07:30"})
        self.assertEqual((good["week"], good["day"], good["time"]), (4, 0, "07:30"))
        self.assertEqual(str(logic.drill_day(2027, 1, 1, 5)), "2027-01-02")
        self.assertEqual(str(logic.drill_day(2027, 5, 1, 5)), "2027-05-01")
        self.assertEqual(str(logic.drill_day(2027, 2, 4, 6)), "2027-02-28")
        self.assertTrue(logic.touches(["30"], "3064"))
        self.assertTrue(logic.touches(["3064011"], "3064"))
        self.assertTrue(logic.touches([], "3064"))
        self.assertFalse(logic.touches(["12", "3021"], "3064"))

    def test_places(self):
        places = miejsca.Places.load()
        for point, code in (
            ((52.41, 16.93), "3064"),
            ((52.33, 16.8), "3021"),
            ((49.97, 20.43), "1201"),
            ((54.35, 18.65), "2261"),
            ((52.52, 13.4), None),
        ):
            self.assertEqual(places.county(*point), code)
        self.assertEqual(places.name("1201"), "powiat bocheński")
        self.assertEqual(places.name("3064"), "Poznań")

    def test_counties_on_the_map(self):
        one = logic.coverage(["1201", "3064011"])
        self.assertEqual(one["county_codes"], ["1201", "3064"])
        self.assertEqual(one["whole_codes"], [])
        self.assertEqual(logic.coverage(["12", "3064"])["whole_codes"], ["12"])
        self.assertEqual(len(logic.coverage(["PL"])["whole_codes"]), 16)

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

    def test_cancel_waits_for_details(self):
        """Tak wygląda odwołanie na liście z API: bez pola references."""
        _, _, seen = run([ALARM])
        short = {k: v for k, v in CANCEL.items() if k != "references"}
        types, _, seen = run([short], seen)
        self.assertEqual(types, [])
        self.assertNotIn(CANCEL["identifier"], seen)
        self.assertEqual(run([CANCEL], seen)[0], ["cancelled"])

    def test_cancel_of_a_series(self):
        """Odwołanie wskazuje pierwszy komunikat i jego nowszą wersję."""
        refs = [f"rcb,{key},x" for key in ("A", "B")]
        first = ALARM | {"identifier": "A"}
        second = ALARM | {"identifier": "B", "msgType": "Update"}
        end = CANCEL | {"identifier": "C", "references": " ".join(refs)}
        _, _, seen = run([first])
        self.assertEqual(run([end], seen)[1][0].original_id, "A")
        types, events, updated = run([second | {"references": refs[0]}], seen)
        self.assertEqual((types, events[0].original_id), (["updated"], "A"))
        types, events, after = run([end], updated)
        self.assertEqual((types, events[0].original_id), (["cancelled"], "B"))
        # Powtórzone odwołanie i odwołanie tylko pierwszej wersji też nie giną
        for odd, state in (
            (end | {"identifier": "D"}, after),
            (end | {"references": refs[0]}, updated),
        ):
            self.assertEqual(run([odd], state)[0], ["cancelled"])
        # Dwa osobne ostrzeżenia odwołane razem
        _, _, seen = run([first, ALARM | {"identifier": "B"}])
        _, events, _ = run([end], seen)
        self.assertEqual({event.original_id for event in events}, {"A", "B"})

    def test_order_uses_time_not_text(self):
        first = ALARM | {"identifier": "A", "sentAt": "2026-12-20T20:00:00+01:00"}
        update = ALARM | {
            "identifier": "B",
            "msgType": "Update",
            "references": "rcb,A,x",
            "sentAt": "2026-12-20T19:30:00Z",
        }
        self.assertEqual(run([update, first])[0], ["new", "updated"])

    def test_area_includes(self):
        """Tabela „Co obejmuje wybrany obszar” z README i Pomocy."""
        got = {
            area: [
                code
                for code in ("PL", "30", "3023", "3023042", "3023052", "3064")
                if logic.covers(ALARM | {"geocodes": [{"value": code}]}, area)
            ]
            for area in ("3023042", "3023", "30", "PL")
        }
        self.assertEqual(got["3023042"], ["PL", "30", "3023", "3023042"])
        self.assertEqual(got["3023"], ["PL", "30", "3023", "3023042", "3023052"])
        self.assertEqual(len(got["30"]), 6)
        self.assertEqual(len(got["PL"]), 6)
        self.assertIn("powiatu, województwa", logic.includes("3023042"))
        self.assertIn("gmin, województwa", logic.includes("3023"))
        self.assertIsNone(logic.includes("PL"))

    def test_odd_alert_does_not_stop_others(self):
        odd = ALARM | {"geocodes": ["3064", None, 14], "eventCode": ["X"], "sentAt": 5}
        clean = logic.clean_alert(odd)
        self.assertEqual(logic.area_codes(clean), ["3064", "14"])
        self.assertEqual(run([clean])[0], ["new"])
        self.assertTrue(logic.covers(clean, "3064"))
        none = logic.clean_alert(ALARM | {"geocodes": 1})
        self.assertEqual(logic.area_codes(none), [])
        self.assertEqual(logic.clean_alert(ALARM), ALARM)
        short = {k: v for k, v in CANCEL.items() if k != "references"}
        self.assertNotIn("references", logic.clean_alert(short))
        for junk in (None, "x", {}, {"identifier": 7}):
            self.assertIsNone(logic.clean_alert(junk))

    def test_hazard_filter(self):
        air = {**ALARM, "eventCode": "SECURITY-AIR"}
        for wanted, expected in ((["MET-BURZA"], []), (["SECURITY-AIR"], ["new"])):
            events, _ = logic.find_events([air], {}, NOW, False, "P4", wanted)
            self.assertEqual([e.type for e in events], expected)
            active = logic.active_alerts([air], NOW, False, "P4", wanted)
            self.assertEqual(len(active), len(expected))
        for odd in ({**ALARM, "eventCode": "NOWY-KOD"}, ALARM):
            events, _ = logic.find_events([odd], {}, NOW, False, "P4", ["MET-BURZA"])
            self.assertEqual(len(events), 1)

    def test_replaced(self):
        """Nowsza wersja zna pierwsze ostrzeżenie z serii i poprzedni koniec."""

        def alert(name, hour, end, *refs):
            return {
                **ALARM,
                "identifier": name,
                "msgType": "Update" if refs else "Alert",
                "sentAt": f"2026-12-20T{hour}:00:00Z",
                "expiresAt": end,
                "references": " ".join(f"rcb,{ref},x" for ref in refs),
            }

        a = alert("a", "10", "2026-12-20T21:45:00Z")
        b = alert("b", "15", "2026-12-20T22:45:00Z", "a")
        c = alert("c", "20", "2026-12-21T21:45:00Z", "b")
        history = logic.merge_history([], [a, b], NOW, 30, 50)
        self.assertEqual(
            logic.what_changed(c, history),
            {
                "changed": True,
                "first_sent": a["sentAt"],
                "previous_expires": b["expiresAt"],
                "previous_area": None,
                "previous_priority": None,
                "previous_identifiers": ["a", "b"],
                "previous_priorities": ["P1"],
            },
        )
        # Poprzedni obszar tylko wtedy, gdy się zmienił
        wide = logic.merge_history([], [{**b, "areaDesc": "lubelskie"}], NOW, 30, 50)
        for area, before in (("powiat włodawski", "lubelskie"), ("lubelskie", None)):
            found = logic.what_changed({**c, "areaDesc": area}, wide)
            self.assertEqual(found["previous_area"], before)
        lower = logic.what_changed({**c, "priority": "P2"}, history)
        self.assertEqual(lower["previous_priority"], "P1")
        # P1 -> P2 -> odwołanie: pamiętamy oba poziomy, a w każdej parze oba kierunki
        falling = logic.merge_history([], [a, {**b, "priority": "P2"}], NOW, 30, 50)
        cancel = {**CANCEL, "references": "rcb,b,x"}
        found = logic.what_changed(cancel, falling)
        self.assertEqual(found["previous_priorities"], ["P1", "P2"])
        for old in logic.LEVELS:
            before = logic.merge_history([], [{**b, "priority": old}], NOW, 30, 50)
            for new in logic.LEVELS:
                found = logic.what_changed({**c, "priority": new}, before)
                self.assertEqual(
                    found["previous_priority"], None if old == new else old
                )
        self.assertFalse(logic.what_changed(a, history)["changed"])
        self.assertEqual(
            logic.what_changed(c, []),
            {
                "changed": True,
                "first_sent": None,
                "previous_expires": None,
                "previous_area": None,
                "previous_priority": None,
                "previous_identifiers": [],
                "previous_priorities": [],
            },
        )
        # Lista z API nie ma pola references, więc nie może go skasować
        bare = {key: value for key, value in c.items() if key != "references"}
        history = logic.merge_history(history, [c], NOW, 30, 50)
        history = logic.merge_history(history, [bare], NOW, 30, 50)
        self.assertEqual(
            logic.replaced_at(history), {"a": b["sentAt"], "b": c["sentAt"]}
        )
        # Zapętlone wskazania nie mogą zawiesić odświeżania
        loop = [{**entry, "replaces": ["a", "b"]} for entry in history]
        self.assertTrue(logic.what_changed(c, loop)["changed"])

    def test_history(self):
        history = logic.merge_history([], [ALARM, CANCEL, NOTICE], NOW, 30, 50)
        self.assertEqual([h["identifier"] for h in history], [ALARM["identifier"]])
        self.assertEqual(logic.history_status(history[0], NOW), "active")
        placed = ALARM | {"geocodes": [{"value": "0604"}, {"value": "14"}]}
        full = logic.merge_history(history, [placed], NOW, 30, 50)
        self.assertEqual(full[0]["voivodeship_codes"], ["06", "14"])
        # lista z API bez obszarów nie może skasować znanych województw
        again = logic.merge_history(full, [ALARM], NOW, 30, 50)
        self.assertEqual(again[0]["voivodeship_codes"], ["06", "14"])
        cancelled = {**ALARM, "state": "Cancelled"}
        history = logic.merge_history(history, [cancelled], NOW, 30, 50)
        self.assertEqual(logic.history_status(history[0], NOW), "cancelled")
        late = NOW + timedelta(days=31)
        self.assertEqual(logic.merge_history(history, [], late, 30, 50), [])
        many = [{**ALARM, "identifier": f"X{i}"} for i in range(30)]
        self.assertEqual(len(logic.merge_history([], many, NOW, 30, 10)), 10)

    def test_colors(self):
        default = logic.clean_colors(None)
        self.assertEqual(default, logic.DEFAULT_COLORS)
        self.assertEqual(
            logic.event_colors("P1", default)["light_color"], [255, 16, 16]
        )
        own = logic.clean_colors({"P2": "#00FF10", "P3": "zielony", "X": "#000000"})
        self.assertEqual(own, {**default, "P2": "#00ff10"})
        self.assertEqual(logic.event_colors("P2", own)["light_color"], [16, 255, 16])
        self.assertEqual(logic.event_colors(None, own)["color"], default["P1"])

    def test_covers_both_ways(self):
        def codes(*values):
            return {"geocodes": [{"value": value} for value in values]}

        for code, expected in (
            ("30", True),
            ("3064", True),
            ("3064011", True),
            ("PL", True),
            ("3021", False),
            ("14", False),
        ):
            self.assertEqual(logic.covers(codes("14", code), "3064"), expected)
        self.assertTrue(logic.covers({}, "3064"))
        self.assertTrue(logic.covers(codes("14"), "PL"))
        # Wieś została miastem: rodzaj gminy 2 -> 3. Sąsiednia gmina to nadal co innego
        for code, expected in (
            ("3010053", True),
            ("3010054", True),
            ("3010062", False),
        ):
            self.assertEqual(logic.covers(codes(code), "3010052"), expected)

    def test_area_options(self):
        options = logic.area_options(
            {
                "2003": "powiat bielski",
                "2402": "powiat bielski",
                "1206": "powiat krakowski",
            }
        )
        self.assertEqual(options[0], "cała Polska (PL)")
        self.assertIn("województwo małopolskie (12)", options)
        self.assertIn("Kraków (1261)", options)
        self.assertIn("powiat krakowski (1206)", options)
        self.assertIn("powiat bielski, podlaskie (2003)", options)
        self.assertEqual(len(options), len(set(options)))

    def test_same_warning_on_radio(self):
        headline = "Zagrożenie atakiem z powietrza"
        for message, expected in (
            ("🔴P1 ALARM: Zagrozenie atakiem z powietrza. woj. lubelskie", True),
            ("UWAGA zagrożenie  atakiem z powietrza!", True),
            ("✅ODWOLANO P1: Zagrozenie atakiem z powietrza", False),
            ("Cześć, jak zasięg?", False),
        ):
            self.assertEqual(logic.same_warning(message, headline), expected)
        self.assertTrue(logic.same_warning("P3 silny wiatr", "TEST: Silny wiatr"))
        self.assertFalse(logic.same_warning("silny wiatr dzis", "Silny wiatr"))
        self.assertFalse(logic.same_warning("burza", "Burza"))

    def test_same_start_in_another_place(self):
        fire = "Pożar obiektu — powiat {}, woj. {}"
        ours = fire.format("bocheński", "małopolskie")
        for message, expected in (
            ("P3: Pozar obiektu - pow. bochenski", True),
            ("🟡P3: Pozar obiektu. pow. bochenski, woj. malopolskie", True),
            ("P3: Pozar obiektu - pow. boche..", True),
            ("P3: Pozar obiektu - pow. kielecki", False),
            ("P3: Pozar obiektu — powiat. Uwaga", True),
        ):
            message = message.replace(" - ", " — ")
            self.assertEqual(logic.same_warning(message, ours), expected, message)
        air = "Zagrożenie atakiem z powietrza"
        heard = "P1 ALARM: Zagrozenie atakiem z powietrza. woj. lubelskie i inne"
        self.assertTrue(logic.same_warning(heard, air, "woj. lubelskie podlaskie"))
        self.assertFalse(logic.same_warning(heard, air, "podkarpackie"))
        # „opolskie” jest częścią słowa „małopolskie”
        self.assertEqual(logic.places("woj. małopolskie")[1], {"malopolskie"})

    def test_strange_times_and_texts(self):
        alert = {
            **ALARM,
            "expiresAt": "9999-12-31T23:59:59Z",
            "sentAt": "wczoraj",
            "areaDesc": None,
        }
        cleaned = logic.clean_alert(alert)
        self.assertEqual((cleaned["expiresAt"], cleaned["sentAt"]), (None, None))
        self.assertFalse(logic.is_expired(cleaned, NOW))
        entry = logic.merge_history([], [cleaned], NOW, 30, 50)[0]
        self.assertEqual((entry["area"], entry["sent"]), ("", NOW.isoformat()))

    def test_long_text_ends_with_a_sentence(self):
        more = " Dalszy ciąg w widoku Alerty."
        self.assertEqual(logic.whole_sentences(" Idź. ", 9), "Idź.")
        text = "Idź do schronu, np. do piwnicy. Zostań w niej."
        whole = "Idź do schronu, np. do piwnicy." + more
        self.assertEqual(logic.whole_sentences(text, 41), whole)
        short = "Idź do schronu, np. do…" + more
        self.assertEqual(logic.whole_sentences(text, 27), short)

    def test_read_word_for_word(self):
        """Treść jest od nadawcy, od nas tylko zapowiedź na początku."""
        alert = {
            "headline": "Zagrożenie atakiem z powietrza",
            "area": "lubelskie (powiat zamojski, powiat Zamość)",
            "instruction": "Jesteś w budynku:\n• Idź do schronu. ",
            "type": "new",
        }
        text = (
            "Zagrożenie atakiem z powietrza. lubelskie (powiat zamojski, powiat Zamość). "
            "Jesteś w budynku:\n• Idź do schronu."
        )
        self.assertEqual(logic.spoken(alert), text)
        self.assertEqual(logic.reading_seconds("a" * 100), 11)
        changed = {**alert, "type": "updated"}
        self.assertEqual(logic.spoken(changed), f"Zmiana ostrzeżenia. {text}")
        drill = {**alert, "exercise": True}
        self.assertEqual(logic.spoken(drill), f"Ćwiczenie. {text}")
        trial = {"headline": "TEST: raz", "test": True, "exercise": True, "area": None}
        self.assertEqual(logic.spoken(trial), "Próba. Raz.")
        trial["headline"] = "TEST: próba alarmu"
        self.assertEqual(logic.spoken(trial), "Próba alarmu.")

    def test_chosen_text(self):
        """Krócej albo inaczej tylko na życzenie, a zapowiedź zostaje zawsze."""
        alert = {
            "headline": "Atak",
            "area": "Kraków {instrukcja}",
            "instruction": "Idź do schronu. " * 40,
            "priority": "P1",
            "type": "updated",
            "exercise": True,
        }
        say = lambda *more: logic.spoken(alert, *more)  # noqa: E731
        start = "Ćwiczenie. Zmiana ostrzeżenia. "
        self.assertEqual(say("title"), start + "Atak. Kraków {instrukcja}.")
        short = say("short")
        self.assertTrue(short.endswith("Idź do schronu. Dalszy ciąg w widoku Alerty."))
        self.assertLess(len(short), 420)
        own = say(
            "own", "Hej! {poziom} {tytuł}, {obszar}, {do kiedy}. {x}", "dziś, 23:00"
        )
        self.assertEqual(
            own, start + "Hej! P1 Atak, Kraków {instrukcja}, dziś, 23:00. {x}"
        )
        self.assertEqual(say("own", "  "), say())

    def test_notification_always_fits(self):
        counties = ", ".join(f"powiat łąkowy{i}" for i in range(400))
        alert = {"area": f"cały kraj ({counties})", "instruction": "Żółć. " * 900}
        found = logic.on_screen(alert)
        self.assertLess(sum(len(text.encode()) for text in found.values()), 2850)
        self.assertTrue(found["screen_area"].endswith("lista w widoku Alerty"))
        self.assertLess(len(logic.spoken({**alert, "headline": "x"}).encode()), 3050)
        same = {"area": "Kraków", "instruction": "Zostań."}
        self.assertEqual(list(logic.on_screen(same).values()), ["Kraków", "Zostań."])

    def test_pace(self):
        default = {"speed": 10.0, "pause": 2.0, "measured": {}}
        default |= {"mode": "full", "own": ""}
        for broken in (None, [], {"speed": "x", "pause": True, "measured": 5}):
            self.assertEqual(logic.clean_pace(broken), default)
        found = logic.clean_pace(
            {"speed": 99, "pause": 0, "measured": {"a": 13}, "mode": "x"}
        )
        self.assertEqual(
            found, default | {"speed": 20.0, "pause": 1.0, "measured": {"a": 13.0}}
        )
        # Liczy się najwolniejszy głos i zapas
        self.assertEqual(logic.slowest({"a": 11.7, "b": 12.5}), 11.1)
        self.assertEqual(logic.slowest({"a": 4}), 5.0)
        self.assertEqual(logic.reading_seconds("a" * 100, 20), 6)

    def test_official_short_text_on_radio(self):
        """Integracja nadaje krótki tekst urzędowy, a w nim tytuł jest inny."""
        title, area = "Zagrożenie atakiem z powietrza", "lubelskie (powiat zamojski)"
        end = "Zagrozenie z powietrza. Natychmiast schron sie w budynku."
        ours = f"lubelskie (5 powiatow). {end}"
        same = lambda text, short=ours: logic.same_warning(text, title, area, [short])  # noqa: E731
        self.assertTrue(same(f"🔴P1 {ours} alarm.gov.pl"))
        self.assertFalse(same(f"🔴P1 podkarpackie (8 powiatow). {end}"))
        self.assertFalse(same(f"✅ODWOLANIE: {ours}"))
        wait = f"Uwaga! {end} Czekaj na odwolanie alarmu."
        self.assertFalse(same(f"🔴P1 pow. debicki: {wait}", wait))
        heard = f"🔴P1 pow. zamojski: {wait}"
        self.assertTrue(
            logic.same_warning(heard, "Zagrożenie z powietrza — powiat zamojski", area)
        )

    def test_old_entries_are_forgotten(self):
        _, _, seen = run([ALARM])
        self.assertEqual(run([], seen, now=NOW + timedelta(days=8))[2], {})



class LevelsTest(unittest.TestCase):
    """Na jakim poziomie ostrzeżenie dotyczy obszaru. Przykłady ustalone 2.01.2027."""

    @classmethod
    def setUpClass(cls):
        cls.bundled = json.loads((_PATH.parent / "powiaty.json").read_text("utf-8"))
        logic.set_counties(cls.bundled)
        every = {*cls.bundled, *logic.CITY_COUNTIES}
        cls.greater_poland = sorted(code for code in every if code[:2] == "30")

    @classmethod
    def tearDownClass(cls):
        logic.set_counties()

    def levels(self, codes):
        places = ("3021103", "3064", "3021", "30", "PL")
        return [logic.relation(codes, place) for place in places]

    def test_own_level_only(self):
        self.assertEqual(self.levels(["3064"]), ["", "own", "", "czesc", "czesc"])
        self.assertEqual(self.levels(["3021"]), ["powiat", "", "own", "czesc", "czesc"])
        # Gmina to dla powiatu tylko część
        self.assertEqual(self.levels(["3021103"]), ["own", "", "czesc", "czesc", "czesc"])
        self.assertEqual(self.levels(["1863"]), ["", "", "", "", "czesc"])

    def test_whole_voivodeship_both_ways(self):
        expected = ["wojewodztwo", "wojewodztwo", "wojewodztwo", "own", "czesc"]
        self.assertEqual(len(self.greater_poland), 35)
        self.assertEqual(self.levels(["30"]), expected)
        self.assertEqual(self.levels(self.greater_poland), expected)
        # Powódź z 21.12.2026: dwa województwa i dwa powiaty
        flood = ["14", "18", "2201", "2203"]
        self.assertEqual(
            [logic.relation(flood, place) for place in ("1863", "18", "2201", "22")],
            ["wojewodztwo", "own", "own", "czesc"],
        )

    def test_almost_whole_is_not_whole(self):
        part = [code for code in self.greater_poland if code != "3064"]
        self.assertEqual(self.levels(part), ["powiat", "", "own", "czesc", "czesc"])

    def test_country(self):
        expected = ["kraj"] * 4 + ["own"]
        self.assertEqual(self.levels(["PL"]), expected)
        self.assertEqual(self.levels(list(logic.VOIVODESHIPS)), expected)

    def test_single_counties_everywhere_are_not_the_country(self):
        codes = [f"{code}01" for code in logic.VOIVODESHIPS if code != "30"] + ["3064"]
        self.assertEqual(self.levels(codes), ["", "own", "", "czesc", "czesc"])
        self.assertEqual(logic.coverage(codes)["scope"], "wojewodztwo")

    def test_unknown_place_concerns_everyone(self):
        for codes in ([], ["None"], ["??"]):
            self.assertEqual(self.levels(codes), ["own"] * 5)

    def test_changed_kind_of_commune(self):
        # Ostatnia cyfra to rodzaj gminy, wieś mogła zostać miastem
        self.assertEqual(logic.relation(["3021102"], "3021103"), "own")
        self.assertEqual(logic.relation(["3064011"], "3064"), "own")

    def test_older_or_newer_list_is_enough(self):
        fresh = {code for code in self.bundled if code != "3001"}
        logic.set_counties(fresh, self.bundled)
        self.addCleanup(logic.set_counties, self.bundled)
        without = [code for code in self.greater_poland if code != "3001"]
        for codes in (without, self.greater_poland):
            self.assertEqual(logic.relation(codes, "3064"), "wojewodztwo")

if __name__ == "__main__":
    unittest.main()
