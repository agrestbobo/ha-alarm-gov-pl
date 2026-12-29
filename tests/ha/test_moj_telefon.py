"""„Potwierdzam na moim telefonie” na prawdziwych akcjach integracji i dwóch telefonach."""

import asyncio
from pathlib import Path
import shutil

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

import custom_components.alarm_gov_pl as integration
from custom_components.alarm_gov_pl.ack import async_get_acks
from homeassistant.core import Context
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

ROOT = Path(__file__).parents[2]


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


async def test_only_my_phone(hass, tmp_path, monkeypatch):
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    shutil.copy(ROOT / "blueprints/automation/alarm_gov_pl/telefon.yaml", target)

    async def nothing(*_args):
        return None

    for name in ("panel", "people", "household"):
        monkeypatch.setattr(integration, f"async_setup_{name}", nothing)
    monkeypatch.setattr(integration, "async_setup_boards", nothing)
    monkeypatch.setattr(integration, "async_current_settings", nothing)
    assert await integration.async_setup(hass, {})

    sent, rules = {}, []
    for user, name in (("konto-ali", "ala"), ("konto-olka", "olek")):
        entry = MockConfigEntry(domain="mobile_app", data={"user_id": user})
        entry.add_to_hass(hass)
        phone = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("mobile_app", name)},
            name=name,
            manufacturer="Apple",
        )
        sent[name] = async_mock_service(hass, "notify", f"mobile_app_{name}")
        inputs = {
            "kto": name,
            "telefony": [phone.id],
            "obszary": [],
            "czytaj": False,
            "powtorzenia": 5,
            "odstep": 0.3,
            "dzwiek_iphone": "alarm.caf",
        }
        rules.append(
            {
                "id": name,
                "alias": name,
                "use_blueprint": {"path": "agrestbobo/telefon.yaml", "input": inputs},
            }
        )
    assert await async_setup_component(hass, "automation", {"automation": rules})

    async def confirm(user):
        await hass.services.async_call(
            "alarm_gov_pl",
            "potwierdz",
            {"kto": "Ala", "moje": True},
            blocking=True,
            context=Context(user_id=user),
        )

    with pytest.raises(ServiceValidationError):
        await confirm("konto-ali")  # nic nie dzwoni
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
    await asyncio.sleep(0.2)
    first = sent["ala"][0].data["data"]
    assert first["subtitle"] == "Przytrzymaj, aby potwierdzić"
    assert first["push"]["sound"]["name"] == "alarm.caf"
    with pytest.raises(ServiceValidationError):
        await confirm("obce-konto")
    await confirm("konto-ali")
    await asyncio.sleep(0.1)
    count, other = len(sent["ala"]), len(sent["olek"])
    assert sent["ala"][-1].data["title"].startswith("✅ Potwierdzono")
    await asyncio.sleep(0.8)
    assert len(sent["ala"]) == count  # cisza
    assert len(sent["olek"]) > other  # drugi telefon dzwoni dalej
    # Uciszony telefon nie kończy alarmu w domu, a zwykłe potwierdzenie tak
    acks = await async_get_acks(hass)
    assert (len(acks.items), acks.at_home()) == (1, set())
    await acks.async_add(["TEST-1"], "Ala", False)
    assert acks.at_home() == {"TEST-1"}
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )
