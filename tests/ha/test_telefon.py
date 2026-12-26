"""Schemat powiadomienia na telefon. Telefon jest na niby."""

import asyncio
from datetime import timedelta
from pathlib import Path
import shutil

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)
import yaml

# Wczytane przed startem, inaczej Home Assistant weźmie pusty pakiet z biblioteki testowej
import custom_components.alarm_gov_pl  # noqa: F401
from homeassistant.helpers import device_registry as dr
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


async def test_reading_is_repeated(hass, tmp_path):
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    shutil.copy(ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml", target)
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

    assert len(spoken()) == 4  # raz od razu i trzy razy przy powtórkach
    assert spoken()[0] == "Próba. próba. Poznań. Nic nie rób."
    assert spoken()[1] == "Próba. próba. Poznań"
    button = next(
        call.data["data"]["actions"][0]["action"]
        for call in sent
        if call.data.get("title", "").startswith("🔴")
    )
    hass.bus.async_fire("mobile_app_notification_action", {"action": button})
    await asyncio.sleep(0.7)
    assert acked[0].data["identyfikator"] == "TEST-1"
    assert [c.data["message"] for c in sent].count("command_stop_tts") == 1
    assert len(spoken()) == 4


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
