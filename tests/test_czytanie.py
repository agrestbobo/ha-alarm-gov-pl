"""Kolejka czytania na głos, bez instalowania HA."""

import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
for name in (
    "homeassistant",
    "homeassistant.core",
    "homeassistant.helpers",
    "alarm_gov_pl",
):
    sys.modules.setdefault(name, types.ModuleType(name))
core = vars(sys.modules["homeassistant.core"])
core.setdefault("HomeAssistant", object)
core.setdefault("CALLBACK_TYPE", object)
vars(sys.modules["homeassistant.helpers"]).setdefault("device_registry", None)
core.setdefault("callback", lambda f: f)
sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
czytanie = importlib.import_module("alarm_gov_pl.czytanie")


class ReadingTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.line = czytanie.Reading(lambda: self.now)

    def start(self, name, level="P1", seconds=30, old="", phone="ala"):
        found = self.line.start(phone, name, level, seconds, old)
        return found["czekaj"], found["przerwij"]

    def test_whose_phone_rings(self):
        """„Potwierdzam na moim telefonie” dotyczy tylko telefonów tego konta."""
        told = []
        stop = self.line.async_listen(lambda: told.append(1))
        self.line.devices("ala", ["telefon-ali", "tablet-ali"])
        self.line.devices("olek", ["telefon-olka"])
        self.start("a")
        self.start("b", phone="olek")
        self.line.changed()
        self.assertEqual(self.line.ringing({"tablet-ali"}), [("ala", "a")])
        self.assertEqual(self.line.ringing({"inny"}), [])
        self.assertEqual(self.line.ringing(set()), [])
        self.line.stop("ala", "a")
        self.assertEqual(self.line.ringing({"tablet-ali"}), [])
        stop()
        self.line.changed()
        self.assertEqual(told, [1])

    def again(self, name, seconds=10):
        return self.line.again("ala", name, seconds)["czytaj"]

    def test_in_turn(self):
        self.assertEqual(self.start("a"), (0, False))
        self.assertEqual(self.start("b"), (30, False))
        self.assertEqual(self.start("b", phone="olek"), (0, False))
        self.now += 60
        self.assertFalse(self.again("a"))  # powtarza się nowsze
        self.assertTrue(self.again("b"))
        self.now += 5
        self.assertFalse(self.again("b"))  # jeszcze czyta
        self.now += 5
        self.line.stop("ala", "b")
        self.assertTrue(self.again("a"))

    def test_turn_is_checked_after_the_signal(self):
        """Pilniejsze przyszło w czasie sygnału, więc mniej pilne już się nie odzywa."""
        mine = lambda name: self.line.mine("ala", name)["czytaj"]  # noqa: E731
        self.start("a", "P2")
        self.assertTrue(mine("a"))
        self.now += 5
        self.start("b", "P1")
        self.assertEqual((mine("a"), mine("b")), (False, True))

    def test_confirmed_is_not_repeated(self):
        self.start("a")
        self.now += 40
        self.assertFalse(self.line.again("ala", "a", 10)["koniec"])
        self.line.stop("ala", "a")
        found = self.line.again("ala", "a", 10)
        self.assertEqual((found["czytaj"], found["koniec"]), (False, True))

    def test_more_urgent_interrupts(self):
        self.start("a", "P2")
        self.now += 5
        self.assertEqual(self.start("b", "P1"), (0, True))
        self.assertEqual(self.start("c", "P2"), (30, False))
        self.now += 60
        self.assertEqual([self.again(name) for name in "abc"], [False, True, False])

    def test_newer_version_interrupts_the_old_one(self):
        self.start("a")
        self.now += 5
        self.assertEqual(self.start("b", old="a"), (0, True))
        self.now += 30
        self.assertTrue(self.again("b"))

    def test_stop_only_own_voice(self):
        self.start("a")
        self.start("b")  # czeka na swoją kolej
        self.now += 5
        self.assertFalse(self.line.stop("ala", "x")["przerwij"])
        self.assertFalse(self.line.stop("nikt", "")["przerwij"])
        self.assertTrue(self.line.stop("ala", "a")["przerwij"])  # „Potwierdzam”
        self.now += 30
        self.assertTrue(self.line.stop("ala", "b")["przerwij"])

    def test_confirmed_before_its_turn(self):
        self.start("a")
        self.start("b")
        self.assertFalse(self.line.stop("ala", "b")["przerwij"])
        self.assertEqual(self.start("c"), (30, False))

    def test_forgets_the_silent(self):
        """Wyłączona automatyzacja nie może uciszyć pozostałych na zawsze."""
        self.start("a")
        self.start("b")
        for _ in range(12):
            self.now += 60
            found = self.again("a")
        self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
