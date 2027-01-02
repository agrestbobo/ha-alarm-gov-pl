"""Akcje dla schematu „na kanały radiowe”: lista kanałów i nadanie ostrzeżenia."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, SERVICE_CHANNELS, SERVICE_SEND
from .logic import LEVELS
from .nadawanie import NETS, Place, Sender, async_meshtastic_channels
from .radio import async_get_radio

_SENDER = f"{DOMAIN}_nadawanie"
MESH = " · Meshtastic"  # tym kończy się w schemacie nazwa kanału z tej sieci
_FIRST = 100  # numery kanałów MeshCore są mniejsze, więc się nie pomylą
# Bezpośrednie zagrożenie i ostrzeżenia nad rozmowami, informacje na końcu
KINDS = {
    "p1": {"name": "P1, alarm", "place": "urgent"},
    "p2": {"name": "P2, ostrzeżenie", "place": "urgent"},
    "p3": {"name": "P3, uwaga", "place": "normal"},
    "p4": {"name": "P4, informacja", "place": "low"},
}
SEND_SCHEMA = vol.Schema(
    {
        vol.Required("tresc"): vol.All(cv.string, vol.Length(min=1, max=200)),
        vol.Required("kanaly"): vol.All(
            cv.ensure_list,
            [
                {
                    vol.Required("numer"): vol.Coerce(int),
                    vol.Required("nazwa"): cv.string,
                    vol.Optional("region", default=""): cv.string,
                }
            ],
        ),
        vol.Optional("poziom", default="P4"): vol.In(LEVELS),
        vol.Optional("odstep", default=20): vol.All(
            vol.Coerce(float), vol.Range(min=0, max=60)
        ),
        vol.Optional("wezel", default=""): vol.Any(None, cv.string),
    }
)


async def async_mesh(hass: HomeAssistant) -> dict[int, Place]:
    """Kanały Meshtastic z numerami od 100, w drugim węźle od 200. Ta sama nazwa w drugim węźle to ten sam kanał."""
    found: dict[int, Place] = {}
    nodes: list[str] = []
    for place in await async_meshtastic_channels(hass):
        if place.entry not in nodes:
            nodes.append(place.entry)
        # Numer zostaje w pamięci schematu do odwołania, więc nie może zależeć od innych kanałów
        number = _FIRST * (nodes.index(place.entry) + 1) + (place.number or 0)
        if place.name not in (item.name for item in found.values()):
            found[number] = place
    async_get_radio(hass).mesh = {
        (place.entry, place.number): f"{place.name}{MESH}" for place in found.values()
    }
    return found


def async_setup_sending(hass: HomeAssistant) -> None:
    """Zarejestruj akcje i zgłoś się do czatu."""
    sender = Sender(hass, DOMAIN, "Ostrzeżenia dla Polski", KINDS)

    async def channels(_call: ServiceCall) -> ServiceResponse:
        found = await async_mesh(hass)
        return {
            "kanaly": [f"{item.name}{MESH} ({number})" for number, item in found.items()],
            "prywatne": [
                f"{item.name}{MESH}".lower() for item in found.values() if not item.open
            ],
        }

    async def send(call: ServiceCall) -> ServiceResponse:
        rows, places, results = call.data["kanaly"], [], {}
        mesh = (
            await async_mesh(hass) if any(row["numer"] >= _FIRST for row in rows) else {}
        )
        for row in rows:
            number = row["numer"]
            if number < _FIRST:
                places.append(
                    (
                        number,
                        Place(
                            "meshcore",
                            row["nazwa"],
                            number=number,
                            entry=call.data["wezel"] or "",
                            region=row["region"],
                        ),
                    )
                )
                continue
            # Numer mógł się zmienić, a nazwa zostaje
            name = row["nazwa"].removesuffix(MESH).lower()
            place = next((i for i in mesh.values() if i.name.lower() == name), None)
            if place is None:
                results[f"k{number}"] = ["", 0, True, "no_channel"]
            else:
                places.append((number, place))
        done = await sender.async_send(
            [place for _, place in places],
            call.data["tresc"],
            call.data["poziom"].lower(),
            call.data["odstep"],
        )
        for (number, _), result in zip(places, done, strict=True):
            # Bez numeru wysyłki i bez powodu nie wiadomo, czy wyszło, więc nie ma wpisu
            if result.sent or result.reason:
                results[f"k{number}"] = [
                    result.sent,
                    result.count,
                    result.done,
                    "" if result.sent else result.reason,
                ]
        ways = {result.queued for result in done}
        way = "" if not ways else "obie" if len(ways) > 1 else "kolejka" if ways.pop() else "prosto"
        return {"wyniki": results, "droga": way}

    hass.services.async_register(
        DOMAIN, SERVICE_CHANNELS, channels, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND,
        send,
        schema=SEND_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.data[_SENDER] = sender
    websocket_api.async_register_command(hass, _ws_mesh)
    websocket_api.async_register_command(hass, _ws_rows)
    websocket_api.async_register_command(hass, _ws_changed)
    sender.async_start()


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/mesh_channels"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_mesh(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Kanały Meshtastic do list wyboru. Z własnym kluczem są prywatne."""
    found = await async_mesh(hass)
    connection.send_result(
        msg["id"], [{"name": item.name, "open": item.open} for item in found.values()]
    )


def radio_rows(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Wiersze „Co na jaki kanał” ze wszystkich automatyzacji tego schematu."""
    found = []
    for entity in getattr(hass.data.get("automation"), "entities", None) or ():
        if not (getattr(entity, "referenced_blueprint", None) or "").endswith(
            "meshcore.yaml"
        ):
            continue
        config = getattr(entity, "raw_config", None) or {}
        inputs = config.get("use_blueprint", {}).get("input", {})
        # Home Assistant rozwija schemat, więc pola bywają tylko w zmiennych
        filled = {**config.get("variables", {}), **inputs}
        rows = filled.get("pary")
        for at, row in enumerate(rows if isinstance(rows, list) else ()):
            if not isinstance(row, dict) or not row.get("obszar") or not row.get("kanal"):
                continue
            net = row.get("siec") if row.get("siec") in NETS else "meshcore"
            found.append(
                {
                    "id": str(entity.unique_id or ""),
                    "at": at,
                    "area": str(row["obszar"]),
                    "net": net,
                    "channel": str(row["kanal"]),
                    "levels": [str(level) for level in row.get("poziomy") or []],
                    "how": str(row.get("wysylanie") or "pytaj"),
                    # Przy starych zasadach przełączników nie ma
                    "switches": None
                    if filled.get("zrodlo")
                    else {
                        name: bool(row[name])
                        for name in ("powiat", "wojewodztwo", "kraj", "czesc")
                        if name in row
                    },
                }
            )
    return found


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/radio_rows"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_rows(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Podgląd wierszy w Ustawieniach i stan kolejki czatu."""
    queue = await hass.data[_SENDER].async_state()
    connection.send_result(msg["id"], {"rows": radio_rows(hass), "queue": queue})


# Po „Przejmij kontrolę” automatyzacja nie ma już schematu, ale zostają jej zmienne
_MARKS = {"telefon": "dzwiek_iphone", "dom": "plansza_czas", "meshcore": "pary"}


def changed_by_hand(hass: HomeAssistant) -> list[dict[str, str]]:
    """Automatyzacje odłączone od schematu. Strona ich nie ustawia, tylko pokazuje."""
    found = []
    for entity in getattr(hass.data.get("automation"), "entities", None) or ():
        if getattr(entity, "referenced_blueprint", None):
            continue
        config = getattr(entity, "raw_config", None) or {}
        names = config.get("variables")
        if not isinstance(names, dict) or "alert" not in names:
            continue
        kind = next((kind for kind, mark in _MARKS.items() if mark in names), None)
        if kind:
            found.append({"entity_id": entity.entity_id, "kind": kind})
    return found


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/changed_by_hand"})
@websocket_api.require_admin
@callback
def _ws_changed(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Automatyzacje zmienione ręcznie."""
    connection.send_result(msg["id"], changed_by_hand(hass))
