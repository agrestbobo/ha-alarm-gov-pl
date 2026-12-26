"""Ostrzeżenia w podróży, poranne podsumowanie i ustawienia kont. Telefony i serwer są na niby."""

from datetime import datetime, timedelta
from types import SimpleNamespace

from freezegun import freeze_time
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.alarm_gov_pl.api import AlarmGovPlError
from custom_components.alarm_gov_pl.coordinator import describe
from custom_components.alarm_gov_pl.osoby import async_get_people, async_setup_people
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

HOME, BOCHNIA, BERLIN = (52.41, 16.93), (49.97, 20.43), (52.52, 13.4)
START = datetime(2026, 12, 28, 5, 58, tzinfo=dt_util.UTC)  # poniedziałek, 6:58 w Polsce


def warning(identifier, priority, *codes, **more):
    return {
        "identifier": identifier,
        "priority": priority,
        "headline": f"Ostrzeżenie {identifier}",
        "state": "Published",
        "capStatus": "Actual",
        "msgType": "Alert",
        "sentAt": "2026-12-28T04:00:00Z",
        "expiresAt": "2026-12-28T21:45:00Z",
        "geocodes": [{"value": code} for code in codes],
        **more,
    }


class Source:
    def __init__(self):
        self.list = []
        self.broken = False

    async def alerts(self, _teryt):
        if self.broken:
            raise AlarmGovPlError("brak")
        return self.list

    async def details(self, identifier):
        return {"instruction": f"Zostań w domu ({identifier})."}


@pytest.fixture
async def world(hass, enable_custom_integrations, hass_admin_user):
    await hass.config.async_set_time_zone("Europe/Warsaw")
    source = hass.data["alarm_gov_pl_zrodlo"] = Source()
    for teryt, name in (("PL", "cała Polska"), ("3064", "Poznań")):
        entry = MockConfigEntry(
            domain="alarm_gov_pl",
            data={"teryt": teryt, "obszar": name},
            state=ConfigEntryState.LOADED,
        )
        entry.runtime_data = SimpleNamespace(last_update_success=True, data=[])
        entry.add_to_hass(hass)
        source.__dict__[teryt] = entry.runtime_data
    sent = async_mock_service(hass, "notify", "mobile_app_ala")
    other = async_mock_service(hass, "notify", "mobile_app_olek")
    assert await async_setup_component(hass, "websocket_api", {})
    await async_setup_people(hass)
    people = await async_get_people(hass)
    for name in ("ala", "olek"):
        change = {"phone": f"mobile_app_{name}"}
        await people.async_set_person(f"person.{name}", change)
    hass.states.async_set("person.olek", "home", {"friendly_name": "Olek"})

    def move(point, accuracy=20):
        latitude, longitude = point
        place = {"latitude": latitude, "longitude": longitude}
        more = {"user_id": hass_admin_user.id, "gps_accuracy": accuracy}
        hass.states.async_set(
            "person.ala", "x", {**place, **more, "friendly_name": "Ala"}
        )

    move(HOME)
    return people, source, sent, other, move


async def test_travel(hass, world):
    people, source, sent, other, move = world
    travel = {"travel": True, "travel_tell": ["person.olek"], "travel_level": "P3"}
    await people.async_set_person("person.ala", travel)
    source.list = [
        warning("dom", "P2", "3064"),
        warning("wiatr", "P2", "1201"),
        warning("mgla", "P4", "1201"),
        warning("wszedzie", "P2", "PL"),
    ]
    with freeze_time(START) as clock:
        await people.async_tick()
        assert not sent  # w domu wystarcza zwykłe powiadomienie
        move(BOCHNIA)
        await people.async_tick()
        assert not sent  # powiat może być tylko mijany
        source.list.append(warning("alarm", "P1", "12"))
        clock.tick(timedelta(minutes=1))
        await people.async_tick()
        assert [call.data["title"] for call in sent] == ["🔴 P1: Ostrzeżenie alarm"]
        assert sent[0].data["data"]["channel"] == "alarm_stream"
        clock.tick(timedelta(minutes=8))
        await people.async_tick()
        assert len(sent) == 1
        clock.tick(timedelta(minutes=1))
        await people.async_tick()
        await people.async_tick()
        assert [call.data["title"] for call in sent[1:]] == ["🟠 P2: Ostrzeżenie wiatr"]
        assert sent[1].data["message"] == (
            "Tu, gdzie jesteś: powiat bocheński\nZostań w domu (wiatr).\n"
            "Obowiązuje do dziś, 28.12, 22:45"
        )
        assert [call.data["title"] for call in other] == [
            "🔴 Ala, P1: Ostrzeżenie alarm",
            "🟠 Ala, P2: Ostrzeżenie wiatr",
        ]
        # Brak danych to nie odwołanie, a niedokładne położenie to nie przeprowadzka
        source.broken = True
        move(HOME, accuracy=9000)
        await people.async_tick()
        assert len(sent) == 2
        source.broken = False
        source.list = [item for item in source.list if item["identifier"] != "wiatr"]
        await people.async_tick()
        assert sent[2].data["title"] == "✅ Już nie obowiązuje: Ostrzeżenie wiatr"
        assert sent[2].data["data"]["tag"] == "wiatr"
        # Po powrocie bez pożegnań, stary wpis tylko znika
        move(HOME)
        source.list = []
        await people.async_tick()
        assert sent[3].data["message"] == "clear_notification"
        move(BERLIN)
        await people.async_tick()
        assert len(sent) == 4


async def test_summary(hass, world):
    people, source, sent, _other, _move = world
    await people.async_set_person("person.ala", {"summary": True})
    with freeze_time(START) as clock:
        await people.async_tick()
        clock.tick(timedelta(minutes=2))
        await people.async_tick()
        assert not sent  # nic nie obowiązuje
        await people.async_set_person("person.ala", {"summary_time": "07:01"})
        area = vars(source)["3064"]
        area.data = [describe(warning("wiatr", "P2", "3064"))]
        clock.tick(timedelta(minutes=1))
        await people.async_tick()
        await people.async_tick()
        assert len(sent) == 1
        assert sent[0].data["title"] == "Ostrzeżenia na dziś: 1"
        assert sent[0].data["message"] == (
            "🟠 Ostrzeżenie wiatr (do dziś, 28.12, 22:45)"
        )
        assert sent[0].data["data"]["importance"] == "low"
        clock.tick(timedelta(days=1))
        area.data, area.last_update_success = [], False
        await people.async_tick()
        assert "Nie udało się sprawdzić" in sent[1].data["message"]
        await people.async_set_person("person.ala", {"summary_days": [0]})
        area.last_update_success = True
        await people.async_set_person("person.ala", {"summary_empty": True})
        clock.tick(timedelta(days=1))
        await people.async_tick()
        assert len(sent) == 2


async def test_who_can_change(
    hass, world, hass_ws_client, hass_read_only_access_token, hass_read_only_user
):
    people, _source, _sent, _other, _move = world
    admin = await hass_ws_client(hass)
    user = await hass_ws_client(hass, hass_read_only_access_token)
    await hass.async_block_till_done()

    async def ask(client, command, **data):
        await client.send_json_auto_id({"type": f"alarm_gov_pl/{command}", **data})
        return await client.receive_json()

    mine = (await ask(admin, "mine"))["result"]
    assert mine["areas"] == ["3064"]
    assert len(mine["people"]) == 2
    assert (await ask(user, "mine"))["result"]["people"] == []
    changed = await ask(user, "set_mine", change={"areas": ["PL"], "badge": False})
    assert (changed["result"]["areas"], changed["result"]["badge"]) == (["PL"], False)
    assert (await ask(admin, "mine"))["result"]["areas"] == ["3064"]
    for command, data in (
        ("set_person", {"person": "person.ala", "change": {"travel": True}}),
        ("set_mine", {"person": "person.ala", "change": {"badge": False}}),
        ("try_person", {"person": "person.ala", "what": "summary"}),
    ):
        assert (await ask(user, command, **data))["error"]["code"] == "unauthorized"
    # Własna osoba tak, ale telefon wybiera administrator
    state = {"user_id": hass_read_only_user.id, "friendly_name": "Olek"}
    hass.states.async_set("person.olek", "home", state)
    change = {"travel": True, "phone": "mobile_app_ala"}
    await ask(user, "set_person", person="person.olek", change=change)
    olek = people.person("person.olek")
    assert (olek["travel"], olek["phone"]) == (True, "mobile_app_olek")
    await ask(admin, "set_mine", person="person.olek", change={"areas": ["3064"]})
    assert people.account(hass_read_only_user.id)["areas"] == ["3064"]
