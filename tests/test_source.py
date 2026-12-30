"""Czy wszystkie obszary korzystają z jednego zapytania. Bez instalowania HA."""

import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
timers = []


def call_later(_hass, delay, action):
    timer = [delay, action]
    timers.append(timer)
    return lambda: timers.remove(timer) if timer in timers else None


def stub(name, **items):
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(items)


stub("homeassistant")
stub(
    "homeassistant.core",
    CALLBACK_TYPE=object,
    HomeAssistant=object,
    callback=lambda f: f,
)
stub("homeassistant.helpers")
stub("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda _: None)
stub("homeassistant.helpers.event", async_call_later=call_later)
stub("aiohttp", ClientError=OSError, ClientSession=object, ClientTimeout=object)
stub("alarm_gov_pl")
sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
source = importlib.import_module("alarm_gov_pl.source")
AlarmGovPlError = importlib.import_module("alarm_gov_pl.api").AlarmGovPlError


class Hass:
    def __init__(self):
        self.now = 1000.0
        self.loop = types.SimpleNamespace(time=lambda: self.now)
        self.data = {}

    def async_create_task(self, coro):
        return asyncio.ensure_future(coro)


class Client:
    def __init__(self):
        self.calls = []
        self.error = False
        self.alerts = [
            {"identifier": "malopolska", "geocodes": [{"value": "12"}]},
            {"identifier": "gmina", "geocodes": [{"value": "1217012"}]},
        ]

    async def active(self, teryt="PL"):
        self.calls.append(teryt)
        await asyncio.sleep(0)
        if self.error:
            raise AlarmGovPlError("HTTP 503")
        return self.alerts

    async def details(self, identifier):
        self.calls.append(identifier)
        await asyncio.sleep(0)
        return {"identifier": identifier}


class SourceTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        timers.clear()
        self.hass = Hass()
        self.source = source.async_get_source(self.hass)
        self.client = self.source.client = Client()

    async def ask(self):
        return await asyncio.gather(
            *(self.source.alerts(t) for t in ("1261", "1219", "1217", "PL")),
            return_exceptions=True,
        )

    async def test_one_request_for_all_areas(self):
        result = await self.ask()
        self.assertEqual(self.client.calls, ["PL"])
        self.assertEqual([len(alerts) for alerts in result], [1, 1, 2, 2])
        self.hass.now += 30
        await self.ask()
        self.assertEqual(len(self.client.calls), 1)
        self.hass.now += 30
        await self.ask()
        self.assertEqual(len(self.client.calls), 2)

    async def test_error_is_shared_and_never_looks_like_no_alerts(self):
        await self.ask()
        self.client.error = True
        self.hass.now += 60
        for result in await self.ask():
            self.assertIsInstance(result, AlarmGovPlError)
        self.assertEqual(len(self.client.calls), 2)
        self.client.error = False
        self.hass.now += 60
        self.assertEqual(len((await self.ask())[3]), 2)

    async def test_full_list_asks_per_area(self):
        self.client.alerts = self.client.alerts * 100
        await self.ask()
        self.assertEqual(sorted(self.client.calls), ["1217", "1219", "1261", "PL"])

    async def test_full_list_and_old_commune_code(self):
        """Serwer pytamy o powiat, a gminę wybieramy sami, bo jej kod mógł się zmienić."""
        self.client.alerts = [
            {"identifier": str(n), "geocodes": [{"value": code}]}
            for n, code in enumerate(["3010053", "3010062"] * 100)
        ]
        found = await self.source.alerts("3010052")
        self.assertEqual(self.client.calls, ["PL", "3010"])
        self.assertEqual({a["geocodes"][0]["value"] for a in found}, {"3010053"})

    async def test_details_once(self):
        await asyncio.gather(*(self.source.details("a") for _ in range(4)))
        await self.source.details("a")
        self.assertEqual(self.client.calls, ["a"])

    async def test_timer(self):
        done = []

        async def good():
            done.append(1)

        async def bad():
            raise RuntimeError

        remove_bad = self.source.async_add_area(bad, 60)
        remove_good = self.source.async_add_area(good, 300)
        self.assertEqual([t[0] for t in timers], [60])
        action = timers.pop()[1]
        await action(None)
        self.assertEqual(done, [1])
        self.assertEqual([t[0] for t in timers], [60])
        remove_bad()
        self.assertEqual([t[0] for t in timers], [300])
        remove_good()
        self.assertEqual(timers, [])


class Answer:
    """Odpowiedź serwera podana w kawałkach."""

    status = 200
    headers = {}

    def __init__(self, chunks):
        self.chunks = chunks
        self.content = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def iter_chunked(self, _size):
        for chunk in self.chunks:
            yield chunk


class ClientTest(unittest.IsolatedAsyncioTestCase):
    async def test_answers(self):
        api = importlib.import_module("alarm_gov_pl.api")
        api.ClientTimeout = lambda **_: None

        async def ask(*chunks):
            session = types.SimpleNamespace(get=lambda *_, **__: Answer(chunks))
            return await api.AlarmGovPlClient(session).active()

        self.assertEqual(await ask(b'{"alerts"', b": []}"), [])
        for bad in ((b"<html>",), (b" " * 11_000_000,) * 2):
            with self.assertRaises(AlarmGovPlError):
                await ask(*bad)


if __name__ == "__main__":
    unittest.main()
