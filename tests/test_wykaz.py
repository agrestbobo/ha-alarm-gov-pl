"""Obszary, których nie ma już w wykazie. Bez instalowania HA."""

import asyncio
from datetime import datetime, timedelta, timezone
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1] / "custom_components/alarm_gov_pl"
SAVED = {}


def stub(name, **items):
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(items)


class Store:
    def __init__(self, _hass, _version, key):
        self.key = key

    async def async_load(self):
        return SAVED.get(self.key)

    async def async_save(self, data):
        SAVED[self.key] = data


class People:
    def __init__(self):
        self.sent, self.moved = [], []

    async def async_send(self, person, title, message, **more):
        self.sent.append((person, message))
        return True

    async def async_replace_area(self, old, new):
        self.moved.append((old, new))


PEOPLE = People()


async def get_people(_hass):
    return PEOPLE


def same(*_args, **_more):
    return lambda function: function


LOADED = "loaded"
stub("homeassistant")
stub("homeassistant.components")
stub(
    "homeassistant.components.websocket_api",
    websocket_command=same,
    require_admin=lambda f: f,
    async_response=lambda f: f,
    ActiveConnection=object,
)
sys.modules["homeassistant.components"].websocket_api = sys.modules[
    "homeassistant.components.websocket_api"
]
stub(
    "homeassistant.config_entries",
    ConfigEntry=object,
    ConfigEntryState=types.SimpleNamespace(LOADED=LOADED),
)
stub("homeassistant.core", HomeAssistant=object, CALLBACK_TYPE=object, callback=same())
stub("homeassistant.helpers")
stub(
    "homeassistant.helpers.event", async_track_time_interval=None, async_call_later=None
)
stub("homeassistant.helpers.start", async_at_started=None)
stub("homeassistant.helpers.storage", Store=Store)
stub("homeassistant.util")
sys.modules["homeassistant.util"].dt = types.SimpleNamespace(
    parse_datetime=lambda text: datetime.fromisoformat(text) if text else None
)
stub("voluptuous", Required=lambda name: name)
stub("aiohttp", ClientError=OSError, ClientSession=object, ClientTimeout=object)
stub("alarm_gov_pl")
sys.modules["alarm_gov_pl"].__path__ = [str(ROOT)]
stub("alarm_gov_pl.osoby", async_get_people=get_people)
stub("alarm_gov_pl.source", async_get_source=lambda hass: hass.source)
wykaz = importlib.import_module("alarm_gov_pl.wykaz")
AlarmGovPlError = importlib.import_module("alarm_gov_pl.api").AlarmGovPlError
NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)


class Client:
    def __init__(self):
        self.down = False
        self.lists = {
            "": {"30": "WIELKOPOLSKIE", "04": "KUJAWSKO-POMORSKIE"},
            "30": {"3010": "POWIAT KONIŃSKI", "3021": "POWIAT POZNAŃSKI"},
            "3010": {
                "3010053": "GMINA KAZIMIERZ BISKUPI",
                "3010062": "GMINA KLECZEW",
            },
        }

    async def _get(self, key):
        if self.down or key not in self.lists:
            raise AlarmGovPlError("brak odpowiedzi")
        return self.lists[key]

    async def voivodeships(self):
        return await self._get("")

    async def counties(self, code):
        return await self._get(code)

    async def communes(self, code):
        return await self._get(code)


class Entry:
    disabled_by, state = None, LOADED

    def __init__(self, teryt, name):
        self.entry_id = self.title = name
        self.data = {"teryt": teryt, "obszar": name}
        self.refreshed = 0
        self.runtime_data = types.SimpleNamespace(async_refresh=self.refresh)

    async def refresh(self):
        self.refreshed += 1


class Hass:
    def __init__(self, *entries, rows=()):
        self.source = types.SimpleNamespace(client=Client())
        self.config_entries = types.SimpleNamespace(
            async_entries=lambda _domain: list(entries), async_update_entry=self.update
        )
        rule = types.SimpleNamespace(
            entity_id="automation.radio",
            unique_id="7",
            name="Radio",
            referenced_blueprint="agrestbobo/meshcore.yaml",
            raw_config={"variables": {"pary": [{"obszar": row} for row in rows]}},
        )
        self.data = {"automation": types.SimpleNamespace(entities=[rule])}
        person = types.SimpleNamespace(
            entity_id="person.a", attributes={"user_id": "admin"}
        )
        guest = types.SimpleNamespace(
            entity_id="person.b", attributes={"user_id": "gosc"}
        )
        self.states = types.SimpleNamespace(async_all=lambda _: [person, guest])

        async def user(name):
            return types.SimpleNamespace(is_admin=name == "admin")

        self.auth = types.SimpleNamespace(async_get_user=user)

    def update(self, entry, data, unique_id, title):
        entry.data, entry.title = data, title

    def async_create_task(self, coro):
        return asyncio.ensure_future(coro)


class RegisterTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        SAVED.clear()
        PEOPLE.__init__()

    async def start(self, *entries, rows=()):
        self.hass = Hass(*entries, rows=rows)
        self.register = wykaz.Register(self.hass)
        await self.register.async_load()
        return self.register

    async def test_all_is_well(self):
        register = await self.start(
            Entry("PL", "cała Polska"),
            Entry("30", "wielkopolskie"),
            Entry("3064", "Poznań"),
            Entry("3021", "powiat poznański"),
            Entry("3010062", "Kleczew (gmina wiejska)"),
            rows=["Poznań (3064)", "cała Polska (PL)", "3010062"],
        )
        await register.async_check(NOW)
        self.assertEqual((register._missing, register._changed), ({}, {}))
        self.assertEqual(register._next, NOW + timedelta(days=7))
        self.assertEqual(PEOPLE.sent, [])

    async def test_missing_needs_two_checks_and_tells_once(self):
        area = Entry("3010092", "Dawna (gmina wiejska)")
        register = await self.start(area, rows=["powiat dawny (3099)"])
        await register.async_check(NOW)
        self.assertIsNone(register.notice("3010092"))
        self.assertEqual(register._next, NOW + timedelta(days=1))
        # Restart w środku niczego nie gubi
        register = wykaz.Register(self.hass)
        await register.async_load()
        await register.async_tick(NOW + timedelta(hours=6))
        self.assertIsNone(register.notice("3010092"))
        await register.async_tick(NOW + timedelta(days=1))
        await asyncio.sleep(0)
        self.assertEqual(register.wider("3010092"), ["3010", "powiat koniński"])
        self.assertEqual(register.wider("3099"), ["30", "wielkopolskie"])
        self.assertEqual(area.refreshed, 1)
        self.assertEqual([person for person, _ in PEOPLE.sent], ["person.a"])
        self.assertIn("powiat koniński", PEOPLE.sent[0][1])
        self.assertIn("powiat dawny (3099): w automatyzacji", PEOPLE.sent[0][1])
        await register.async_tick(NOW + timedelta(days=9))
        self.assertEqual(len(PEOPLE.sent), 1)
        # Wróciło do wykazu
        self.hass.source.client.lists["3010"]["3010092"] = "GMINA DAWNA"
        await register.async_tick(NOW + timedelta(days=17))
        self.assertIsNone(register.wider("3010092"))

    async def test_server_error_changes_nothing(self):
        register = await self.start(Entry("3010092", "Dawna (gmina wiejska)"))
        await register.async_check(NOW)
        self.hass.source.client.down = True
        await register.async_check(NOW + timedelta(days=1))
        self.assertIsNone(register.wider("3010092"))
        self.assertEqual(register._missing["3010092"]["razy"], 1)

    async def test_village_becomes_a_town(self):
        area = Entry("3010052", "Kazimierz Biskupi (gmina wiejska)")
        register = await self.start(area)
        await register.async_check(NOW)
        new = "Kazimierz Biskupi (gmina miejsko-wiejska)"
        self.assertEqual(
            register.notice("3010052"),
            {"brak": False, "kod": "3010053", "nazwa": new},
        )
        self.assertIsNone(register.wider("3010052"))
        self.assertEqual(PEOPLE.sent, [])
        self.assertFalse(await register.async_replace(area, "3010062"))
        self.assertTrue(await register.async_replace(area, "3010053"))
        self.assertEqual(area.data, {"teryt": "3010053", "obszar": new})
        self.assertEqual(area.title, new)
        self.assertEqual(PEOPLE.moved, [("3010052", "3010053")])

    async def test_new_name_with_the_same_code(self):
        register = await self.start(Entry("3010062", "Stara (gmina wiejska)"))
        await register.async_check(NOW)
        self.assertEqual(register.notice("3010062")["nazwa"], "Kleczew (gmina wiejska)")

    async def test_choices_instead_of_a_missing_area(self):
        area = Entry("3010092", "Dawna (gmina wiejska)")
        area.title = "Rodzice"
        register = await self.start(area, Entry("3010062", "Kleczew (gmina wiejska)"))
        self.assertEqual(await register.async_choices(area), [])
        for day in (0, 1):
            await register.async_check(NOW + timedelta(days=day))
        choices = await register.async_choices(area)
        self.assertEqual([item["teryt"] for item in choices], ["3010", "3010053"])
        self.assertTrue(await register.async_replace(area, "3010"))
        self.assertEqual(area.data["obszar"], "powiat koniński")
        self.assertEqual(area.title, "Rodzice")  # własna nazwa zostaje


if __name__ == "__main__":
    unittest.main()
