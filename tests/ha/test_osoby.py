"""Ostrzeżenia w podróży, poranne podsumowanie i ustawienia kont. Telefony i serwer są na niby."""

from datetime import datetime, timedelta
from types import SimpleNamespace

from freezegun import freeze_time
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.alarm_gov_pl.api import AlarmGovPlError, AlarmGovPlNotFound
from custom_components.alarm_gov_pl.coordinator import describe
from custom_components.alarm_gov_pl.domownicy import (
    _found,
    async_get_household,
    async_setup_household,
)
from custom_components.alarm_gov_pl.osoby import async_get_people, async_setup_people
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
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
        self.gone = {}  # czego nie ma na liście, a serwer nadal zna
        self.broken = False

    async def alerts(self, _teryt):
        if self.broken:
            raise AlarmGovPlError("brak")
        return self.list

    async def status(self, identifier):
        if self.broken:
            raise AlarmGovPlError("brak")
        for item in [*self.list, *self.gone.values()]:
            if item["identifier"] == identifier:
                return item
        raise AlarmGovPlNotFound(identifier)

    async def recent(self):
        return [*self.list, *self.gone.values()]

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
    await async_setup_household(hass)
    hass.config.latitude, hass.config.longitude = HOME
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
        # Zniknęło z listy, ale serwer mówi, że trwa. Potem naprawdę odwołane
        source.gone["wiatr"] = warning("wiatr", "P2", "1201")
        await people.async_tick()
        assert len(sent) == 2
        source.gone["wiatr"]["state"] = "Cancelled"
        await people.async_tick()
        # W tym powiecie nadal trwa P1, więc to nie jest uspokojenie
        assert sent[2].data["title"] == (
            "⚠️ Nadal trwa P1. Skończyło się wcześniejsze: Ostrzeżenie wiatr"
        )
        assert sent[2].data["data"]["tag"] == "wiatr"
        # Po powrocie bez pożegnań, stary wpis tylko znika
        move(HOME)
        source.list = []
        await people.async_tick()
        assert sent[3].data["message"] == "clear_notification"
        move(BERLIN)
        await people.async_tick()
        assert len(sent) == 4


async def test_travel_change(hass, world):
    """Zmiana to nie koniec i nowe ostrzeżenie, a spadek poziomu widać zawsze."""
    people, source, sent, _other, move = world
    travel = {"travel": True, "travel_level": "P2", "travel_wait": 0}
    await people.async_set_person("person.ala", travel)
    move(BOCHNIA)

    async def after(*alerts):
        """Tytuły po jednym odczycie, bez samego usuwania starych."""
        source.gone |= {item["identifier"]: item for item in source.list}
        source.list = list(alerts)
        for item in alerts:
            for ref in str(item.get("references") or "").split():
                source.gone[ref.split(",")[1]]["state"] = "Updated"
            source.gone.pop(item["identifier"], None)
        before = len(sent)
        await people.async_tick()
        return [c.data["title"] for c in sent[before:] if "title" in c.data]

    with freeze_time(START) as clock:
        await people.async_tick()
        clock.tick(timedelta(minutes=10))
        first = await after(warning("a", "P1", "1201"))
        assert first == ["🔴 P1: Ostrzeżenie a"]
        lower = warning("b", "P3", "1201", msgType="Update", references="x,a,y")
        assert await after(lower) == ["🟡 P3 (było P1): Ostrzeżenie b"]
        same = warning("c", "P3", "1201", msgType="Update", references="x,b,y")
        assert await after(same) == ["🟡 P3, zmiana: Ostrzeżenie c"]
        assert await after(same) == []
        # Nowa wersja omija miejsce, w którym jest osoba
        moved = warning("d", "P3", "1465", msgType="Update", references="x,c,y")
        assert await after(moved) == ["✅ Już nie obowiązuje: Ostrzeżenie c"]
        # Serwer przestał znać ostrzeżenie: dopiero po 10 minutach
        await after(warning("e", "P2", "1201"))
        source.list = []
        source.gone = {}
        before = len(sent)
        for _ in range(9):
            await people.async_tick()
            clock.tick(timedelta(minutes=1))
        assert len(sent) == before
        clock.tick(timedelta(minutes=2))
        await people.async_tick()
        assert sent[-1].data["title"] == "✅ Już nie obowiązuje: Ostrzeżenie e"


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
    people, _source, sent, other, _move = world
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
        ("safe", {"person": "person.ala"}),
        ("set_household", {"safety": {"on": True}}),
        ("set_household", {"hidden": []}),
        ("try_household", {"what": "safety"}),
    ):
        assert (await ask(user, command, **data))["error"]["code"] == "unauthorized"
    # Własna osoba tak, ale telefon wybiera administrator
    state = {"user_id": hass_read_only_user.id, "friendly_name": "Olek"}
    hass.states.async_set("person.olek", "home", state)
    change = {"travel": True, "phone": "mobile_app_ala"}
    await ask(user, "set_person", person="person.olek", change=change)
    olek = people.person("person.olek")
    assert (olek["travel"], olek["phone"]) == (True, "mobile_app_olek")
    # Głośna próba idzie tylko na własny telefon i tworzy w nim kanał alarm_stream
    before = len(sent), len(other)
    assert (await ask(user, "try_person", person="person.olek", what="alarm"))["result"]
    assert (len(sent), len(other)) == (before[0], before[1] + 1)
    data = other[-1].data["data"]
    assert (data["channel"], data["push"]["sound"]["critical"]) == ("alarm_stream", 1)
    assert "TEST" in other[-1].data["title"]
    await ask(admin, "set_mine", person="person.olek", change={"areas": ["3064"]})
    assert people.account(hass_read_only_user.id)["areas"] == ["3064"]


def tap(hass, call, index=0):
    """Dotknięcie przycisku w powiadomieniu."""
    action = call.data["data"]["actions"][index]["action"]
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})


def alert(identifier, priority, *codes, **more):
    data = {"identifier": identifier, "priority": priority, "teryt": list(codes)}
    return {**data, "type": "new", "headline": f"Alarm {identifier}", **more}


async def test_own_phones(hass, world):
    """Telefon bierzemy z osoby, a wybór ma sens dopiero przy dwóch."""
    people, _source, _sent, _other, _move = world
    entry = MockConfigEntry(domain="mobile_app")
    entry.add_to_hass(hass)
    trackers = []
    for name in ("ala", "olek"):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={("mobile_app", name)},
            name=name.title(),
        )
        tracker = er.async_get(hass).async_get_or_create(
            "device_tracker", "mobile_app", name, device_id=device.id
        )
        trackers.append(tracker.entity_id)
    await people.async_set_person("person.ala", {"phone": ""})

    def shown(source, *own):
        state = {"device_trackers": list(own), "source": source}
        hass.states.async_set("person.ala", "home", state)
        ala = next(p for p in people.listed("", True) if p["id"] == "person.ala")
        return people.phone("person.ala"), ala["own_phones"]

    first, second = trackers
    assert shown(None) == (None, 0)
    assert shown(first, first) == ("mobile_app_ala", 1)
    assert shown(second, first, second) == ("mobile_app_olek", 2)


async def test_hidden(hass, world, hass_ws_client):
    """Ukryta osoba znika z list i nic nie dostaje, a jej ustawienia wracają."""
    people, _source, sent, other, _move = world
    home = await async_get_household(hass)
    admin = await hass_ws_client(hass)

    async def ask(command, **data):
        await admin.send_json_auto_id({"type": f"alarm_gov_pl/{command}", **data})
        return await admin.receive_json()

    who = ["person.ala", "person.olek"]
    await ask("set_person", person="person.olek", change={"summary": True})
    drill = {"who": who, "owner": "person.olek"}
    await ask("set_household", safety={"on": True, "who": who}, drill=drill)
    assert (await ask("set_household", hidden=["person.olek", "light.x"]))["success"]
    assert people.hidden == ["person.olek"]
    mine = (await ask("mine"))["result"]
    assert [person["id"] for person in mine["people"]] == ["person.ala"]
    assert [person["id"] for person in mine["others"]] == ["person.ala"]
    shown = home.shown("", True)
    assert [person["id"] for person in shown["people"]] == ["person.ala"]
    assert {p["id"]: p["hidden"] for p in shown["everyone"]} == {
        "person.ala": False,
        "person.olek": True,
    }
    assert (shown["safety"]["who"], shown["drill"]["owner"]) == (["person.ala"], "")
    await ask("try_household", what="safety")
    await ask("try_person", person="person.olek", what="summary")
    assert (len(sent), len(other)) == (1, 0)
    saved = people.settings()
    await ask("set_household", hidden=[])
    shown = home.shown("", True)
    assert (shown["safety"]["who"], shown["drill"]["owner"]) == (who, "person.olek")
    assert people.person("person.olek")["summary"]
    await people.async_restore(saved)
    assert people.hidden == ["person.olek"]


async def test_safe(hass, world, hass_ws_client):
    people, source, sent, other, move = world
    home = await async_get_household(hass)
    admin = await hass_ws_client(hass)

    async def ask(command, **data):
        await admin.send_json_auto_id({"type": f"alarm_gov_pl/{command}", **data})
        return await admin.receive_json()

    async def fire(data):
        hass.bus.async_fire("alarm_gov_pl_alert", data)
        await hass.async_block_till_done()

    await fire(alert("a", "P1", "30"))
    assert not sent  # po instalacji wyłączone
    who = ["person.ala", "person.olek"]
    assert (await ask("set_household", safety={"on": True, "who": who}))["success"]
    with freeze_time(START) as clock:
        for quiet in (
            alert("b", "P2", "30"),
            alert("c", "P1", "12"),
            alert("d", "P1", "30", test=True),
            alert("e", "P1", "30", exercise=True),
        ):
            await fire(quiet)
        assert not sent
        await fire(alert("f", "P1", "30"))
        await fire(alert("f", "P1", "30"))  # zgłosił to też drugi obszar
        await fire(alert("g", "P1", "3064", type="updated"))
        assert (len(sent), len(other)) == (1, 1)
        assert sent[0].data["title"] == "Czy jesteś bezpieczny?"
        tap(hass, sent[0])
        await hass.async_block_till_done()
        assert len(other) == 1  # Olek nadal ma pytanie
        assert sent[1].data["title"] == "Odpowiedzi domowników"
        assert "⏳ Olek" in sent[1].data["message"]
        clock.tick(timedelta(minutes=5))
        await home.async_tick()
        await home.async_tick()
        assert (len(sent), len(other)) == (2, 2)  # przypomnienie tylko raz
        await home.async_answer("person.olek")
        await home.async_answer("person.olek")
        assert sent[2].data["title"] == "Wszyscy bezpieczni"
        assert other[2].data["title"] == "Wszyscy bezpieczni"
        await fire(alert("h", "P1", type="cancelled", original_identifier="f"))
        assert home.round  # „g” nadal obowiązuje
        await fire(alert("i", "P1", type="cancelled", original_identifier="g"))
        assert home.round is None
        # W podróży pytanie dostaje tylko ta osoba
        await people.async_set_person("person.ala", {"travel": True})
        move(BOCHNIA)
        source.list = [warning("daleko", "P1", "1201")]
        await people.async_tick()
        assert [call.data["title"] for call in sent[3:]] == [
            "🔴 P1: Ostrzeżenie daleko",
            "Czy jesteś bezpieczny?",
        ]
        assert len(other) == 3
        clock.tick(timedelta(hours=13))
        await home.async_tick()
        assert home.round is None
        assert sent[5].data["message"] == "clear_notification"


async def test_safe_changed_warning(hass, world, hass_ws_client):
    """Zmiana ostrzeżenia nie pyta od nowa, wyższy poziom tak. Okienko jak w próbie."""
    _people, _source, sent, other, _move = world
    home = await async_get_household(hass)
    admin = await hass_ws_client(hass)

    async def ask(command, **data):
        await admin.send_json_auto_id({"type": f"alarm_gov_pl/{command}", **data})
        return await admin.receive_json()

    async def fire(name, level, kind, old=None):
        data = alert(name, level, "3064", type=kind, original_identifier=old)
        hass.bus.async_fire("alarm_gov_pl_alert", data)
        await hass.async_block_till_done()

    async def answer():
        for person in who:
            await home.async_answer(person)
        sent.clear()
        other.clear()

    def window():
        return home.shown("", True)["round"]

    who = ["person.ala", "person.olek"]
    await ask("set_household", safety={"on": True, "who": who, "level": "P2"})
    with freeze_time(START) as clock:
        for start in (home.async_try_safety, lambda: fire("a", "P2", "new")):
            await start()
            await home.async_answer("person.ala")
            clock.tick(timedelta(minutes=30))
            await home.async_tick()
            await home.async_tick()
            assert window()  # Olek nie odpowiedział
            await answer()
            await home.async_tick()
            assert window()
            clock.tick(timedelta(minutes=5))
            await home.async_tick()
            assert window() is None
        clock.tick(timedelta(hours=2))
        await fire("b", "P2", "updated", "a")
        await fire("c", "P3", "updated", "b")  # poniżej wybranego poziomu
        assert not sent and not other and window() is None
        await fire("d", "P1", "updated", "c")
        assert (len(sent), len(other)) == (1, 1)
        assert "P1: " in sent[0].data["message"]
        assert [person["at"] for person in window()["people"]] == [None, None]
        await answer()
        await home.async_finish("koniec", keep=True)  # „Zakończ pytanie”
        await fire("e", "P1", "updated", "d")
        assert not sent and window() is None
        await fire("x", "P1", "cancelled", "a")  # dawno zastąpione
        assert home.round
        await fire("y", "P1", "all_clear", "e")
        assert home.round is None


async def test_monthly_drill(hass, world):
    _people, source, sent, other, _move = world
    home = await async_get_household(hass)
    who = ["person.ala", "person.olek"]
    home.drill |= {"on": True, "who": who, "owner": "person.ala"}
    saturday = datetime(2027, 1, 2, 11, 0, tzinfo=dt_util.UTC)
    with freeze_time(saturday - timedelta(days=1)) as clock:
        await home.async_tick()
        assert not sent
        clock.move_to(saturday)
        await home.async_tick()
        await home.async_tick()
        assert [call.data["title"] for call in sent] == ["Czas na próbę powiadomień"]
        assert not other
        tap(hass, sent[0])
        await hass.async_block_till_done()
        assert (len(sent), len(other)) == (2, 1)
        tap(hass, sent[1])
        await hass.async_block_till_done()
        # Zamiast przycisku jest potwierdzenie pod tym samym znacznikiem
        assert sent[2].data["title"] == "Potwierdzone 12:00"
        assert sent[2].data["data"]["tag"] == sent[1].data["data"]["tag"]
        assert "actions" not in sent[2].data["data"]
        answers = home.shown("", True)["answers"]
        assert [(row["name"], bool(row["at"])) for row in answers] == [
            ("Ala", True),
            ("Olek", False),
        ]
        tap(hass, sent[1])  # drugie kliknięcie nic nie zmienia
        await hass.async_block_till_done()
        assert len(sent) == 3
        vars(source)["PL"].last_update_success = False
        clock.tick(timedelta(minutes=31))
        await home.async_tick()
        assert sent[3].data["title"] == "Próba powiadomień: są problemy"
        text = sent[3].data["message"]
        assert "Bez potwierdzenia: Olek" in text
        assert "Brak danych z alarm.gov.pl: cała Polska" in text
        assert "Ala: potwierdzone 12:00" in text
        # Wynik dostaje tylko jedna osoba, a u drugiej znika przycisk, który już nic nie robi
        assert [call.data["message"] for call in other[1:]] == ["clear_notification"]
        assert "answers" not in home.shown("", True)
        clock.tick(timedelta(days=1))
        await home.async_tick()
        assert len(sent) == 4


async def test_monthly_drill_refused(hass, world):
    """„Nie teraz” zabiera pytanie z telefonu."""
    _people, _source, sent, other, _move = world
    home = await async_get_household(hass)
    home.drill |= {"on": True, "who": ["person.olek"], "owner": "person.ala"}
    await home._offer()
    tap(hass, sent[0], 1)
    await hass.async_block_till_done()
    assert (home.test, sent[1].data["message"]) == (None, "clear_notification")
    assert sent[1].data["data"]["tag"] == sent[0].data["data"]["tag"]
    # Kto prowadzi, ale sam nie jest sprawdzany, też nie zostaje z przyciskami
    await home._offer()
    tap(hass, sent[2])
    await hass.async_block_till_done()
    assert sent[3].data["message"] == "clear_notification"
    assert other[0].data["title"] == "TEST: próba powiadomień"


def test_devices_in_blueprint():
    inputs = {"a": ["light.x", {"entity_id": "media_player.y"}], "b": "input_text.z"}
    assert _found({"use_blueprint": {"input": inputs}}) == {"light.x", "media_player.y"}
