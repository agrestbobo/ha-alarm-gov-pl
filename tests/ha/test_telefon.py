"""Schemat powiadomienia na telefon. Telefon jest na niby."""

import asyncio
from datetime import timedelta
import itertools
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)
import yaml

# Wczytane przed startem, inaczej Home Assistant weźmie pusty pakiet z biblioteki testowej
import custom_components.alarm_gov_pl  # noqa: F401
from kolejka import register_queue
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.template import Template
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

ROOT = Path(__file__).parents[2]


class Loose(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loose.add_constructor("!input", lambda _loader, node: node.value)


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


def copy_faster(target, speed):
    """Schemat, w którym telefon czyta szybciej, żeby nie czekać w teście."""
    text = (ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml").read_text("utf-8")
    for old, new in (
        ("sygnal: 12", "sygnal: 0.1"),
        ("voice_pause | default(3)", "voice_pause | default(0.1)"),
        ("length / 10 + 1", f"length / {speed}"),
    ):
        assert text.count(old) == 1
        text = text.replace(old, new)
    (target / "telefon.yaml").write_text(text, "utf-8")


async def test_reading_is_repeated(hass, tmp_path):
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    copy_faster(target, 120)
    owner = MockConfigEntry(domain="mobile_app")
    owner.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("mobile_app", "x")},
        name="Telefon",
        manufacturer="samsung",
    )
    sent = async_mock_service(hass, "notify", "mobile_app_telefon")
    acked = async_mock_service(hass, "alarm_gov_pl", "potwierdz")
    register_queue(hass)
    inputs = {
        "telefony": [phone.id],
        "obszary": [],
        "proby": True,
        "czytaj": True,
        "powtorzenia": 5,
        "odstep": 0.3,
    }
    rule = {
        "id": "telefon",
        "alias": "Telefon",
        "use_blueprint": {"path": "agrestbobo/telefon.yaml", "input": inputs},
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    alert = {
        "identifier": "TEST-1",
        "type": "new",
        "priority": "P1",
        "headline": "próba",
        "area": "Poznań",
        "instruction": "Nic nie rób.",
        "test": True,
        "exercise": True,
    }
    hass.bus.async_fire("alarm_gov_pl_alert", alert)
    await asyncio.sleep(1)

    def spoken():
        return [
            call.data["data"]["tts_text"]
            for call in sent
            if call.data["message"] == "TTS"
        ]

    # Za każdym razem cała treść
    count = len(spoken())
    assert count in (2, 3)
    assert set(spoken()) == {"Próba. próba. Poznań. Nic nie rób."}
    button = next(
        call.data["data"]["actions"][0]["action"]
        for call in sent
        if call.data.get("title", "").startswith("🔴")
    )
    hass.bus.async_fire("mobile_app_notification_action", {"action": button})
    await asyncio.sleep(0.7)
    assert acked[0].data["identyfikator"] == "TEST-1"
    assert [c.data["message"] for c in sent].count("command_stop_tts") == 1
    assert len(spoken()) == count
    # Nowsza wersja przerywa dzwonienie starej i mówi, że to zmiana
    old = {**alert, "identifier": "TEST-2", "instruction": ""}
    hass.bus.async_fire("alarm_gov_pl_alert", old)
    await asyncio.sleep(0.03)
    new = {
        **old,
        "identifier": "TEST-3",
        "type": "updated",
        "original_identifier": "TEST-2",
        "area": "powiat",
        "previous_area": "Poznań",
    }
    hass.bus.async_fire("alarm_gov_pl_alert", new)
    await asyncio.sleep(1)
    assert set(spoken()[count:]) == {"Próba. Zmiana ostrzeżenia. próba. powiat."}
    last = [call.data for call in sent if "title" in call.data][-1]
    assert last["title"] == "🔴 P1, zmiana: próba"
    assert last["message"].startswith("powiat\nWcześniej: Poznań")
    assert last["data"]["timeout"] == 0  # bez godziny końca zostaje na ekranie

    async def last_after(**change):
        hass.bus.async_fire("alarm_gov_pl_alert", {**new, **change})
        await asyncio.sleep(0.3)
        return [call.data for call in sent if "title" in call.data][-1]

    # Spadek i wzrost poziomu widać w tytule, a wzrost także słychać
    end = (dt_util.now() + timedelta(hours=2)).isoformat()
    lower = {"priority": "P2", "previous_priority": "P1", "expires": end}
    last = await last_after(identifier="TEST-4", original_identifier="TEST-3", **lower)
    assert last["title"] == "🟠 P2 (było P1): próba"
    assert 7100 < last["data"]["timeout"] <= 7200
    assert len(last["data"]["actions"]) == 2
    count = len(spoken())
    higher = {"original_identifier": "TEST-4", "previous_priority": "P2"}
    last = await last_after(identifier="TEST-5", **higher)
    assert last["title"] == "🔴 P1 (było P2): próba"
    assert spoken()[count].startswith("Próba. Zmiana ostrzeżenia. próba.")
    # Odwołanie: osobne powiadomienie, bez „Potwierdzam” i nie znika samo
    tags = set()
    for name in ("TEST-5", "TEST-4"):
        cancel = {"type": "cancelled", "expires": end, "original_headline": "stare"}
        last = await last_after(identifier="C", original_identifier=name, **cancel)
        assert last["title"] == "✅ Odwołane: stare"
        assert [a["action"] for a in last["data"]["actions"]] == ["URI"]
        assert last["data"]["timeout"] == 0
        tags.add(last["data"]["tag"])
    assert len(tags) == 2
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_change_says_what_changed(hass):
    """Powiadomienie o zmianie podaje nowy i poprzedni koniec, zawsze z dniem."""
    dt_util.set_default_time_zone(dt_util.get_time_zone("Europe/Warsaw"))
    source = ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml"
    text = yaml.load(source.read_text(encoding="utf-8"), Loader=Loose)
    parts = [
        step["variables"]
        for step in text["actions"]
        if "tresc" in step.get("variables", {})
    ]
    today = dt_util.now().replace(hour=22, minute=45, second=0, microsecond=0)
    alert = {
        "area": "powiat",
        "expires": today.isoformat(),
        "previous_expires": (today - timedelta(days=1)).isoformat(),
        "first_sent": (today - timedelta(days=1, hours=4)).isoformat(),
        "sender": "RCB",
    }

    def message(**change):
        return (
            Template(parts[0]["tresc"], hass)
            .async_render({"alert": {**alert, **change}, "koniec": False})
            .split("\n")
        )

    before = today - timedelta(days=1)
    assert message()[1:3] == [
        f"Przedłużone do dziś, {today:%d.%m}, 22:45 (było do wczoraj, {before:%d.%m}, 22:45)",
        f"Pierwsze ostrzeżenie: wczoraj, {before:%d.%m}, 18:45",
    ]
    later = today + timedelta(days=1)
    assert (
        message(expires=later.isoformat(), previous_expires=None)[1]
        == f"Obowiązuje do jutra, {later:%d.%m}, 22:45"
    )
    assert (
        message(previous_expires=None, first_sent=None)[1]
        == f"Obowiązuje do dziś, {today:%d.%m}, 22:45"
    )
    assert message(expires=None, first_sent=None)[1] == "Nadawca: RCB"


async def test_every_level_up_and_down(hass):
    """Wzrost i spadek między wszystkimi poziomami, także do niewybranego."""
    source = ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml"
    text = yaml.load(source.read_text(encoding="utf-8"), Loader=Loose)
    title = next(
        step["variables"]["tytul"]
        for step in text["actions"]
        if "tytul" in step.get("variables", {})
    )
    owner = MockConfigEntry(domain="alarm_gov_pl")
    owner.add_to_hass(hass)
    area = er.async_get(hass).async_get_or_create(
        "event", "alarm_gov_pl", "x", config_entry=owner
    )

    def render(template, **values):
        return Template(template, hass).async_render(values)

    def comes(levels, **data):
        event = {"entry_id": owner.entry_id, "reported_by": [], "exercise": False}
        return render(
            text["conditions"][0]["value_template"],
            trigger={"id": "alert", "event": {"data": {**event, **data}}},
            obszary=[area.entity_id],
            poziomy=levels,
            odwolania=True,
            cwiczenia=False,
            proby=True,
            przycisk="X",
        )

    icons = {"P1": "🔴", "P2": "🟠", "P3": "🟡", "P4": "🔵"}
    for old in icons:
        for new in icons:
            data = {
                "type": "updated",
                "priority": new,
                "previous_priority": None if old == new else old,
                "previous_priorities": [old],
            }
            trigger = {"event": {"data": data}}
            bylo = render(text["variables"]["bylo"], trigger=trigger)
            shown = render(
                title,
                alert={**data, "headline": "Mgła"},
                koniec=False,
                zmiana=True,
                bylo=bylo,
            )
            change = ", zmiana" if old == new else f" (było {old})"
            assert shown == f"{icons[new]} {new}{change}: Mgła"
            for level in icons:
                assert comes([level], **data) is (level in (old, new))
    # P1 spadło do P3 i zostało odwołane: kto dostał P1, dostaje też odwołanie
    end = {"type": "cancelled", "priority": "P3", "previous_priorities": ["P1", "P3"]}
    assert comes(["P1"], **end)
    assert not comes(["P2"], **end)
    # Pierwsze zgłoszenie poniżej wybranego poziomu nadal nie przychodzi
    assert not comes(["P1"], type="new", priority="P3", previous_priorities=[])


async def test_two_at_once_are_read_in_turn(hass, tmp_path):
    """Dwa alarmy w tej samej chwili: najpierw jeden, potem drugi, a powtarza się nowszy."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    copy_faster(target, 150)
    owner = MockConfigEntry(domain="mobile_app")
    owner.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("mobile_app", "x")},
        name="Telefon",
    )
    log = []

    async def notify(call):
        data = call.data["data"]
        text = data.get("tts_text") or call.data["message"]
        kind = "głos" if "tts_text" in data else "ekran"
        log.append((hass.loop.time(), kind, text, data))

    async_mock_service(hass, "alarm_gov_pl", "potwierdz")
    hass.services.async_register("notify", "mobile_app_telefon", notify)
    register_queue(hass)
    inputs = {
        "telefony": [phone.id],
        "obszary": [],
        "proby": True,
        "czytaj": True,
        "powtorzenia": 20,
        "odstep": 0.3,
    }
    rule = {
        "id": "telefon",
        "alias": "Telefon",
        "use_blueprint": {"path": "agrestbobo/telefon.yaml", "input": inputs},
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    counties = ", ".join(f"powiat numer{i}" for i in range(8))
    for name in ("pierwsze", "drugie"):
        hass.bus.async_fire(
            "alarm_gov_pl_alert",
            {
                "identifier": name,
                "type": "new",
                "priority": "P1",
                "headline": name,
                "area": f"podkarpackie ({counties})",
                "instruction": "Zejdź do schronu. " * 10,
                "test": True,
                "exercise": False,
            },
        )

    def voices():
        return [(at, text) for at, kind, text, _ in log if kind == "głos"]

    await asyncio.sleep(9)
    first, second = voices()[:2]
    assert first[1].startswith("Próba. pierwsze. podkarpackie (powiat numer0")
    assert second[1].startswith("Próba. drugie. podkarpackie (powiat numer0")
    assert second[0] - first[0] >= len(first[1]) / 150 - 0.2
    # Żadne czytanie nie zaczyna się przed końcem poprzedniego
    found = voices()
    for (at, text), (after, _) in itertools.pairwise(found):
        assert after - at >= len(text) / 150 - 0.2
    assert len(found) > 2
    assert all("drugie" in text for _, text in found[2:])
    # Po potwierdzeniu nowszego wraca starsze
    button = next(
        data["actions"][0]["action"]
        for _, kind, _, data in log
        if kind == "ekran" and data.get("tag") == "drugie"
    )
    hass.bus.async_fire("mobile_app_notification_action", {"action": button})
    before = len(voices())
    await asyncio.sleep(4)
    assert voices()[before:]
    assert all("pierwsze" in text for _, text in voices()[before:])
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_text_comes_from_the_integration(hass, tmp_path):
    """Telefon czyta to, co ułożyła integracja, a odwołanie i pilniejsze go przerywają."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    copy_faster(target, 120)
    owner = MockConfigEntry(domain="mobile_app")
    owner.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id,
        identifiers={("mobile_app", "x")},
        name="Telefon",
        manufacturer="samsung",
    )
    sent = async_mock_service(hass, "notify", "mobile_app_telefon")
    register_queue(hass)
    rule = {
        "id": "telefon",
        "alias": "Telefon",
        "use_blueprint": {
            "path": "agrestbobo/telefon.yaml",
            "input": {
                "telefony": [phone.id],
                "obszary": [],
                "proby": True,
                "czytaj": True,
                "powtorzenia": 0,
                "glosne": ["P1", "P2"],
            },
        },
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    alert = {
        "type": "new",
        "priority": "P1",
        "headline": "Atak",
        "area": "Poznań, długa lista",
        "screen_area": "Poznań",
        "instruction": "Pierwsze. Drugie.",
        "screen_instruction": "Pierwsze.",
        "voice": "Cała treść.",
        "voice_seconds": 2,
        "test": True,
        "exercise": False,
    }

    def fire(name, **more):
        event = alert | {"identifier": name} | more
        hass.bus.async_fire("alarm_gov_pl_alert", event)

    def said():
        return [
            call.data["data"].get("tts_text", call.data["message"])
            if "data" in call.data
            else call.data["message"]
            for call in sent
            if call.data["message"] in ("TTS", "command_stop_tts")
        ]

    fire("A")
    await asyncio.sleep(0.5)
    assert said() == ["Cała treść."]
    assert sent[0].data["message"].startswith("Poznań\nPierwsze.\n")
    fire("B", type="cancelled", original_identifier="A")
    await asyncio.sleep(0.3)
    assert said() == ["Cała treść.", "command_stop_tts"]
    sent.clear()
    # Pilniejsze przyszło w czasie sygnału, więc mniej pilne już się nie odzywa
    fire("C", priority="P2", voice="mniej")
    await asyncio.sleep(0.03)
    fire("D", voice="bardziej")
    await asyncio.sleep(0.5)
    assert "bardziej" in said() and "mniej" not in said()
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_cancel_when_another_still_lasts(hass):
    """RCB wydaje nowy alarm i dopiero potem odwołuje stary."""
    source = ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml"
    text = yaml.load(source.read_text(encoding="utf-8"), Loader=Loose)
    parts = next(
        step["variables"]
        for step in text["actions"]
        if "tytul" in step.get("variables", {})
    )
    alert = {
        "type": "cancelled",
        "priority": "P1",
        "headline": "ODWOŁANIE",
        "original_headline": "stare",
        "area": "powiat A",
        "still_priority": "P1",
        "still_headline": "nowe",
        "still_area": "lubelskie",
    }
    values = {"alert": alert, "koniec": True, "zmiana": False, "bylo": ""}

    def render(name):
        return Template(parts[name], hass).async_render(values)

    assert render("tytul") == "⚠️ Nadal trwa P1. Odwołano wcześniejsze: stare"
    assert render("tresc").startswith(
        "Nadal trwa P1: nowe, lubelskie\nOdwołano dla: powiat A"
    )
    alert["still_priority"] = None
    assert render("tytul") == "✅ Odwołane: stare"
    assert render("tresc").startswith("powiat A")
