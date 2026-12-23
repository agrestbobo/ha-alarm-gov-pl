"""Czy pliki dla użytkowników dają się wczytać."""

from pathlib import Path
import re
import unittest

import yaml

ROOT = Path(__file__).parents[1]
BLUEPRINT = ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml"


class Loader(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loader.add_constructor("!input", lambda loader, node: f"input {node.value}")


def inputs(items):
    names = set()
    for key, value in items.items():
        names |= inputs(value["input"]) if "input" in value else {key}
    return names


class YamlTest(unittest.TestCase):
    def test_blueprint(self):
        text = BLUEPRINT.read_text(encoding="utf-8")
        data = yaml.load(text, Loader=Loader)
        self.assertEqual(
            inputs(data["blueprint"]["input"]), set(re.findall(r"!input (\w+)", text))
        )
        self.assertEqual([t["id"] for t in data["triggers"]], ["alert", "klik"])

    def test_dashboard(self):
        text = (ROOT / "dashboard/alerty.yaml").read_text(encoding="utf-8")
        self.assertEqual(len(yaml.safe_load(text)["sections"]), 3)


if __name__ == "__main__":
    unittest.main()
