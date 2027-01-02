"""Kto dostaje ostrzeżenie: prawdziwe warunki ze schematów i prawdziwe poziomy z integracji.

Zasady ustalone 2.01.2027. Stare ustawienia mają działać dokładnie tak jak przedtem.
"""

import ast
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

import jinja2
import yaml

ROOT = Path(__file__).parents[1]
BASE = ROOT / "custom_components/alarm_gov_pl"
_SPEC = importlib.util.spec_from_file_location("logic", BASE / "logic.py")
logic = importlib.util.module_from_spec(_SPEC)
sys.modules["logic"] = logic
_SPEC.loader.exec_module(logic)
logic.set_counties(json.loads((BASE / "powiaty.json").read_text("utf-8")))

ENTRIES = {"mosina": "3021103", "poznan": "3064", "powiat": "3021", "slupecki": "3023", "wlkp": "30", "kraj": "PL"}
NAMES = {"3021103": "Mosina (3021103)", "3064": "Poznań (3064)", "3021": "powiat poznański (3021)", "3023": "powiat słupecki (3023)", "30": "województwo wielkopolskie (30)", "PL": "cała Polska (PL)"}
WLKP = sorted(c for c in {*logic._COUNTIES[0]["30"]})
ALERTS = {
    "Poznań": ["3064"],
    "powiat": ["3021"],
    "Mosina": ["3021103"],
    "słupecki": ["3023"],
    "cała Wielkopolska kodem": ["30"],
    "cała Wielkopolska powiatami": WLKP,
    "34 z 35": [c for c in WLKP if c != "3064"],
    "podkarpackie": ["18"],
    "cały kraj": list(logic.VOIVODESHIPS),
}


class Loader(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loader.add_constructor("!input", lambda loader, node: f"input {node.value}")
ENV = jinja2.Environment()
ENV.globals["config_entry_id"] = lambda name: name if name in ENTRIES else None
ENV.filters["config_entry_id"] = ENV.globals["config_entry_id"]
ENV.filters["regex_findall"] = lambda value, find: re.findall(find, value)
ENV.filters["regex_search"] = lambda value, find: re.search(find, value) is not None


def blueprint(name):
    return yaml.load((ROOT / f"blueprints/automation/alarm_gov_pl/{name}.yaml").read_text("utf-8"), Loader=Loader)


PHONE, HOME, RADIO = (blueprint(name) for name in ("telefon", "dom", "meshcore"))


def events(codes, kind="new", earlier=(), priority="P1", **more):
    """Zdarzenia, które po kolei zgłoszą wszystkie obszary objęte ostrzeżeniem."""

    def levels(places):
        found = {}
        for entry, teryt in ENTRIES.items():
            if level := logic.relation(places, teryt):
                found[entry] = found[teryt] = level
        return found

    told = []
    for entry, teryt in ENTRIES.items():
        touched = [codes, *earlier]
        if not any(logic.covers({"geocodes": [{"value": c} for c in item]}, teryt) for item in touched):
            continue
        yield {
            "type": kind, "priority": priority, "exercise": False, "test": False,
            "entry_id": entry, "monitored_teryt": teryt,
            "reported_by": list(told), "reported_teryt": [ENTRIES[item] for item in told],
            "teryt": codes, "relations": levels(codes), "earlier_relations": [levels(item) for item in earlier],
            "previous_priorities": [], **logic.coverage(codes), **more,
        }
        told.append(entry)


def count(document, event_list, **inputs):
    """Ile powiadomień wyjdzie z jednego ostrzeżenia."""
    values = {"poziomy": ["P1"], "odwolania": True, "cwiczenia": False, "proby": True, "przycisk": "X", "obszary": [], "zasady": []} | inputs
    template = ENV.from_string(document["conditions"][0]["value_template"])
    return sum(
        template.render(trigger={"id": "alert", "platform": "event", "event": {"data": event}}, **values).strip() == "True"
        for event in event_list
    )


def channels(event_list, rows, source=""):
    """Na które kanały pójdzie ostrzeżenie i z ilu osobnych przebiegów automatyzacji."""
    names, runs = set(), 0
    steps = next(step["variables"] for step in RADIO["actions"] if "pasuje" in step.get("variables", {}))
    for event in event_list:
        if not count(RADIO, [event], pary=rows, zrodlo=source, lista=""):
            continue
        runs += 1
        rules = ast.literal_eval(ENV.from_string(steps["reguly"]).render(pary=rows, prywatne=[]).strip())
        found = ENV.from_string(steps["pasuje"]).render(reguly=rules, alert=event, trigger={"platform": "event"}, odwolanie=event["type"] == "cancelled", zrodlo=source)
        names |= {row[1] for row in ast.literal_eval(found.strip())}
    return names, runs


def switches(**more):
    return {"powiat": True, "wojewodztwo": True, "kraj": True} | more


class RulesTest(unittest.TestCase):
    def who(self, document, area, **more):
        rule = {"obszar": area, **switches(**more)}
        return {name for name, codes in ALERTS.items() if count(document, events(codes), zasady=[rule])}

    def test_every_area_with_all_switches(self):
        whole = {"cała Wielkopolska kodem", "cała Wielkopolska powiatami", "cały kraj"}
        for document in (PHONE, HOME):
            self.assertEqual(self.who(document, "mosina"), {"Mosina", "powiat", "34 z 35"} | whole)
            self.assertEqual(self.who(document, "poznan"), {"Poznań"} | whole)
            self.assertEqual(self.who(document, "powiat"), {"powiat", "34 z 35"} | whole)
            self.assertEqual(self.who(document, "wlkp"), whole)
            self.assertEqual(self.who(document, "kraj"), {"cały kraj"})

    def test_switches_are_independent(self):
        both = {"cała Wielkopolska kodem", "cała Wielkopolska powiatami"}
        self.assertEqual(self.who(PHONE, "mosina", powiat=False), {"Mosina", "cały kraj"} | both)
        self.assertEqual(self.who(PHONE, "mosina", wojewodztwo=False), {"Mosina", "powiat", "34 z 35", "cały kraj"})
        self.assertEqual(self.who(PHONE, "poznan", wojewodztwo=False, kraj=False), {"Poznań"})
        self.assertEqual(self.who(PHONE, "poznan", kraj=False), {"Poznań"} | both)

    def test_part_of_the_area(self):
        """Mniejsze miejsca w środku dopiero po włączeniu, także w tablicy na ekranie."""
        whole = {"cała Wielkopolska kodem", "cała Wielkopolska powiatami", "cały kraj"}
        for document in (PHONE, HOME):
            self.assertEqual(self.who(document, "wlkp", czesc=True), set(ALERTS) - {"podkarpackie"})
            self.assertEqual(self.who(document, "powiat", czesc=True), {"powiat", "34 z 35", "Mosina"} | whole)
            self.assertEqual(self.who(document, "kraj", czesc=True), set(ALERTS))
            self.assertEqual(self.who(document, "wlkp", kraj=False, czesc=True), set(ALERTS) - {"podkarpackie", "cały kraj"})
            self.assertEqual(self.who(document, "wlkp", czesc=False), whole)
        self.assertEqual([logic.accepts(rule, "czesc") for rule in ({}, {"czesc": False}, {"czesc": True})], [False, False, True])
        # Zmiana zawężająca ostrzeżenie do części nadal dotyczy, więc telefon jej nie wycisza
        quiet = next(step["variables"]["dotyczy"] for step in PHONE["actions"] if "dotyczy" in step.get("variables", {}))
        event = next(events(["3023"], "updated", [WLKP]))
        for part in (True, False):
            self.assertEqual(ENV.from_string(quiet).render(alert=event, zasady=[{"obszar": "wlkp", "czesc": part}]).strip(), str(part))

    def test_once_even_with_many_areas(self):
        rules = [{"obszar": name, **switches()} for name in ENTRIES]
        for document in (PHONE, HOME):
            for name, codes in ALERTS.items():
                expected = 0 if name == "podkarpackie" else 1
                self.assertEqual(count(document, events(codes), zasady=rules), expected, name)
        # „wielkopolskie” zgłasza wcześniej, samo milczy i nie może zablokować powiatu
        late = [{**event, "reported_by": ["wlkp"]} for event in events(["3023"]) if event["entry_id"] == "slupecki"]
        rules = [{"obszar": name, **switches()} for name in ("wlkp", "slupecki")]
        self.assertEqual(count(PHONE, late, zasady=rules), 1)

    def test_change_and_cancel_reach_those_who_were_told(self):
        rule = [{"obszar": "wlkp", **switches()}]
        for kind in ("updated", "cancelled"):
            self.assertEqual(count(PHONE, events(["3023"], kind, [WLKP]), zasady=rule), 1)
            self.assertEqual(count(PHONE, events(["3023"], kind), zasady=rule), 0)
        # W domu zmiana, która już nas nie dotyczy, nie włącza syreny od nowa
        self.assertEqual(count(HOME, events(["3023"], "updated", [WLKP]), zasady=rule), 0)

    def test_warning_that_grew_rings_like_a_new_one(self):
        rule = [{"obszar": "slupecki", **switches()}]
        grown = events(["3064", "3023"], "updated", [["3064"]])
        self.assertEqual(count(PHONE, grown, zasady=rule), 1)

    def test_unknown_place_reaches_everyone(self):
        for name in ENTRIES:
            for document in (PHONE, HOME):
                self.assertEqual(count(document, events([]), zasady=[{"obszar": name, **switches()}]), 1)

    def test_old_settings_work_as_before(self):
        for document in (PHONE, HOME):
            for entry, teryt in ENTRIES.items():
                for name, codes in ALERTS.items():
                    before = logic.covers({"geocodes": [{"value": c} for c in codes]}, teryt)
                    self.assertEqual(count(document, events(codes), obszary=[entry]), int(before), (entry, name))

    def row(self, teryt, channel, **more):
        return {"obszar": NAMES[teryt], "kanal": channel, "poziomy": ["P1"], **more}

    def test_radio_new_rules(self):
        rows = [
            self.row("3064", "#poznan", kraj=False),
            self.row("3021103", "Rodzina"),
            self.row("30", "#wlkp", kraj=False),
            self.row("PL", "#polska"),
        ]
        expected = {
            "Poznań": {"#poznan"},
            "powiat": {"Rodzina"},
            "Mosina": {"Rodzina"},
            "słupecki": set(),
            "cała Wielkopolska kodem": {"#poznan", "#wlkp", "Rodzina"},
            "cała Wielkopolska powiatami": {"#poznan", "#wlkp", "Rodzina"},
            "34 z 35": {"Rodzina"},
            "podkarpackie": set(),
            "cały kraj": {"#polska", "Rodzina"},
        }
        for name, codes in ALERTS.items():
            found, runs = channels(events(codes), rows)
            self.assertEqual(found, expected[name], name)
            # Wszystkie wiersze w jednym przebiegu, inaczej kanał dostałby to samo dwa razy
            self.assertLessEqual(runs, 1, name)

    def test_radio_part_of_the_area(self):
        rows = [self.row("3064", "#poznan"), self.row("30", "#wlkp", czesc=True), self.row("PL", "#polska")]
        for name, codes in ALERTS.items():
            found, runs = channels(events(codes), rows)
            self.assertEqual("#wlkp" in found, name != "podkarpackie", name)
            self.assertEqual("#polska" in found, name == "cały kraj", name)
            self.assertLessEqual(runs, 1, name)

    def test_radio_old_rules(self):
        rows = [self.row("3064", "#poznan"), self.row("30", "#wlkp"), self.row("PL", "#polska")]
        expected = {
            "Poznań": {"#poznan", "#wlkp"},
            "powiat": {"#wlkp"},
            "Mosina": {"#wlkp"},
            "słupecki": {"#wlkp"},
            "cała Wielkopolska kodem": {"#poznan", "#wlkp"},
            "cała Wielkopolska powiatami": {"#poznan", "#wlkp"},
            "34 z 35": {"#wlkp"},
            "podkarpackie": set(),
            "cały kraj": {"#polska"},
        }
        for name, codes in ALERTS.items():
            self.assertEqual(channels(events(codes), rows, "kraj"), (expected[name], 1), name)


if __name__ == "__main__":
    unittest.main()
