"""Schemat powiadomienia na telefon. Telefon jest na niby."""

import asyncio
from pathlib import Path
import shutil

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

# Wczytane przed startem, inaczej Home Assistant weźmie pusty pakiet z biblioteki testowej
import custom_components.alarm_gov_pl  # noqa: F401
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

ROOT = Path(__file__).parents[2]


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
