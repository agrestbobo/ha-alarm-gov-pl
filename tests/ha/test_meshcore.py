"""Schemat MeshCore: na jakie kanały i co idzie po zmianie i odwołaniu. Radio jest na niby."""

import asyncio
import base64
from pathlib import Path
import shutil
from types import SimpleNamespace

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
from custom_components.alarm_gov_pl.radiowe import (
    async_setup_sending,
    changed_by_hand,
    radio_rows,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component

ROOT = Path(__file__).parents[2]


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    return


async def _start(hass, tmp_path, answer=None, **more):
    """Schemat z dwoma kanałami i radiem na niby."""
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints/automation/agrestbobo"
    target.mkdir(parents=True)
    shutil.copy(ROOT / "blueprints/automation/alarm_gov_pl/meshcore.yaml", target)
    owner = MockConfigEntry(domain="alarm_gov_pl")
    owner.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("x", "y")}, name="Telefon"
    )
    area = er.async_get(hass).async_get_or_create(
        "event", "alarm_gov_pl", "x", config_entry=owner
    )
    phones = async_mock_service(hass, "notify", "mobile_app_telefon")
    register_queue(hass)
    async_setup_sending(hass)  # prawdziwe nadawanie, radio jest na niby
    radio, times = [], []

    async def transmit(call):
        radio.append(call)
        times.append(hass.loop.time())
        if answer:
            answer(call.data)

    hass.services.async_register("meshcore", "send_channel_message", transmit)
    memory = "input_text.pamiec"
    # #kraj dostał P1 po kliknięciu, zapis ma końcówkę identyfikatora
    hass.states.async_set(memory, "")
    channels = ["Public (0)", "Rodzina (1)", "#kraj (2)", "Dom (3)"]
    # Lista kanałów wskazuje węzeł, który ma nadać
    mesh = MockConfigEntry(domain="meshcore")
    mesh.add_to_hass(hass)
    listed = (
        er.async_get(hass)
        .async_get_or_create("select", "meshcore", "kanaly", config_entry=mesh)
        .entity_id
    )
    hass.states.async_set(listed, "3", {"options": channels})

    async def write(call):
        hass.states.async_set(memory, call.data["value"])

    hass.services.async_register("input_text", "set_value", write)

    async def heard(_call):
        return {"kto": "", "kanal": "", "tresc": ""}

    hass.services.async_register(
        "alarm_gov_pl", "sprawdz_meshcore", heard, supports_response="optional"
    )
    inputs = {
        "gotowe": True,
        "zrodlo": area.entity_id,
        "lista_kanalow": listed,
        "pamiec": memory,
        "telefony": [phone.id],
        "odstep": 8,
        "pary": [
            {
                "obszar": "Kraków (1261)",
                "kanal": "Rodzina",
                "poziomy": ["P1"],
                "wysylanie": "od razu",
            },
            {
                "obszar": "Kraków (1261)",
                "kanal": "#kraj",
                "poziomy": ["P1", "P2"],  # spadek na P2 i tak idzie bez pytania
                "wysylanie": "pytaj",
            },
        ],
        **more,
    }
    rule = {
        "id": "radio",
        "alias": "Radio",
        "use_blueprint": {"path": "agrestbobo/meshcore.yaml", "input": inputs},
    }
    assert await async_setup_component(hass, "automation", {"automation": [rule]})
    await hass.async_block_till_done()
    base = {
        "entry_id": owner.entry_id,
        "exercise": False,
        "test": False,
        "headline": "Silny wiatr nad miastem",
        "description": "",
        "short_message": "",
        "area": "Kraków",
        "expires": None,
        "scope": "powiat",
        "teryt": ["1261"],
        "voivodeships": ["małopolskie"],
        "voivodeship_codes": ["12"],
    }
    return radio, times, phones, memory, mesh, base


async def test_lower_level_and_cancel_reach_the_same_channels(hass, tmp_path):
    radio, times, _, memory, mesh, base = await _start(hass, tmp_path)

    async def report(**data):
        """Zwróć, co poszło w eter: {kanał: treść}."""
        before = len(radio)
        hass.bus.async_fire("alarm_gov_pl_alert", {**base, **data})
        await asyncio.sleep(2)  # schemat sam czeka sekundę przed nadaniem
        return {
            call.data["channel_idx"]: call.data["message"] for call in radio[before:]
        }

    # Miejsce z tytułu nie powtarza się obok obszaru, a kropka z komunikatu nie daje dwóch
    title = "Silny wiatr nad miastem. — Kraków"
    first = await report(
        type="new", priority="P1", identifier="A-00000001", headline=title
    )
    assert first[1] == ("🔴P1 Silny wiatr nad miastem. Krakow. alarm.gov.pl")
    assert list(first) == [1]
    assert radio[0].data["entry_id"] == mesh.entry_id
    assert "scope" not in radio[0].data
    # Udajemy, że ktoś kliknął „Wyślij” także na kanale publicznym
    entries = hass.states.get(memory).state
    assert entries.startswith("00000001x:1:")
    hass.states.async_set(memory, entries.replace(":1:", ":1,2:"))
    # Obcemu ostrzeżeniu nic z tego nie przysługuje
    other = {"type": "updated", "priority": "P2", "previous_priority": "P1"}
    sent = await report(**other, identifier="Z-9", previous_identifiers=["Z-00000008"])
    assert sent == {}
    await asyncio.sleep(8)  # kolejka po pierwszym
    lower = await report(
        **other,
        identifier="B-00000002",
        original_identifier="A-00000001",
        previous_identifiers=["A-00000001"],
    )
    # Drugi kanał idzie 8 sekund po pierwszym, bo tak ustawia test
    assert list(lower) == [1]
    assert lower[1] == ("🟠P2 Silny wiatr nad miastem. Krakow. alarm.gov.pl")
    before = len(radio)
    await asyncio.sleep(8)
    assert [call.data["channel_idx"] for call in radio[before:]] == [2]
    assert "00000002x:1,2:" in hass.states.get(memory).state
    await asyncio.sleep(8)
    # Zmiana, o której kanał nie wie (P2 -> P3), a potem odwołanie wskazujące tylko ostatnią
    hass.states.async_set(memory, "00000001x:1,2:1")
    end = await report(
        type="cancelled",
        priority="P3",
        identifier="D-00000004",
        original_identifier="C-00000003",
        original_headline="Silny wiatr nad miastem",
        previous_identifiers=["A-00000001", "B-00000002", "C-00000003"],
    )
    assert end[1].startswith("✅ODWOLANIE: Silny wiatr")
    await asyncio.sleep(8)
    assert radio[-1].data["channel_idx"] == 2
    assert hass.states.get(memory).state == "odw::1"
    # Odwołanie starszego, gdy nowe nadal trwa
    await asyncio.sleep(8)
    hass.states.async_set(memory, "00000001x:1:1")
    end = await report(
        type="cancelled",
        priority="P1",
        identifier="E-00000005",
        original_identifier="A-00000001",
        original_headline="Silny wiatr nad miastem",
        still_priority="P1",
    )
    assert end[1].startswith("🔴NADAL TRWA P1. ODWOLANIE: Silny wiatr")
    assert len(end[1].encode()) <= 130
    # Dwa ostrzeżenia w tej samej chwili nadają po kolei, z przerwą dla przekaźników
    await asyncio.sleep(9)
    count = len(radio)
    for name in ("F-00000006", "G-00000007"):
        data = {"type": "new", "priority": "P1", "identifier": name}
        hass.bus.async_fire(
            "alarm_gov_pl_alert", {**base, **data, "headline": name * 2}
        )
    await asyncio.sleep(12)
    assert [call.data["channel_idx"] for call in radio[count:]] == [1, 1]
    assert "F-00000006" in radio[count].data["message"]
    assert "G-00000007" in radio[count + 1].data["message"]
    assert times[count + 1] - times[count] >= 7.5
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_village_that_became_a_town(hass, tmp_path):
    """Wiersz ze starym kodem gminy (3010052) działa z nowym (3010053)."""
    row = {"obszar": "Kazimierz Biskupi (3010052)", "kanal": "Rodzina"}
    rows = [{**row, "poziomy": ["P1"], "wysylanie": "od razu"}]
    radio, *_, base = await _start(hass, tmp_path, pary=rows)
    data = {"type": "new", "priority": "P1", "voivodeship_codes": ["30"]}
    for name, code in (("A-1", "3010062"), ("B-2", "3010053")):
        hass.bus.async_fire(
            "alarm_gov_pl_alert", {**base, **data, "identifier": name, "teryt": [code]}
        )
        await asyncio.sleep(2)
    assert len(radio) == 1
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_silence_is_sent_once_more(hass, tmp_path):
    """Bez powtórzeń idzie raz jeszcze, ale tylko na ten kanał i tylko pilne."""
    heard = {1: 0, 3: 2}

    def answer(data):
        found = {"entry_id": data["entry_id"], "send_id": f"n{len(radio)}"}
        channel = data["channel_idx"]
        hass.bus.async_fire(
            "meshcore_message_sent",
            {**found, "channel_idx": channel, "message": data["message"]},
        )
        # Przekaźniki odzywają się po chwili, a nie razem z nadaniem
        found["repeater_count"] = heard[channel]
        hass.loop.call_later(
            0.3, hass.bus.async_fire, "meshcore_delivery_update", found
        )

    row = {"obszar": "Kraków (1261)", "wysylanie": "od razu"}
    rows = [
        {**row, "kanal": name, "poziomy": ["P1", "P3"]} for name in ("Rodzina", "Dom")
    ]
    radio, times, phones, memory, _, base = await _start(
        hass, tmp_path, answer, odstep=2, pary=rows
    )

    async def report(wait, **data):
        before = len(radio)
        hass.bus.async_fire("alarm_gov_pl_alert", {**base, **data})
        await asyncio.sleep(wait)
        return [call.data["channel_idx"] for call in radio[before:]]

    assert await report(9, type="new", priority="P1", identifier="A-1") == [1, 3, 1]
    assert times[1] - times[0] >= 1.5
    assert times[2] - times[1] >= 1.5
    result = phones[-1].data["message"]
    assert "Rodzina: wysłano dwa razy, ale nie słychać powtórzeń" in result
    assert "Dom: usłyszały 2 przekaźniki" in result
    assert "Nadane prosto, bez kolejki czatu." in result
    # Mniej pilnego nie powtarzamy
    assert await report(9, type="new", priority="P3", identifier="B-2") == [1, 3]
    # Odwołanie jest równie ważne, a za drugim razem ktoś je powtarza
    hass.states.async_set(memory, "A1x:1:1")
    heard[1] = 0
    over = {"type": "cancelled", "priority": "P1", "original_identifier": "A-1"}
    assert await report(9, **over, identifier="C-3") == [1, 1]
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_through_the_chat_and_meshtastic(hass, tmp_path):
    """Z czatem wszystko idzie przez jego kolejkę. „Od razu” w Meshtastic tylko na kanał z własnym kluczem."""
    taken, kinds = [], []

    async def register(call):
        kinds.append(call.data["kinds"])
        return {"allowed": []}

    async def send(call):
        taken.append(dict(call.data))
        ident = f"c{len(taken)}"
        result = {"id": ident, "count": len(taken), "state": "delivered", "final": True}
        hass.loop.call_later(0.1, hass.bus.async_fire, "mesh_radio_chat_delivery", result)
        return {"id": ident, "state": "waiting"}

    for name, run in (("register_messages", register), ("send_message", send)):
        hass.services.async_register(
            "mesh_radio_chat", name, run, supports_response="optional"
        )

    class Client:
        async def async_get_channels(self):
            own = base64.b64encode(b"k" * 32).decode()
            return [
                {"index": 0, "role": "PRIMARY", "settings": {"psk": "AQ=="}},
                {"index": 1, "role": "SECONDARY", "settings": {"name": "Dom", "psk": own}},
            ]

        async def async_get_channel_ids(self):
            return {0: "LongFast"}

    node = MockConfigEntry(domain="meshtastic", state=ConfigEntryState.LOADED)
    node.add_to_hass(hass)
    node.runtime_data = SimpleNamespace(client=Client())
    row = {"obszar": "Kraków (1261)", "poziomy": ["P1"], "wysylanie": "od razu"}
    rows = [
        {**row, "kanal": "Rodzina"},
        {**row, "siec": "meshtastic", "kanal": "Dom"},
        {**row, "siec": "meshtastic", "kanal": "LongFast"},
    ]
    regions = [{"kanal": "Rodzina", "region": "pl"}]
    radio, _, phones, memory, _, base = await _start(
        hass, tmp_path, pary=rows, regiony=regions
    )
    assert [item["net"] for item in radio_rows(hass)] == [
        "meshcore",
        "meshtastic",
        "meshtastic",
    ]
    # Z ustawionym źródłem to stare zasady, więc bez przełączników, także po rozwinięciu schematu
    assert [item["switches"] for item in radio_rows(hass)] == [None, None, None]
    # Po tym numerze strona znajduje wiersz w automatyzacji
    assert [item["at"] for item in radio_rows(hass)] == [0, 1, 2]
    hass.bus.async_fire(
        "alarm_gov_pl_alert", {**base, "type": "new", "priority": "P1", "identifier": "A-1"}
    )
    await asyncio.sleep(2)
    assert radio == []
    found = {(item["network"], item["channel"], item.get("region")) for item in taken}
    assert found == {("meshcore", "Rodzina", "pl"), ("meshtastic", "Dom", None)}
    assert {item["kind"] for item in taken} == {"p1"}
    assert kinds[0]["p1"]["place"] == "urgent"
    assert hass.states.get(memory).state.startswith("A1x:1,101:")
    texts = [call.data["message"] for call in phones]
    assert any("Dom · Meshtastic: usłyszał" in text for text in texts)
    assert any("Przez kolejkę czatu." in text for text in texts)
    # Na kanał, który czyta każdy, jest pytanie
    titles = [
        action["title"]
        for call in phones
        for action in call.data.get("data", {}).get("actions", [])
    ]
    assert "Wyślij na LongFast · Meshtastic" in titles
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_only_meshtastic(hass, tmp_path):
    """Bez MeshCore pole z listą kanałów zostaje puste, a automatyzacja i tak się wczytuje."""
    *_, base = await _start(hass, tmp_path, lista_kanalow=[])
    assert hass.states.get("automation.radio").state == "on"
    hass.bus.async_fire(
        "alarm_gov_pl_alert", {**base, "type": "new", "priority": "P1", "identifier": "A-1"}
    )
    await asyncio.sleep(1)
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


class Loose(yaml.SafeLoader):
    """Rozumie znacznik !input."""


Loose.add_constructor("!input", lambda _loader, node: str(node.value))


async def test_official_short_text(hass):
    """W eter idzie krótki tekst urzędowy słowo w słowo, razem najwyżej 130 bajtów."""
    source = ROOT / "blueprints/automation/alarm_gov_pl/meshcore.yaml"
    steps = yaml.load(source.read_text("utf-8"), Loader=Loose)["actions"]
    text = next(
        s["variables"]["tekst"] for s in steps if "tekst" in s.get("variables", {})
    )
    end = "Zagrozenie z powietrza. Natychmiast schron sie w budynku, z dala od okien."
    base = {
        "type": "new",
        "priority": "P1",
        "headline": "Zagrożenie atakiem z powietrza",
        "area": "lubelskie (powiat zamojski, powiat Zamość)",
        "short_message": f"lubelskie (5 powiatow). {end}",
        "voivodeships": ["lubelskie"],
        "voivodeship_codes": ["06"],
        "scope": "wojewodztwo",
        "expires": "2099-12-28T02:42:00+00:00",
    }

    def render(**more):
        alert = base | more
        values = {
            "alert": alert,
            "odwolanie": alert["type"] == "cancelled",
            "pasuje": [],
        }
        found = Template(text, hass).async_render(values)
        assert len(found.encode()) <= 130
        return found

    assert render() == f"🔴P1 lubelskie (5 powiatow). {end} alarm.gov.pl"
    cancel = f"ODWOLANIE: lubelskie (5 powiatow). {end}"
    over = {"type": "cancelled", "original_headline": "Zagrożenie atakiem z powietrza"}
    assert render(**over, short_message=cancel) == f"✅{cancel} alarm.gov.pl"
    still = render(**over, short_message=cancel, still_priority="P1")
    assert still == f"🔴NADAL TRWA P1. {cancel}"
    # Tekst bez miejsca: obszar na początku, inaczej nie wiadomo, kogo dotyczy
    county = {"area": "powiat dębicki", "voivodeships": ["podkarpackie"]}
    wait = f"Uwaga! {end} Czekaj na odwolanie alarmu."
    assert render(**county, short_message=wait) == f"🔴P1 pow. debicki: {wait}"
    # Bez krótkiego tekstu, jak przy P3
    fire = {"priority": "P3", "headline": "Pożar składowiska", **county}
    found = render(**fire, short_message="")
    assert found.startswith("🟡P3 Pozar skladowiska. pow. debicki. alarm.gov.pl, do ")
    empty = {**over, "original_headline": "Pożar składowiska", **county}
    found = render(**empty, short_message="ODWOLANIE komunikatu.")
    assert found == "✅ODWOLANIE: Pozar skladowiska. pow. debicki. alarm.gov.pl"
    long = render(short_message="", headline="Bardzo długi tytuł " * 9)
    assert long.endswith("..")


async def test_changed_by_hand(hass):
    """Automatyzacja odłączona od schematu jest na stronie, a cudza nie."""
    event = {"trigger": "event", "event_type": "alarm_gov_pl_alert"}
    own = {"triggers": [event], "actions": []}
    alert = "{{ dict(trigger.event.data) }}"
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {"id": "1", "alias": "odłączona", **own, "variables": {"alert": alert, "dzwiek_iphone": "default"}},
                {"id": "2", "alias": "dom", **own, "variables": {"alert": alert, "plansza_czas": 30}},
                {"id": "3", "alias": "cudza", **own, "variables": {"alert": alert}},
            ]
        },
    )
    await hass.async_block_till_done()
    assert sorted(changed_by_hand(hass), key=lambda item: item["kind"]) == [
        {"entity_id": "automation.dom", "kind": "dom"},
        {"entity_id": "automation.odlaczona", "kind": "telefon"},
    ]
    assert radio_rows(hass) == []
