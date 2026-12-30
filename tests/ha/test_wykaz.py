"""Zmiana obszaru w prawdziwym Home Assistancie. Serwer jest na niby."""

from pathlib import Path
import shutil

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.alarm_gov_pl.api import AlarmGovPlClient
from custom_components.alarm_gov_pl.wykaz import async_get_register
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

ROOT = Path(__file__).parents[2]
ALERT = {
    "identifier": "A-1",
    "priority": "P2",
    "headline": "Silny wiatr",
    "state": "Published",
    "capStatus": "Actual",
    "msgType": "Alert",
    "sentAt": "2026-12-28T04:00:00Z",
    "expiresAt": "2099-12-28T21:45:00Z",
    "geocodes": [{"value": "3010062"}],
}


@pytest.fixture(autouse=True)
def _server(enable_custom_integrations, monkeypatch):
    async def get(_self, path, params=None):
        if path == "alerts":
            return {"alerts": [ALERT]}
        if path.startswith("alerts/"):
            return ALERT
        names = {
            "teryt-dictionary/wojewodztwa": {"30": "WIELKOPOLSKIE"},
            "teryt-dictionary/powiaty": {"3010": "POWIAT KONIŃSKI"},
            "teryt-dictionary/gminy": {
                "3010053": "GMINA KAZIMIERZ BISKUPI",
                "3010062": "GMINA KLECZEW",
            },
        }[path]
        return [{"teryt": code, "name": name} for code, name in names.items()]

    monkeypatch.setattr(AlarmGovPlClient, "_get", get)


async def test_missing_area(hass, tmp_path, hass_ws_client):
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    shutil.copy(ROOT / "blueprints/automation/alarm_gov_pl/meshcore.yaml", target)
    async_mock_service(hass, "notify", "mobile_app_x")
    entry = MockConfigEntry(
        domain="alarm_gov_pl",
        unique_id="3010092",
        title="Dawna (gmina wiejska)",
        data={"teryt": "3010092", "obszar": "Dawna (gmina wiejska)"},
    )
    entry.add_to_hass(hass)
    row = {"obszar": "Inna (3010082)", "kanal": "X", "poziomy": ["P1"]}
    inputs = {
        "zrodlo": "event.x",
        "lista_kanalow": "select.x",
        "pamiec": "input_text.x",
        "telefony": [],
        "pary": [{**row, "wysylanie": "pytaj"}],
    }
    rule = {
        "id": "7",
        "alias": "Radio",
        "use_blueprint": {"path": "agrestbobo/meshcore.yaml", "input": inputs},
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    register = await async_get_register(hass)
    assert [found["teryt"] for found in register.rows()] == ["3010082"]

    def connection():
        return next(
            state.attributes
            for state in hass.states.async_all("binary_sensor")
            if "teryt" in state.attributes
        )

    assert entry.runtime_data.data == []
    for _ in range(2):
        await register.async_check(dt_util.utcnow())
        await hass.async_block_till_done()
    # Ostrzeżenie dla sąsiedniej gminy przychodzi, bo pilnujemy całego powiatu
    assert connection()["wykaz"]["zamiast"] == "powiat koniński"
    assert [alert["identifier"] for alert in entry.runtime_data.data] == ["A-1"]

    client = await hass_ws_client(hass)

    async def ask(name, **more):
        await client.send_json_auto_id({"type": f"alarm_gov_pl/{name}", **more})
        return await client.receive_json()

    rows = (await ask("missing_rows"))["result"]
    assert (rows[0]["id"], rows[0]["area"]) == ("7", "Inna (3010082)")
    choices = (await ask("area_choices", entry_id=entry.entry_id))["result"]
    assert [item["teryt"] for item in choices] == ["3010", "3010053", "3010062"]
    wrong = await ask("replace_area", entry_id=entry.entry_id, teryt="1261")
    assert not wrong["success"]
    done = await ask("replace_area", entry_id=entry.entry_id, teryt="3010053")
    assert done["success"]
    await hass.async_block_till_done()
    assert entry.data["obszar"] == "Kazimierz Biskupi (gmina miejsko-wiejska)"
    assert (entry.unique_id, entry.title) == ("3010053", entry.data["obszar"])
    assert "wykaz" not in connection()
    assert connection()["teryt"] == "3010053"
    assert entry.runtime_data.data == []
