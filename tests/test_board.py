"""Plansza i wyciszanie bez instalowania HA."""

import importlib
from io import BytesIO
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
timers = []


def call_later(_hass, delay, action):
    timer = (delay, action)
    timers.append(timer)
    return lambda: timers.remove(timer) if timer in timers else None


class Fake(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return MagicMock()


def same(*_args, **_kwargs):
    return lambda function: function


for name in (
    "voluptuous",
    "aiohttp",
    "homeassistant",
    "homeassistant.components",
    "homeassistant.components.http",
    "homeassistant.components.media_player",
    "homeassistant.core",
    "homeassistant.helpers",
    "homeassistant.helpers.event",
    "homeassistant.helpers.storage",
):
    sys.modules[name] = Fake(name)
sys.modules["homeassistant.core"].callback = lambda function: function
sys.modules["homeassistant.helpers.event"].async_call_later = call_later
sys.modules["homeassistant.components.http"].HomeAssistantView = object
sys.modules["homeassistant.components"].websocket_api = types.SimpleNamespace(
    websocket_command=same,
    async_response=lambda f: f,
    require_admin=lambda f: f,
    ActiveConnection=object,
)
sys.modules["alarm_gov_pl"] = types.ModuleType("alarm_gov_pl")
sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
board = importlib.import_module("alarm_gov_pl.board")


def alert(identifier, priority="P1", kind="new"):
    return {
        "identifier": identifier,
        "priority": priority,
        "type": kind,
        "headline": "Zagrożenie",
        "area": "powiat krakowski",
        "color": "#e53935",
    }


class BoardTest(unittest.TestCase):
    def setUp(self):
        timers.clear()
        self.hass = MagicMock()
        self.hass.loop.time.return_value = 1000
        self.boards = board.Boards(self.hass)
        self.boards.users = ["tablet"]

    def shown(self, user="tablet"):
        found = self.boards.async_current(user)
        return found and found["identifier"]

    def event(self, **data):
        return types.SimpleNamespace(data=data)

    def test_only_selected_users_until_acknowledged(self):
        self.boards.async_remember(alert("a"))
        self.boards.async_show("a", 60)
        self.assertEqual(self.shown(), "a")
        self.assertIsNone(self.shown("telefon"))
        self.boards.async_on_ack(self.event(identifier="b"))
        self.assertEqual(self.shown(), "a")
        self.boards.async_on_ack(self.event(identifier="a"))
        self.assertIsNone(self.shown())
        self.assertEqual(timers, [])

    def test_most_urgent_first_and_timeout(self):
        for key, level in (("p2", "P2"), ("p1", "P1"), ("p3", "P3")):
            self.boards.async_remember(alert(key, level))
            self.boards.async_show(key, 60)
        self.assertEqual(self.shown(), "p1")
        timers[1][1](None)
        self.assertEqual(self.shown(), "p2")

    def test_what_the_alarm_does_next(self):
        everything = lambda _alert: True  # noqa: E731
        remember = lambda name, level, at, **more: self.boards.async_remember(  # noqa: E731
            alert(name, level) | {"reported_at": at} | more
        )
        ask = lambda name, since, acked=(), wanted=everything: (  # noqa: E731
            lambda found: (found[0], found[1].get("identifier"))
        )(self.boards.async_next(name, since, wanted, set(acked)))
        remember("a", "P2", 10)
        self.assertEqual(ask("a", 10), ("trwa", None))
        self.assertEqual(ask("a", 10, ["a"]), ("koniec", None))
        remember("b", "P3", 11)  # mniej pilne
        self.assertEqual(ask("a", 10), ("trwa", None))
        remember("c", "P1", 12)
        self.assertEqual(ask("a", 10), ("przejecie", "c"))
        self.assertEqual(ask("a", 10, ["c"]), ("trwa", None))
        nothing = lambda _alert: False  # noqa: E731
        self.assertEqual(ask("a", 10, wanted=nothing), ("trwa", None))
        # Obecne odwołano, a przyszło nowe
        self.boards._recent.pop("a")
        self.assertEqual(ask("a", 10, ["c"]), ("przejecie", "b"))
        self.assertEqual(ask("a", 12), ("koniec", None))
        remember("d", "P1", 13, type="updated", original_identifier="c")
        self.assertEqual(ask("c", 12), ("zmiana", "d"))
        # Ten sam komunikat z drugiego obszaru nie jest nowy
        remember("c", "P1", 20, entry_id="drugi")
        self.assertEqual(self.boards.async_get("c")["reported_at"], 12)
        remember("e", "P1", 30, expires="2020-01-01T00:00:00+00:00")
        self.assertEqual(ask("d", 13), ("trwa", None))

    def test_sample_board_does_not_break_the_alarm(self):
        """Próbna plansza zostaje w pamięci, a alarm ma działać dalej."""
        self.boards.async_remember(alert("a", "P2") | {"reported_at": 10})
        self.boards.async_sample("red")
        found = self.boards.async_next("a", 10, lambda _: True, set())
        self.assertEqual(found, ("trwa", {}))
        found = self.boards.async_next("a", 0, lambda _: True, set())
        self.assertEqual(found, ("trwa", {}))

    def test_reading_in_turn(self):
        """Głośniki czytają tak samo pilne po kolei, jak telefon."""
        for at, (name, level) in enumerate((("a", "P2"), ("b", "P2"), ("c", "P2"))):
            self.boards.async_remember(alert(name, level) | {"reported_at": at + 1})
        ask = lambda name, since, queue, acked=(): (  # noqa: E731
            lambda found: (found[0], found[1].get("identifier"))
        )(self.boards.async_next(name, since, lambda _: True, set(acked), queue))
        self.assertEqual(ask("a", 1, ""), ("przejecie", "c"))
        self.assertEqual(ask("a", 1, "czekaj"), ("trwa", None))
        self.assertEqual(ask("a", 1, "dalej"), ("przejecie", "b"))
        self.assertEqual(ask("b", 2, "dalej"), ("przejecie", "c"))
        self.assertEqual(ask("a", 1, "czekaj", ["a"]), ("przejecie", "b"))
        self.boards.async_remember(alert("d", "P1") | {"reported_at": 9})
        self.assertEqual(ask("a", 1, "czekaj"), ("przejecie", "d"))

    def test_update_and_cancel(self):
        self.boards.async_remember(alert("a"))
        self.boards.async_show("a", 60)
        self.boards.async_remember(alert("b", kind="updated"))
        self.boards.async_on_alert(
            self.event(type="updated", identifier="b", original_identifier="a")
        )
        self.assertEqual(self.shown(), "b")
        self.boards.async_on_alert(
            self.event(type="cancelled", identifier="c", original_identifier="b")
        )
        self.assertIsNone(self.shown())
        self.assertEqual(self.boards.async_recent(), ["a"])

    def test_silence_covers_every_recent_alert(self):
        self.boards.async_remember(alert("stary"))
        self.hass.loop.time.return_value = 5000
        self.boards.async_remember(alert("dom"))
        self.boards.async_remember(alert("inny region"))
        self.assertEqual(self.boards.async_recent(), ["inny region", "dom"])

    def test_alarm_for_card(self):
        self.hass.config.components = set()
        self.boards.blocked = ["dziecko"]
        self.assertFalse(self.boards.async_alarm("tablet", False)["board"])
        self.boards.async_remember(alert("a"))
        self.boards.async_show("a", 7200)
        self.assertEqual(
            self.boards.async_alarm("tablet", False),
            {"allowed": True, "board": True, "automations": []},
        )
        self.assertFalse(self.boards.async_alarm("dziecko", False)["allowed"])
        self.assertTrue(self.boards.async_alarm("dziecko", True)["allowed"])
        # Plansza może wisieć dłużej niż godzinę i dalej da się ją wyciszyć
        self.hass.loop.time.return_value = 6000
        self.assertEqual(self.boards.async_recent(), ["a"])
        self.boards.async_on_ack(self.event(identifier="a"))
        self.assertFalse(self.boards.async_alarm("tablet", False)["board"])

    def test_image(self):
        from PIL import Image

        for text in ("", "x" * 300, "Zażółć gęślą jaźń " * 40):
            data = board._draw({**alert("a"), "headline": text, "area": text})
            self.assertEqual(Image.open(BytesIO(data)).size, (1000, 1000))


if __name__ == "__main__":
    unittest.main()
