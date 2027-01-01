"""Nasłuch kanałów i lista obszarów dla MeshCore, bez instalowania HA."""

import asyncio
from datetime import UTC, datetime, timedelta
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
clock = [datetime(2027, 1, 1, tzinfo=UTC)]
saved = {}


def stub(name, **items):
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(items)


class Store:
    def __class_getitem__(cls, _item):
        return cls

    def __init__(self, _hass, _version, key):
        self.key = key

    async def async_load(self):
        return saved.get(self.key)

    async def async_save(self, data):
        saved[self.key] = data


dt = types.SimpleNamespace(
    utcnow=lambda: clock[0], parse_datetime=datetime.fromisoformat
)
stub("homeassistant")
stub(
    "homeassistant.core",
    CALLBACK_TYPE=object,
    Event=object,
    HomeAssistant=object,
    callback=lambda f: f,
)
stub("homeassistant.helpers")
stub("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda _: None)
stub("homeassistant.helpers.event", async_call_later=lambda *_: None)
stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.util", dt=dt)
stub("aiohttp", ClientError=OSError, ClientSession=object, ClientTimeout=object)
stub("alarm_gov_pl")
sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
radio = importlib.import_module("alarm_gov_pl.radio")
obszary = importlib.import_module("alarm_gov_pl.obszary")
source = importlib.import_module("alarm_gov_pl.source")
AlarmGovPlError = importlib.import_module("alarm_gov_pl.api").AlarmGovPlError


class Hass:
    def __init__(self):
        self.now = 10000.0
        self.data = {}
        self.tasks = []
        self.loop = types.SimpleNamespace(time=lambda: self.now)
        self.bus = types.SimpleNamespace(async_listen=self.listen)

    def listen(self, name, action):
        run = lambda **data: action(types.SimpleNamespace(data=data))  # noqa: E731
        setattr(self, "hear" if name == "meshcore_message" else "mesh", run)

    async def async_add_executor_job(self, job):
        return job()

    def async_create_background_task(self, coro, _name):
        self.tasks.append(asyncio.ensure_future(coro))


class RadioTest(unittest.TestCase):
    def test_someone_was_first(self):
        hass = Hass()
        listener = radio.async_get_radio(hass)
        text = "P1: Zagrozenie atakiem z powietrza"
        find = lambda *channels: listener.async_find(  # noqa: E731
            "Zagrożenie atakiem z powietrza", list(channels)
        )["kto"]
        hass.hear(
            message_type="channel", channel="#polska", message=text, outgoing=True
        )
        hass.hear(message_type="direct", channel="#polska", message=text)
        self.assertEqual(find("#polska"), "")
        hass.hear(
            message_type="channel", channel="#Polska", message=text, sender_name="Ala"
        )
        self.assertEqual(find("#polska"), "Ala")
        self.assertEqual(find("#krakow"), "")
        hass.now += 31 * 60
        self.assertEqual(find("#polska"), "")

    def test_meshtastic(self):
        hass = Hass()
        listener = radio.async_get_radio(hass)
        title = "Zagrożenie atakiem z powietrza"
        listener.mesh = {("m", 1): "Dom · Meshtastic"}
        for channel, sender in ((1, "Ala"), (2, "Ola"), (None, "Ela")):
            data = {
                "to": {"channel": channel},
                "message": "P1: Zagrozenie atakiem z powietrza",
                "from_long_name": sender,
            }
            hass.mesh(config_entry_id="m", data=data)
        # Kanał o numerze, którego nie znamy, i prywatna się nie liczą
        self.assertEqual(listener.async_find(title, ["Dom · Meshtastic"])["kto"], "Ala")
        self.assertEqual(listener.async_find(title, ["Dom"])["kto"], "")

    def test_the_same_title_elsewhere(self):
        """Obszar bierze się z ostrzeżenia, które właśnie zgłoszono."""
        hass = Hass()
        listener = radio.async_get_radio(hass)
        title = "Zagrożenie atakiem z powietrza"
        hass.hear(
            message_type="channel",
            channel="#polska",
            message="P1 ALARM: Zagrozenie atakiem z powietrza. woj. lubelskie",
            sender_name="Ala",
        )
        for area, expected in (("woj. lubelskie", "Ala"), ("woj. podlaskie", "")):
            boards = types.SimpleNamespace(
                async_area=lambda _, area=area: area, async_shorts=lambda _: []
            )
            hass.data["alarm_gov_pl_plansza"] = boards
            self.assertEqual(listener.async_find(title, ["#polska"])["kto"], expected)


class AreasTest(unittest.IsolatedAsyncioTestCase):
    async def test_monthly_refresh(self):
        hass = Hass()
        calls = []
        error = [True]

        async def counties(code):
            calls.append(code)
            if error[0]:
                raise AlarmGovPlError("HTTP 503")
            return {f"{code}01": "POWIAT NOWY", "1261": "KRAKÓW"}

        source.async_get_source(hass).client = types.SimpleNamespace(counties=counties)
        areas = await obszary.async_get_areas(hass)

        async def options():
            result = areas.async_options()
            await asyncio.gather(*hass.tasks)
            return result

        self.assertEqual(len(await options()), 397)
        self.assertEqual(len(calls), 1)
        await options()
        self.assertEqual(len(calls), 1)  # po błędzie dopiero jutro
        error[0] = False
        clock[0] += timedelta(days=2)
        self.assertEqual(len(await options()), 397)
        self.assertEqual(len(calls), 17)
        self.assertIn("powiat nowy, małopolskie (1201)", await options())
        self.assertEqual(sum("(1261)" in item for item in areas.async_options()), 1)
        clock[0] += timedelta(days=31)
        await options()
        self.assertEqual(len(calls), 33)

        other = Hass()
        source.async_get_source(other).client = types.SimpleNamespace(counties=counties)
        again = await obszary.async_get_areas(other)
        self.assertIn("powiat nowy, małopolskie (1201)", again.async_options())
        self.assertEqual(len(calls), 33)


if __name__ == "__main__":
    unittest.main()
