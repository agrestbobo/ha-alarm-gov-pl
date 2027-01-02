"""Schemat „Alarm w domu” w prawdziwym Home Assistancie. Światła i głośniki są na niby."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_mock_service,
)

# Wczytane przed startem, inaczej Home Assistant weźmie pusty pakiet z biblioteki testowej
import custom_components.alarm_gov_pl  # noqa: F401
from custom_components.alarm_gov_pl.api import AlarmGovPlNotFound
from custom_components.alarm_gov_pl.source import async_get_source
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

ROOT = Path(__file__).parents[2]
STEP = 0.5


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


def warning(name, level="P1", **more):
    now = datetime.now(UTC)
    return {
        "identifier": name,
        "msgType": "Alert",
        "capStatus": "Actual",
        "state": "Published",
        "priority": level,
        "headline": f"Ostrzeżenie {name}",
        "areaDesc": "Poznań",
        "geocodes": [{"value": "3064"}],
        "sentAt": now.isoformat(),
        "expiresAt": (now + timedelta(hours=1)).isoformat(),
    } | more


class Server:
    """alarm.gov.pl na niby: lista trwających nie zawiera odwołań, pełna lista tak."""

    def __init__(self):
        self.all = {}

    def publish(self, alerts):
        for alert in alerts:
            self.all[alert["identifier"]] = alert
            for old in str(alert.get("references", "")).split():
                state = "Cancelled" if alert["msgType"] == "Cancel" else "Updated"
                name = old.split(",")[1]
                if name in self.all:
                    self.all[name] = self.all[name] | {"state": state}

    async def active(self, _teryt="PL"):
        return [
            alert
            for alert in self.all.values()
            if alert["msgType"] != "Cancel" and alert["state"] == "Published"
        ]

    async def recent(self, _teryt):
        # Tak jak na serwerze: wskazanie poprzednika jest tylko w pełnej treści
        return [
            {k: v for k, v in alert.items() if k != "references"}
            for alert in self.all.values()
        ]

    async def voivodeships(self):
        return {"30": "WIELKOPOLSKIE"}

    async def counties(self, _region):
        return {}  # Poznań jest miastem na prawach powiatu

    async def details(self, identifier):
        if identifier not in self.all:
            raise AlarmGovPlNotFound(identifier)
        return self.all[identifier]


@pytest.fixture
async def house(hass, tmp_path, request):
    """Dom z alarmem. Zwraca funkcję zmieniającą listę ostrzeżeń i zapis tego, co zadziałało."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    text = (ROOT / "blueprints/automation/alarm_gov_pl/dom.yaml").read_text("utf-8")
    more = getattr(request, "param", {})
    if more and "zasady" not in more:  # z głosem: wszystko kilka razy szybciej, żeby nie czekać
        for old, new in (
            ("{{ 12 if plik", "{{ 2 if plik"),
            ("(alert.voice_pause | default(3))", "1"),
        ):
            assert old in text
            text = text.replace(old, new)
    (target / "dom.yaml").write_text(text, "utf-8")
    assert await async_setup_component(hass, "http", {})
    source, server = async_get_source(hass), Server()
    source.client = server
    entry = MockConfigEntry(
        domain="alarm_gov_pl",
        title="Poznań",
        data={"obszar": "Poznań", "teryt": "3064"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    event = next(iter(hass.states.async_entity_ids("event")))
    hass.states.async_set("light.salon", "on")
    hass.states.async_set("light.blat", "on")
    hass.states.async_set("media_player.salon", "idle", {"volume_level": 0.3})
    calls = {
        name: async_mock_service(hass, *name.split("."))
        for name in (
            "light.turn_on",
            "light.turn_off",
            "media_player.play_media",
            "media_player.volume_set",
            "media_player.media_stop",
            "scene.create",
            "scene.turn_on",
        )
    }
    inputs = {
        "obszary": [event],
        "poziomy": ["P1", "P2"],
        "czas": 5,
        "tempo": STEP,
        "glosniki": ["media_player.salon"],
        "swiatla": ["light.salon", "light.blat"],
        "po_alarmie": "przywroc",
        "proby": True,
    } | more
    if more.get("zasady"):
        # Nowe zasady: obszar z przełącznikami, pole „Obszary” puste
        switches = {"powiat": True, "wojewodztwo": False, "kraj": True}
        inputs |= {"obszary": [], "zasady": [{"obszar": event, **switches}]}
    rule = {
        "id": "alarm",
        "alias": "Alarm",
        "use_blueprint": {"path": "agrestbobo/dom.yaml", "input": inputs},
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    await hass.async_block_till_done()

    async def report(*alerts):
        server.publish(alerts)
        source._at = None
        source._fresh.clear()
        await entry.runtime_data.async_refresh()
        await asyncio.sleep(STEP * 3)

    yield report, calls
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )
    boards = hass.data["alarm_gov_pl_plansza"]
    for name in list(boards._shown):
        boards.async_hide(name)


def running(hass):
    return hass.states.get("automation.alarm").attributes["current"] == 1


async def ack(hass, name):
    await hass.services.async_call(
        "alarm_gov_pl",
        "potwierdz",
        {"identyfikator": name, "kto": "test"},
        blocking=True,
    )
    await asyncio.sleep(STEP * 3)


def sirens(calls):
    return len(calls["media_player.play_media"])


def colors(calls):
    return [
        tuple(call.data["rgb_color"])
        for call in calls["light.turn_on"]
        if "rgb_color" in call.data
    ]


async def test_alarm_until_acknowledged(hass, house):
    report, calls = house
    await report(warning("a"))
    assert running(hass)
    assert (sirens(calls), len(set(colors(calls)))) == (1, 1)
    await ack(hass, "a")
    assert not running(hass)
    assert len(calls["media_player.media_stop"]) == 1
    assert calls["media_player.volume_set"][-1].data["volume_level"] == 0.3
    assert len(calls["scene.create"]) == len(calls["scene.turn_on"]) == 1


@pytest.mark.parametrize("house", [{"zasady": True}], indirect=True)
async def test_new_rules(hass, house):
    """Poznań bez województwa: cała Wielkopolska milczy, samo miasto i cały kraj wyją."""
    report, calls = house
    await report(warning("WLKP", geocodes=[{"value": "30"}]))
    assert not running(hass)
    assert sirens(calls) == 0
    await report(warning("MIASTO"))
    assert running(hass)
    assert sirens(calls) == 1
    # Ważniejsze, ale nie dla nas, nie przejmuje trwającego alarmu
    await report(warning("WLKP2", geocodes=[{"value": "30"}]))
    assert sirens(calls) == 1
    await ack(hass, "MIASTO")
    assert not running(hass)
    await report(warning("KRAJ", geocodes=[{"value": "PL"}]))
    assert running(hass)
    await ack(hass, "KRAJ")


async def test_siren_after_sample_board(hass, house):
    """Próbna plansza pokazana wcześniej nie może przerwać prawdziwego alarmu."""
    report, calls = house
    await hass.services.async_call(
        "alarm_gov_pl", "pokaz_plansze", {"minuty": 1}, blocking=True
    )
    await report(warning("a"))
    assert running(hass)
    assert sirens(calls) >= 1
    assert colors(calls)
    await ack(hass, "a")
    assert not running(hass)


async def test_siren_despite_our_own_error(hass, house, monkeypatch, caplog):
    """Błąd w integracji nie ucisza syreny, a „Wycisz” dalej działa."""
    report, calls = house

    def broken(*_args):
        raise KeyError("nieznane pole")

    monkeypatch.setattr(hass.data["alarm_gov_pl_plansza"], "async_next", broken)
    await report(warning("a"))
    assert running(hass)
    assert sirens(calls) >= 1
    assert "Nie wiadomo, co dalej z alarmem w domu" in caplog.text
    await ack(hass, "a")
    assert not running(hass)
    caplog.clear()


async def test_siren_without_an_answer(hass, house):
    """Usługa odmawia: schemat gra dalej, do końca ustawionego czasu."""
    report, calls = house

    async def refuse(_call):
        raise HomeAssistantError("nie teraz")

    hass.services.async_register(
        "alarm_gov_pl",
        "stan_alarmu",
        refuse,
        supports_response=SupportsResponse.ONLY,
    )
    await report(warning("a"))
    assert running(hass)
    assert sirens(calls) >= 1
    assert colors(calls)


async def test_more_urgent_takes_over(hass, house):
    report, calls = house
    first = warning("a", "P2")
    await report(first)
    await report(first, warning("b"))
    assert running(hass)
    assert (sirens(calls), len(set(colors(calls)))) == (2, 2)
    # Potwierdzenie starego nie ucisza nowego
    await ack(hass, "a")
    assert running(hass)
    await ack(hass, "b")
    assert not running(hass)
    # Światła i głośność wracają do stanu sprzed pierwszego alarmu
    assert len(calls["scene.create"]) == len(calls["scene.turn_on"]) == 1
    assert calls["media_player.volume_set"][-1].data["volume_level"] == 0.3


async def test_two_at_once_and_less_urgent(hass, house):
    report, calls = house
    both = [warning("a"), warning("b")]
    await report(*both)
    assert sirens(calls) == 1  # przyszły razem, więc od razu alarmuje nowsze
    await report(*both, warning("c", "P2"))
    assert sirens(calls) == 1
    await ack(hass, "b")
    assert not running(hass)


async def test_new_time_after_taking_over(hass, house):
    report, _calls = house
    first = warning("a")
    await report(first)
    await asyncio.sleep(2)
    await report(first, warning("b"))
    await asyncio.sleep(2)
    assert running(hass)  # od pierwszego minęły już ponad 5 sekund
    await asyncio.sleep(3)
    assert not running(hass)


async def test_changed_text_and_cancel(hass, house):
    report, calls = house
    await report(warning("a", "P2"))
    changed = warning("b", "P2", msgType="Update", references="x,a,y")
    await report(changed)
    assert running(hass)
    assert sirens(calls) == 1  # syrena leci dalej, a nie od nowa
    worse = warning("c", "P1", msgType="Update", references="x,b,y")
    await report(worse)
    assert sirens(calls) == 2
    await report(worse, warning("d", "P1", msgType="Cancel", references="x,c,y"))
    assert not running(hass)


async def test_real_run_with_cancel(hass, house):
    """Przebieg z 26.12.2026: wydanie, zmiana i odwołanie spoza listy trwających."""
    report, _calls = house
    found = []
    hass.bus.async_listen("alarm_gov_pl_alert", lambda event: found.append(event.data))
    await report(warning("a"))
    await report(warning("b", msgType="Update", references="x,a,y"))
    assert running(hass)
    end = warning("c", "P4", msgType="Cancel", references="x,b,y")
    await report(end)
    assert not running(hass)
    await report()
    assert [(e["type"], e["original_identifier"]) for e in found] == [
        ("new", None),
        ("updated", "a"),
        ("cancelled", "b"),
    ]
    assert found[-1]["priority"] == "P1"
    assert found[-1]["original_headline"] == "Ostrzeżenie b"
    assert found[-1]["still_priority"] is None
    # Nowy alarm, a zaraz po nim odwołanie starszego dla tego samego miejsca
    await report(warning("d", "P2"))
    await report(warning("e"))
    await report(warning("f", "P4", msgType="Cancel", references="x,d,y"))
    assert (found[-1]["type"], found[-1]["still_priority"]) == ("cancelled", "P1")
    assert found[-1]["still_headline"] == "Ostrzeżenie e"
    assert running(hass)
    await report(warning("g", "P4", msgType="Cancel", references="x,e,y"))
    assert found[-1]["still_priority"] is None
    assert not running(hass)
    del found[3:]
    state = hass.states.get(next(iter(hass.states.async_entity_ids("event"))))
    assert state.attributes["event_type"] == "cancelled"


async def test_trial_warning(hass, house):
    _report, calls = house
    data = {"poziom": "P2", "naglowek": "raz"}
    await hass.services.async_call("alarm_gov_pl", "wyslij_probne", data, blocking=True)
    await asyncio.sleep(STEP * 3)
    data = {"poziom": "P1", "naglowek": "dwa"}
    await hass.services.async_call("alarm_gov_pl", "wyslij_probne", data, blocking=True)
    await asyncio.sleep(STEP * 3)
    assert sirens(calls) == 2
    assert running(hass)


async def test_bulbs_keep_their_own_light(hass, house):
    """Zgaszona żarówka po alarmie ma zapalać się w swoim kolorze, a nie na czerwono."""
    report, _calls = house
    memory = {
        "light.salon": {"color_mode": "color_temp", "color_temp_kelvin": 4700},
        "light.blat": {"color_mode": "hs", "hs_color": (30.0, 50.0)},
    }
    for bulb in memory.values():
        bulb["brightness"] = 200
    before = {name: dict(bulb) for name, bulb in memory.items()}

    async def turn_on(call):
        data = {k: v for k, v in call.data.items() if k != "entity_id"}
        names = call.data["entity_id"]
        for name in [names] if isinstance(names, str) else names:
            bulb = memory[name]
            if "brightness_pct" in data:
                bulb["brightness"] = round(data["brightness_pct"] * 2.55)
            if "brightness" in data:
                bulb["brightness"] = data["brightness"]
            for mode, key in (
                ("rgb", "rgb_color"),
                ("hs", "hs_color"),
                ("color_temp", "color_temp_kelvin"),
            ):
                if key in data:
                    level = bulb["brightness"]
                    bulb.clear()
                    value = data[key]
                    value = tuple(value) if isinstance(value, list) else value
                    bulb |= {"color_mode": mode, key: value, "brightness": level}
            hass.states.async_set(name, "on", dict(bulb))

    async def scene_off(_call):
        for name in memory:
            hass.states.async_set(name, "off")

    await scene_off(None)
    hass.services.async_register("light", "turn_on", turn_on)
    hass.services.async_register("scene", "turn_on", scene_off)
    await report(warning("a"))
    await asyncio.sleep(1.5)
    assert memory["light.salon"]["color_mode"] == "rgb"
    await ack(hass, "a")
    await asyncio.sleep(1.5)
    assert not running(hass)
    assert memory["light.salon"] == before["light.salon"]
    assert memory["light.blat"] == before["light.blat"]
    assert hass.states.get("light.salon").state == "off"


async def test_settings_before_update(hass, hass_ws_client, hass_storage, house):
    """Pierwsze uruchomienie nowej wersji zachowuje ustawienia, a przywrócenie da się cofnąć."""
    from custom_components.alarm_gov_pl.kopie import Copies
    from custom_components.alarm_gov_pl.panel import COPIES, async_current_settings

    client = await hass_ws_client(hass)

    async def ask(command, **data):
        await client.send_json_auto_id({"type": f"alarm_gov_pl/{command}", **data})
        return (await client.receive_json())["result"]

    async def version(name):
        hass_storage["alarm_gov_pl.kopie"]["data"]["wersja"] = name
        hass.data[COPIES] = Copies(hass)
        await hass.data[COPIES].async_start(await async_current_settings(hass))

    assert len(await ask("copies")) == 1
    await version("0.1.0")
    assert "version" in str(await ask("version"))
    usage = await ask("usage")
    assert usage["files"] > 500000
    assert (usage["areas"], usage["failed"]) == (1, 0)
    assert usage["work"] > 0
    assert usage["good"]
    await ask("set_colors", colors={"P1": "#123456"})
    entry = hass.config_entries.async_entries("alarm_gov_pl")[0]
    hass.config_entries.async_update_entry(entry, options={"panel": True})
    copies = await ask("copies")
    assert [item["version"] for item in copies] == ["0.1.0", ""]
    copies = await ask("restore", at=copies[0]["at"])
    await hass.async_block_till_done()
    assert (await ask("colors"))["P1"] == "#e53935"
    assert entry.options == {}
    assert len(copies) == 2
    await ask("restore", at=copies[0]["at"])
    await hass.async_block_till_done()
    assert (await ask("colors"))["P1"] == "#123456"
    assert entry.options == {"panel": True}


async def test_drill_finds_missing_devices(hass, house):
    """Próba miesięczna zna głośniki i światła wybrane w alarmie w domu."""
    household = hass.data["alarm_gov_pl_domownicy"]
    assert household._devices() == []
    hass.states.async_set(
        "media_player.salon", "unavailable", {"friendly_name": "Głośnik w salonie"}
    )
    hass.states.async_remove("light.blat")
    assert sorted(household._devices()) == ["Głośnik w salonie", "light.blat"]


async def test_drill_skips_names_of_actions(hass, house, monkeypatch):
    """Własne działania w schemacie zawierają też nazwy akcji, a to nie są urządzenia."""
    household = hass.data["alarm_gov_pl_domownicy"]
    hass.services.async_register("light", "turn_on", lambda call: None)
    found = {"light.turn_on", "light.nie_ma"}
    monkeypatch.setattr("custom_components.alarm_gov_pl.domownicy._found", lambda _value: found)
    assert household._devices() == ["light.nie_ma"]


@pytest.mark.parametrize(
    "house", [{"glos": ["tts.mowa"], "powtorzenia": 1}], indirect=True
)
async def test_reading_in_turn(hass, house):
    """Sygnał, cała treść, przerwa i od nowa. Tak samo pilne czeka na swoją kolej."""
    report, calls = house
    spoken = async_mock_service(hass, "tts", "speak")

    def said():
        return [call.data["message"] for call in spoken]

    first = warning("a", instruction="Idź do schronu.")
    second = warning("b", instruction="Zejdź do piwnicy.")
    text = "Ostrzeżenie {}. Poznań. {}"
    one = text.format("a", "Idź do schronu.")
    two = text.format("b", "Zejdź do piwnicy.")
    await report(first)
    assert (sirens(calls), said()) == (1, [])
    await report(first, second)
    assert (sirens(calls), said()) == (1, [one])
    # Jeden raz trwa 2 + ok. 5 + 1 sekund
    await asyncio.sleep(8.5)
    assert (sirens(calls), said()) == (2, [one, two])
    await asyncio.sleep(8)
    assert said() == [one, two, two]
    await asyncio.sleep(7)
    assert not running(hass)
    assert len(spoken) == 3


@pytest.mark.parametrize("house", [{"glos": ["tts.mowa"]}], indirect=True)
async def test_change_is_read_from_the_start(hass, house):
    report, calls = house
    spoken = async_mock_service(hass, "tts", "speak")
    await report(warning("a", instruction="Idź."))
    await asyncio.sleep(1.5)
    await report(
        warning("b", instruction="Wróć.", msgType="Update", references="x,a,y")
    )
    assert sirens(calls) == 2
    await asyncio.sleep(1.5)
    last = "Zmiana ostrzeżenia. Ostrzeżenie b. Poznań. Wróć."
    assert spoken[-1].data["message"] == last
    await ack(hass, "b")
    assert not running(hass)


@pytest.mark.parametrize("house", [{"glos": ["tts.mowa"]}], indirect=True)
async def test_reading_pace(hass, hass_ws_client, house):
    """Pomiar w karcie ustawia jedno tempo, a prawdziwe ostrzeżenie przerywa próbę."""
    report, calls = house
    spoken = async_mock_service(hass, "tts", "speak")
    sent = async_mock_service(hass, "notify", "mobile_app_telefon")
    for name, maker in (("Telefon", "samsung"), ("iPhone", "Apple")):
        data = {"device_name": name, "manufacturer": maker}
        MockConfigEntry(domain="mobile_app", title=name, data=data).add_to_hass(hass)
    async_mock_service(hass, "notify", "mobile_app_iphone")
    client = await hass_ws_client(hass)

    async def ask(**data):
        await client.send_json_auto_id({"type": "alarm_gov_pl/pace", **data})
        answer = await client.receive_json()
        return answer.get("result") or answer["error"]["message"]

    first = await ask()
    assert [row["id"] for row in first["voices"]] == ["mobile_app_telefon", "dom"]
    assert (first["speed"], first["pause"]) == (10, 2)
    changed = await ask(action="set", pause=5)
    assert (changed["speed"], changed["pause"]) == (10, 5)

    trial = await ask(action="try", voice="mobile_app_telefon")
    text = sent[-1].data["data"]["tts_text"]
    assert text.startswith("Próba. Nie ma zagrożenia. Silny wiatr. Kraków")
    assert trial["characters"] == len(text)
    assert "media_stream" not in sent[-1].data["data"]
    done = await ask(
        action="measure",
        voice="mobile_app_telefon",
        characters=len(text),
        seconds=len(text) / 15,
    )
    assert (done["speed"], done["measured"]) == (14.2, {"mobile_app_telefon": 15})
    assert sent[-1].data["message"] == "command_stop_tts"
    done = await ask(action="measure", voice="dom", characters=120, seconds=10)
    assert done["speed"] == 11.4  # głośniki czytają wolniej
    assert "nie zgadza" in await ask(
        action="measure", voice="dom", characters=900, seconds=2
    )
    assert "Nie widzę" in await ask(action="try", voice="mobile_app_iphone")

    seen = await ask(action="preview", mode="own", own="Hej. {tytuł}, do {do kiedy}")
    assert seen["preview"] == "Hej. Silny wiatr, do dziś, 23:00"
    assert seen["mode"] == "full"  # podgląd niczego nie zapisuje
    await ask(action="set", mode="title")
    await ask(action="try", voice="dom", times=2)
    assert spoken[-1].data["message"].endswith("powiat wielicki.")
    await ask(action="stop")
    calls["media_player.media_stop"].clear()
    await ask(action="set", speed=20, mode="full")
    await ask(action="try", voice="dom", times=2)
    assert spoken[-1].data["message"] == text
    assert not sirens(calls)
    events = async_capture_events(hass, "alarm_gov_pl_alert")
    await report(warning("a", instruction="Idź."))
    stops = calls["media_player.media_stop"]
    assert len(stops) == 1
    voice = events[0].data["voice"]
    assert voice == "Ostrzeżenie a. Poznań. Idź."
    assert events[0].data["voice_seconds"] == round(len(voice) / 20 + 1, 1)
    assert events[0].data["voice_pause"] == 5
    assert "Trwa ostrzeżenie" in await ask(action="try", voice="dom")
    await ack(hass, "a")
    # Ostrzeżenie z historii można przeczytać jako próbę
    found = (await ask())["texts"]
    assert [row["identifier"] for row in found] == ["a"]
    await ask(action="try", voice="dom", identifier="a")
    assert spoken[-1].data["message"] == f"Próba. Nie ma zagrożenia. {voice}"
    await ask(action="stop")
