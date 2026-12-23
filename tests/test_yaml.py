"""Czy pliki dla użytkowników dają się wczytać."""

from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).parents[1]
BLUEPRINTS = ROOT / "blueprints/automation/alarm_gov_pl"


class Loader(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loader.add_constructor("!input", lambda loader, node: f"input {node.value}")


def inputs(items):
    names = set()
    for key, value in items.items():
        names |= inputs(value["input"]) if "input" in value else {key}
    return names


class YamlTest(unittest.TestCase):
    def test_blueprints(self):
        files = sorted(BLUEPRINTS.glob("*.yaml"))
        self.assertEqual([file.name for file in files], ["dom.yaml", "telefon.yaml"])
        for file in files:
            with self.subTest(file.name):
                text = file.read_text(encoding="utf-8")
                data = yaml.load(text, Loader=Loader)
                self.assertEqual(
                    inputs(data["blueprint"]["input"]),
                    set(re.findall(r"!input (\w+)", text)),
                )

    def test_bundled_blueprints_are_the_same(self):
        bundled = ROOT / "custom_components/alarm_gov_pl/frontend/schematy"
        for file in BLUEPRINTS.glob("*.yaml"):
            text = file.read_text(encoding="utf-8")
            self.assertEqual(text, (bundled / file.name).read_text(encoding="utf-8"))
            self.assertRegex(text, r"Wersja schematu: \d+")

    def test_examples(self):
        text = (ROOT / "docs/automatyzacje.md").read_text(encoding="utf-8")
        examples = re.findall(r"```yaml\n(.*?)```", text, re.S)
        self.assertEqual(len(examples), 8)
        for example in examples:
            data = yaml.safe_load(example)
            self.assertTrue("triggers" in data or data.get("type") == "markdown")

        bundled = ROOT / "custom_components/alarm_gov_pl/frontend/pomoc/automatyzacje.md"
        self.assertEqual(text, bundled.read_text(encoding="utf-8"))

    def test_dashboard(self):
        text = (ROOT / "dashboard/alerty.yaml").read_text(encoding="utf-8")
        self.assertEqual(len(yaml.safe_load(text)["sections"]), 3)


if __name__ == "__main__":
    unittest.main()
