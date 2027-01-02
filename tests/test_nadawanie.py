"""Nadawanie przez kolejkę czatu i prosto, bez instalowania HA. Ten sam plik jest w obu integracjach."""

import asyncio
import base64
import importlib.util
from pathlib import Path
import sys
import types
import unittest

FILE = next(Path(__file__).parents[1].glob("custom_components/*/nadawanie.py"))


def stub(name, **items):
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(items)


registry = types.SimpleNamespace(entities={})
stub("homeassistant")
stub("homeassistant.core", CALLBACK_TYPE=object, Event=object, HomeAssistant=object, callback=lambda f: f)
stub("homeassistant.helpers")
stub("homeassistant.helpers.device_registry", async_get=lambda _: None, async_entries_for_config_entry=lambda *_: DEVICES)
stub(
    "homeassistant.helpers.entity_registry",
    async_get=lambda _: registry,
    async_entries_for_config_entry=lambda reg, entry: [i for i in reg.entities.values() if i.config_entry_id == entry],
)
stub("homeassistant.helpers.event", async_call_later=lambda hass, seconds, action: [hass.later.append((seconds, action)), lambda: None][1])
stub("homeassistant.helpers.start", async_at_started=lambda hass, action: [hass.later.append((0, action)), lambda: None][1])
for name in ("device_registry", "entity_registry"):
    setattr(sys.modules["homeassistant.helpers"], name, sys.modules[f"homeassistant.helpers.{name}"])
spec = importlib.util.spec_from_file_location("nadawanie", FILE)
nadawanie = sys.modules["nadawanie"] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nadawanie)
Place = nadawanie.Place
DEVICES = []
KINDS = {"p1": {"name": "P1", "place": "urgent"}}


class Hass:
    """Akcje i zdarzenia na niby."""

    def __init__(self):
        self.data, self.calls, self.later, self.actions, self.heard = {}, [], [], {}, {}
        self.services = types.SimpleNamespace(has_service=lambda *name: name in self.actions, async_call=self.call)
        self.bus = types.SimpleNamespace(async_listen=self.listen)
        self.states = types.SimpleNamespace(get=lambda name: self.found.get(name))
        self.config_entries = types.SimpleNamespace(async_entries=lambda domain: self.entries.get(domain, []))
        self.found, self.entries = {}, {}
        self.config = types.SimpleNamespace(components=set())

    def listen(self, name, action):
        self.heard.setdefault(name, []).append(action)
        return lambda: self.heard[name].remove(action)

    def fire(self, name, **data):
        for action in list(self.heard.get(name, [])):
            action(types.SimpleNamespace(data=data))

    async def call(self, domain, action, data, blocking=False, return_response=False):
        self.calls.append((domain, action, dict(data)))
        answer = self.actions[domain, action](data)
        return await answer if asyncio.iscoroutine(answer) else answer


class SenderTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.hass = Hass()
        self.sender = nadawanie.Sender(self.hass, "moja", "Moja", KINDS)
        registry.entities = {}
        nadawanie._ANSWER, nadawanie._RESULT = 0.2, 0.3

    def sent(self, domain):
        return [data for name, action, data in self.hass.calls if name == domain and action.startswith(("send", "broad"))]

    def chat(self, answer=None, **state):
        """Czat na niby. Stan wiadomości przychodzi chwilę po przyjęciu."""
        self.hass.actions["mesh_radio_chat", "register_messages"] = lambda _: {"allowed": ["moja:p1"]}

        def send(_data):
            if answer is not None:
                return answer
            tell = lambda **data: self.hass.fire("mesh_radio_chat_delivery", id="a1", **data)  # noqa: E731
            tell(state="sent")  # wolny węzeł nadaje, zanim przyjdzie odpowiedź
            asyncio.get_running_loop().call_later(0.01, lambda: [tell(state="repeated", count=3), tell(final=True, **state)])
            return {"id": "a1", "state": "sent"}

        self.hass.actions["mesh_radio_chat", "send_message"] = send

    def mesh(self, count=2, failed=""):
        """MeshCore na niby."""

        def send(data):
            base = {"entry_id": data["entry_id"]}
            if failed:
                self.hass.fire("meshcore_message_send_failed", **base, message_type="channel", channel_idx=data["channel_idx"], reason=failed)
                return
            self.hass.fire("meshcore_message_sent", **{**base, "entry_id": "inny"}, channel_idx=data["channel_idx"], message=data["message"], send_id="obcy")
            self.hass.fire("meshcore_message_sent", **base, channel_idx=data["channel_idx"], message=data["message"], send_id="n1")
            self.hass.fire("meshcore_delivery_update", **base, send_id="obcy", repeater_count=9)
            self.hass.fire("meshcore_delivery_update", **base, send_id="n1", repeater_count=1, progressive=True)
            self.hass.fire("meshcore_delivery_update", **base, send_id="n1", repeater_count=count)

        self.hass.actions["meshcore", "send_channel_message"] = send

    async def test_through_the_chat(self):
        self.chat(state="delivered")
        self.mesh()
        place = Place("meshcore", "Rodzina", number=1, entry="w", region="pl")
        [result] = await self.sender.async_send([place], "hej", "p1")
        self.assertEqual((result.sent, result.count, result.done, result.reason, result.queued), ("a1", 3, True, "", True))
        expected = {"message": "hej", "source": "moja", "kind": "p1", "network": "meshcore", "expires": 300, "channel": "Rodzina", "region": "pl"}
        self.assertEqual(self.sent("mesh_radio_chat"), [expected])
        self.assertEqual(self.sent("meshcore"), [])
        for person, expected in ((Place("meshcore", "Ala", True, key="abcdef"), "abcdef"), (Place("meshtastic", "Ala", True, key="urządzenie"), "Ala")):
            await self.sender.async_send([person], "hej", "p1")
            self.assertEqual(self.sent("mesh_radio_chat")[-1]["person"], expected)

    async def test_chat_says_no(self):
        """Limit i zakaz administratora obowiązują. Gdy czat nie zna kanału albo milczy, nadajemy sami."""
        self.mesh()
        place = Place("meshcore", "Rodzina", number=1, entry="w")
        for reason, direct in (("limit", False), ("not_open", False), ("no_channel", True), ("not_allowed", True)):
            self.hass.calls.clear()
            self.chat({"id": "x", "state": "failed", "reason": reason})
            [result] = await self.sender.async_send([place], "hej", "p1", 0)
            self.assertEqual((bool(self.sent("meshcore")), result.reason), (direct, "" if direct else reason), reason)

        async def silent(_data):
            await asyncio.sleep(5)

        self.hass.calls.clear()
        self.hass.actions["mesh_radio_chat", "send_message"] = silent
        [result] = await self.sender.async_send([place], "hej", "p1", 0)
        self.assertEqual((len(self.sent("meshcore")), result.count, result.queued), (1, 2, False))

    async def test_expired_in_the_queue(self):
        self.hass.actions["mesh_radio_chat", "register_messages"] = lambda _: {}

        def send(_data):
            asyncio.get_running_loop().call_later(
                0.01, lambda: self.hass.fire("mesh_radio_chat_delivery", id="a1", state="expired", final=True)
            )
            return {"id": "a1", "state": "waiting"}

        self.hass.actions["mesh_radio_chat", "send_message"] = send
        [result] = await self.sender.async_send([Place("meshcore", "Rodzina")], "hej", "p1")
        self.assertEqual((result.sent, result.reason, result.done), ("", "expired", True))

    async def test_straight_to_the_node(self):
        self.mesh()
        places = [Place("meshcore", name, number=n, entry="w", region=region) for name, n, region in (("A", 1, ""), ("B", 2, "pl"))]
        begin = asyncio.get_running_loop().time()
        results = await self.sender.async_send(places, "hej", "p1", 0.2)
        # Po kolei i z odstępem, a obcy węzeł niczego nie zmienia
        self.assertGreaterEqual(asyncio.get_running_loop().time() - begin, 0.2)
        self.assertEqual([(r.sent, r.count, r.done, r.reason) for r in results], [("n1", 2, True, "")] * 2)
        self.assertEqual(
            self.sent("meshcore"),
            [{"message": "hej", "entry_id": "w", "channel_idx": 1}, {"message": "hej", "entry_id": "w", "channel_idx": 2, "scope": "#pl"}],
        )
        self.assertTrue(all(not actions for actions in self.hass.heard.values()))
        self.mesh(failed="not_connected")
        [result] = await self.sender.async_send(places[:1], "hej", "p1", 0)
        self.assertEqual((result.sent, result.reason), ("", "not_connected"))
        # Akcji nie ma wcale
        self.hass.actions.clear()
        [result] = await self.sender.async_send(places[:1], "hej", "p1", 0)
        self.assertEqual(result.reason, "send_failed")

    async def test_meshcore_person(self):
        def send(data):
            self.hass.fire("meshcore_message_sent", entry_id="w", message_type="direct", message=data["message"], send_id="d1")
            self.hass.fire("meshcore_delivery_update", entry_id="w", send_id="d1", ack_received=True, progressive=False)

        self.hass.actions["meshcore", "send_message"] = send
        [result] = await self.sender.async_send([Place("meshcore", "Ala", True, key="abcdef", entry="w")], "hej", "p1")
        self.assertEqual((result.count, result.done), (1, True))
        self.assertEqual(self.sent("meshcore"), [{"message": "hej", "entry_id": "w", "pubkey_prefix": "abcdef"}])

    async def test_meshtastic(self):
        """Akcja Meshtastic zgłasza błąd także wtedy, gdy radio nadało, a nikt nie powtórzył."""
        item = types.SimpleNamespace(entity_id="meshtastic.dom", unique_id="m_channel_12_3", config_entry_id="m")
        registry.entities = {"a": item}
        self.hass.found["meshtastic.dom"] = types.SimpleNamespace(attributes={"index": 3})
        place, silent, broken = Place("meshtastic", "Dom", number=3, entry="m"), [False], [False]

        def send(data):
            if broken[0]:
                raise RuntimeError("brak")
            self.hass.fire("meshtastic_api_text_message_out", message_id=7, data={"message": data["message"]})
            if silent[0]:
                raise RuntimeError("TIMEOUT")

        self.hass.actions["meshtastic", "broadcast_channel_message"] = send
        for quiet, bad, expected in ((False, False, ("7", 1, "")), (True, False, ("7", 0, "")), (False, True, ("", 0, "send_failed"))):
            silent[0], broken[0] = quiet, bad
            [result] = await self.sender.async_send([place], "hej", "p1", 0)
            self.assertEqual((result.sent, result.count, result.reason), expected)
        self.assertEqual(self.sent("meshtastic")[0], {"message": "hej", "ack": True, "channel": "meshtastic.dom"})
        [result] = await self.sender.async_send([Place("meshtastic", "Brak", number=9, entry="m")], "hej", "p1", 0)
        self.assertEqual(result.reason, "send_failed")

    async def test_introduces_itself_again(self):
        """Czat może wstać później niż ta integracja."""
        close = self.sender.async_start()
        _, started = self.hass.later.pop()
        await started(self.hass)
        self.assertEqual(self.hass.later, [])  # bez czatu nie ma na co czekać

        def asleep(_data):
            raise RuntimeError("czat nie jest uruchomiony")

        self.hass.actions["mesh_radio_chat", "register_messages"] = asleep
        self.hass.fire("service_registered", domain="mesh_radio_chat", service="register_messages")
        for expected in (10, 30):
            seconds, again = self.hass.later.pop()
            self.assertEqual(seconds, expected)
            if expected == 30:
                self.chat()
            await again(None)
        self.assertEqual(self.hass.later, [])
        self.assertEqual(self.hass.calls[-1], ("mesh_radio_chat", "register_messages", {"source": "moja", "name": "Moja", "kinds": KINDS}))
        close()
        self.assertTrue(all(not actions for actions in self.hass.heard.values()))

    async def test_channel_moved_on_the_node(self):
        """Ktoś zmienił kanały w aplikacji: nadajemy pod właściwym numerem albo wcale."""
        self.mesh()
        slots = ["Public", "Rodzina", "#test"]
        command = lambda data: {"channel_name": slots[i]} if (i := int(data["command"].split()[1])) < len(slots) else {"error": "x"}  # noqa: E731
        self.hass.actions["meshcore", "execute_command"] = command
        place = Place("meshcore", "Rodzina", number=1, entry="w")
        send = lambda: self.sender.async_send([place], "hej", "p1", gap=0)  # noqa: E731
        self.assertTrue((await send())[0].sent)
        slots[1], slots[2] = "#test", "Rodzina"
        self.assertTrue((await send())[0].sent)
        self.assertEqual([data["channel_idx"] for data in self.sent("meshcore")], [1, 2])
        slots[2] = ""
        self.assertEqual((await send())[0].reason, "no_channel")
        # Węzeł nie odpowiada na pytanie: jak dotąd
        self.hass.actions["meshcore", "execute_command"] = lambda _data: {"error": "no_response"}
        self.assertTrue((await send())[0].sent)
        self.assertEqual([data["channel_idx"] for data in self.sent("meshcore")], [1, 2, 1])

    async def test_state_for_the_page(self):
        self.assertEqual(await self.sender.async_state(), {"state": "none", "since": None})
        entry = types.SimpleNamespace(disabled_by=None)
        self.hass.entries["mesh_radio_chat"] = [entry]
        # Wyłączony albo jeszcze niewczytany: chwila, od której nie odpowiada, się nie przesuwa
        first = await self.sender.async_state()
        self.assertEqual((first["state"], first["since"] > 0), ("silent", True))
        self.sender._deaf = 5.0
        self.assertEqual(await self.sender.async_state(), {"state": "silent", "since": 5})
        # Wczytany, ale bez akcji kolejki: starsza wersja, a nie awaria
        self.hass.config.components.add("mesh_radio_chat")
        self.assertEqual(await self.sender.async_state(), {"state": "old", "since": None})
        self.chat()
        self.assertEqual(await self.sender.async_state(), {"state": "ok", "since": None})
        self.assertIsNone(self.sender._deaf)
        entry.disabled_by = "user"
        self.assertEqual((await self.sender.async_state())["state"], "none")

    async def test_channels_to_choose(self):
        own = base64.b64encode(b"k" * 32).decode()
        rows = [
            {"index": 0, "role": "PRIMARY", "settings": {"psk": "AQ=="}},
            {"index": 1, "role": "SECONDARY", "settings": {"name": "Dom", "psk": own}},
            {"index": 2, "role": "SECONDARY", "settings": {"name": "Gosc"}},
            {"index": 3, "role": "DISABLED", "settings": {}},
        ]

        async def channels():
            return rows

        async def names():
            return {0: "LongFast"}

        client = types.SimpleNamespace(async_get_channels=channels, async_get_channel_ids=names)
        good = types.SimpleNamespace(entry_id="m", runtime_data=types.SimpleNamespace(client=client))
        self.hass.entries = {"meshtastic": [good, types.SimpleNamespace(entry_id="zły")]}
        found = await nadawanie.async_meshtastic_channels(self.hass)
        self.assertEqual([(p.number, p.name, p.open) for p in found], [(0, "LongFast", True), (1, "Dom", False), (2, "Gosc", True)])
        item = types.SimpleNamespace(platform="meshcore", entity_id="select.k", unique_id="x_channel_select", config_entry_id="w")
        registry.entities = {"a": item}
        self.hass.found["select.k"] = types.SimpleNamespace(attributes={"options": ["Public (0)", "Dom (2) (5)", "(unused) (7)", "No channels"]})
        found = nadawanie.meshcore_channels(self.hass)
        self.assertEqual([(p.number, p.name, p.open, p.entry) for p in found], [(0, "Public", True, "w"), (5, "Dom (2)", False, "w")])


if __name__ == "__main__":
    unittest.main()
