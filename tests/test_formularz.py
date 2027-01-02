"""Pola na stronie mają te same wartości startowe, zakresy i wybory co schematy."""

import json
from pathlib import Path
import subprocess
import unittest

import yaml

ROOT = Path(__file__).parents[1]
FRONTEND = ROOT / "custom_components/alarm_gov_pl/frontend"
# Te pola strona ustawia inaczej albo zostawia w edytorze automatyzacji
ELSEWHERE = {
    "telefon": {"obszary", "akcje"},
    "dom": {"obszary", "warunki", "na_start", "na_koniec"},
    "meshcore": {"pary", "regiony", "zrodlo", "pamiec"},
}


class Loader(yaml.SafeLoader):
    """YAML ze znacznikiem !input."""


Loader.add_constructor("!input", lambda loader, node: None)


def inputs(kind):
    """Pola schematu, także te w zwijanych częściach."""
    found = {}
    text = (FRONTEND / f"schematy/{kind}.yaml").read_text("utf-8")
    for key, item in yaml.load(text, Loader)["blueprint"]["input"].items():
        found.update(item["input"] if "input" in item else {key: item})
    return found


class FieldsTest(unittest.TestCase):
    def test_same_as_blueprints(self):
        code = f"""import {{ FIELDS, FOLDS }} from "{(FRONTEND / 'formularz.js').as_uri()}";
console.log(JSON.stringify([FIELDS, Object.fromEntries(Object.entries(FOLDS).map(([kind, folds]) => [kind, folds.flatMap(([, keys]) => keys)]))]));"""
        out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True)
        fields, folds = json.loads(out.stdout)
        for kind, own in fields.items():
            schema = inputs(kind)
            with self.subTest(kind):
                self.assertEqual(set(own) | ELSEWHERE[kind], set(schema))
                self.assertLessEqual(set(folds[kind]), set(own))
            for key, field in own.items():
                with self.subTest(f"{kind}.{key}"):
                    item = schema[key]
                    if "default" in item:
                        self.assertEqual(field["start"], item["default"])
                    (name, selector), = item["selector"].items()
                    if field["type"] == "number":
                        self.assertEqual([field[k] for k in ("min", "max", "step")], [selector[k] for k in ("min", "max", "step")])
                    if field["type"] == "choice":
                        options = [o["value"] if isinstance(o, dict) else o for o in selector["options"]]
                        self.assertEqual(list(field["options"]), options)
                    if field["type"] == "yes":
                        self.assertEqual(name, "boolean")


class NamesTest(unittest.TestCase):
    def test_every_name_in_genitive(self):
        names = [*json.loads((FRONTEND.parent / "powiaty.json").read_text("utf-8")).values(), "województwo wielkopolskie", "województwo kujawsko-pomorskie"]
        code = f"""import {{ ofName }} from "{(FRONTEND / 'formularz.js').as_uri()}";
console.log(JSON.stringify({json.dumps(names)}.map(ofName)));"""
        found = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout)
        for name, other in zip(names, found, strict=True):
            self.assertRegex(other, r"^(powiatu|województwa) ([\wąćęłńóśźż-]+ego ?)+$", name)
        shown = dict(zip(names, found, strict=True))
        self.assertEqual(shown["powiat słupecki"], "powiatu słupeckiego")
        self.assertEqual(shown["powiat łódzki wschodni"], "powiatu łódzkiego wschodniego")


if __name__ == "__main__":
    unittest.main()
