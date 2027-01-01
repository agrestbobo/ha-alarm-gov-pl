"""Czy pliki dla użytkowników dają się wczytać."""

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

import yaml

ROOT = Path(__file__).parents[1]
BLUEPRINTS = ROOT / "blueprints/automation/alarm_gov_pl"

_SPEC = importlib.util.spec_from_file_location(
    "logic", ROOT / "custom_components/alarm_gov_pl/logic.py"
)
logic = importlib.util.module_from_spec(_SPEC)
sys.modules["logic"] = logic
_SPEC.loader.exec_module(logic)


class Loader(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loader.add_constructor("!input", lambda loader, node: f"input {node.value}")


def inputs(items):
    names = set()
    for key, value in items.items():
        names |= inputs(value["input"]) if "input" in value else {key}
    return names


class YamlTest(unittest.TestCase):
    def test_version_is_the_same(self):
        # Od tego numeru zależy, czy przeglądarki pobiorą nowe skrypty
        base = ROOT / "custom_components/alarm_gov_pl"
        manifest = json.loads((base / "manifest.json").read_text("utf-8"))
        self.assertIn(
            'VERSION = "' + manifest["version"] + '"\n',
            (base / "const.py").read_text("utf-8"),
        )

    def test_blueprints(self):
        files = sorted(BLUEPRINTS.glob("*.yaml"))
        self.assertEqual(
            [file.name for file in files], ["dom.yaml", "meshcore.yaml", "telefon.yaml"]
        )
        for file in files:
            with self.subTest(file.name):
                text = file.read_text(encoding="utf-8")
                # " #" bez cudzysłowu ucina opis
                self.assertNotRegex(text, r"(name|description|label): [^\"'>\n]* #")
                data = yaml.load(text, Loader=Loader)
                self.assertEqual(
                    inputs(data["blueprint"]["input"]),
                    set(re.findall(r"!input (\w+)", text)),
                )

    def test_page_asks_the_server_for_blueprints(self):
        """Stary plik z pamięci przeglądarki ukrywał podpowiedź o nowszej wersji."""
        panel = ROOT / "custom_components/alarm_gov_pl/frontend/panel.js"
        text = panel.read_text(encoding="utf-8")
        self.assertIn(
            'schematy/${kind}.yaml${new URL(import.meta.url).search}`, { cache: "no-store" }',
            text,
        )

    def test_bundled_blueprints_are_the_same(self):
        bundled = ROOT / "custom_components/alarm_gov_pl/frontend/schematy"
        for file in BLUEPRINTS.glob("*.yaml"):
            text = file.read_text(encoding="utf-8")
            self.assertEqual(text, (bundled / file.name).read_text(encoding="utf-8"))
            self.assertRegex(text, r"Wersja schematu: \d+")

    def test_meshcore_lists(self):
        text = (BLUEPRINTS / "meshcore.yaml").read_text(encoding="utf-8")
        for name, count in (("obszary", 1), ("kanaly", 2)):
            self.assertEqual(
                len(re.findall(rf"# lista: {name}\n\s*options: \[.*\]\n", text)), count
            )
        fields = yaml.load(text, Loader=Loader)["blueprint"]["input"]["pary"]
        fields = fields["selector"]["object"]["fields"]
        counties = json.loads(
            (ROOT / "custom_components/alarm_gov_pl/powiaty.json").read_text("utf-8")
        )
        self.assertEqual(
            fields["obszar"]["selector"]["select"]["options"],
            logic.area_options(counties),
        )

    def test_meshcore_regions(self):
        text = (BLUEPRINTS / "meshcore.yaml").read_text(encoding="utf-8")
        data = yaml.load(text, Loader=Loader)
        pairs = data["blueprint"]["input"]["regiony"]
        self.assertEqual(pairs["default"], [])
        options = pairs["selector"]["object"]["fields"]["region"]["selector"]
        values = [option["value"] for option in options["select"]["options"]]
        self.assertEqual(len(values), len(set(values)))
        for value in values:
            self.assertRegex(value, r"^[a-z0-9-]{1,28}$")
        # Nadaje integracja: przez kolejkę czatu albo prosto, zawsze z regionem i węzłem z listy
        self.assertNotIn("action: meshcore.", text)
        self.assertEqual(text.count("action: alarm_gov_pl.nadaj"), 1)
        self.assertEqual(text.count("'region': region_kanalu.get("), 1)
        self.assertEqual(text.count('wezel: "{{ wezel }}"'), 1)

    def test_examples(self):
        text = (ROOT / "docs/automatyzacje.md").read_text(encoding="utf-8")
        examples = re.findall(r"```yaml\n(.*?)```", text, re.S)
        self.assertEqual(len(examples), 9)
        for example in examples:
            data = yaml.safe_load(example)
            self.assertTrue("triggers" in data or "type" in data)

        bundled = (
            ROOT / "custom_components/alarm_gov_pl/frontend/pomoc/automatyzacje.md"
        )
        self.assertEqual(text, bundled.read_text(encoding="utf-8"))

    def test_dashboard(self):
        text = (ROOT / "dashboard/alerty.yaml").read_text(encoding="utf-8")
        self.assertEqual(len(yaml.safe_load(text)["sections"]), 3)

    def test_shared_files(self):
        """Te pliki są takie same w trzech integracjach. Zmiana jednego wymaga zmiany we wszystkich."""
        shared = json.loads(Path(__file__).with_name("wspolne.json").read_text())
        for name, digest in shared.items():
            data = (
                ROOT / "custom_components/alarm_gov_pl/frontend" / name
            ).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main()
