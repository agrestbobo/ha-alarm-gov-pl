"""Widok „Alerty” w menu bocznym i dane, których potrzebuje."""

from __future__ import annotations

from pathlib import Path
import time
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import AlarmGovPlError
from .board import async_get_boards
from .colors import async_get_colors
from .const import CONF_PANEL, DOMAIN, PANEL_URL, VERSION
from .domownicy import async_get_household
from .logic import LEVELS
from .kalibracja import async_get_pace, async_setup_pace
from .obszary import async_get_areas
from .osoby import async_get_people
from .source import async_get_source
from .stan import async_usage
from .zasob import async_serve_card

_REGISTERED = f"{DOMAIN}_panel"
COPIES = f"{DOMAIN}_kopie"


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Udostępnij widok, dźwięki i polecenie pobierające pełną treść."""
    path = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}", str(path), False)]
    )
    for script in ("plansza", "karta", "mapa", "menu", "odswiez"):
        frontend.add_extra_js_url(hass, f"/{DOMAIN}/{script}.js?v={VERSION}")
    await async_serve_card(hass)
    websocket_api.async_register_command(hass, _ws_version)
    websocket_api.async_register_command(hass, _ws_usage)
    websocket_api.async_register_command(hass, _ws_details)
    websocket_api.async_register_command(hass, _ws_colors)
    websocket_api.async_register_command(hass, _ws_set_colors)
    websocket_api.async_register_command(hass, _ws_areas)
    websocket_api.async_register_command(hass, _ws_copies)
    websocket_api.async_register_command(hass, _ws_restore)
    async_setup_pace(hass)


def panel_wanted(hass: HomeAssistant, removed: str | None = None) -> bool:
    """Widok jest jeden, wspólny dla wszystkich obszarów."""
    return any(
        entry.options.get(CONF_PANEL)
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.disabled_by is None and entry.entry_id != removed
    )


async def async_update_panel(hass: HomeAssistant, removed: str | None = None) -> None:
    """Dodaj albo usuń widok zgodnie z opcją."""
    wanted = panel_wanted(hass, removed)
    if wanted and not hass.data.get(_REGISTERED):
        hass.data[_REGISTERED] = True
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL,
            webcomponent_name="alarm-gov-pl-panel",
            sidebar_title="Alerty",
            sidebar_icon="mdi:shield-alert",
            module_url=f"/{DOMAIN}/panel.js?v={VERSION}",
            embed_iframe=False,
            require_admin=False,
        )
    elif not wanted and hass.data.get(_REGISTERED):
        hass.data[_REGISTERED] = False
        frontend.async_remove_panel(hass, PANEL_URL)


@callback
def async_sync_option(hass: HomeAssistant, source: ConfigEntry, value: bool) -> None:
    """Opcja widoku ma być taka sama w każdym obszarze."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if (
            entry.entry_id != source.entry_id
            and bool(entry.options.get(CONF_PANEL)) != value
        ):
            hass.config_entries.async_update_entry(
                entry, options={**entry.options, CONF_PANEL: value}
            )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/details",
        vol.Required("identifier"): vol.All(str, vol.Length(max=120)),
    }
)
@websocket_api.async_response
async def _ws_details(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Pełna treść komunikatu z historii."""
    try:
        data = await async_get_source(hass).details(msg["identifier"])
    except AlarmGovPlError as err:
        connection.send_error(msg["id"], "unavailable", str(err))
        return
    connection.send_result(
        msg["id"],
        {
            key: data.get(key)
            for key in (
                "description",
                "instruction",
                "senderName",
                "areaDesc",
                "effectiveAt",
                "expiresAt",
                "event",
            )
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/areas"})
@websocket_api.async_response
async def _ws_areas(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Obszary do wyboru w schemacie MeshCore."""
    connection.send_result(msg["id"], (await async_get_areas(hass)).async_options())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/version"})
@callback
def _ws_version(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Strona otwarta przed aktualizacją pozna po tym, że trzeba ją odświeżyć."""
    connection.send_result(msg["id"], {"version": VERSION})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/colors"})
@websocket_api.async_response
async def _ws_colors(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Kolory poziomów."""
    connection.send_result(msg["id"], (await async_get_colors(hass)).colors)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_colors",
        vol.Required("colors"): {
            vol.In(LEVELS): vol.All(str, vol.Match(r"^#[0-9a-fA-F]{6}$"))
        },
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set_colors(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz kolory. Pusty słownik przywraca domyślne."""
    colors = await async_get_colors(hass)
    await colors.async_set(msg["colors"])
    connection.send_result(msg["id"], colors.colors)


async def async_current_settings(hass: HomeAssistant) -> dict[str, Any] | None:
    """Opcje obszarów, kolory i ekrany. None, gdy nie ma jeszcze żadnego obszaru."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        return None
    boards = await async_get_boards(hass)
    return {
        "options": {entry.entry_id: dict(entry.options) for entry in entries},
        "colors": (await async_get_colors(hass)).colors,
        "users": boards.users,
        "blocked": boards.blocked,
        "mine": (await async_get_people(hass)).settings(),
        "household": (await async_get_household(hass)).settings(),
        "pace": (await async_get_pace(hass)).settings,
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/usage"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_usage(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Karta „Stan integracji”."""
    source, day = async_get_source(hass), time.time() - 86400
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    connection.send_result(
        msg["id"],
        {
            **await async_usage(hass),
            "good": source.good,
            "failed": sum(at > day for at in source.failed),
            "areas": len(entries),
            "history": sum(entry.runtime_data.kept for entry in entries),
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/copies"})
@websocket_api.require_admin
@callback
def _ws_copies(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Kopie ustawień sprzed aktualizacji."""
    connection.send_result(msg["id"], hass.data[COPIES].listed())


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/restore", vol.Required("at"): vol.Coerce(float)}
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_restore(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Przywróć ustawienia. Obszarów nie dodaje ani nie usuwa."""
    now = await async_current_settings(hass)
    data = await hass.data[COPIES].async_take(msg["at"], now or {})
    if data is None:
        connection.send_error(msg["id"], "not_found", "Nie ma takiej kopii")
        return
    await (await async_get_colors(hass)).async_set(data.get("colors", {}))
    boards = await async_get_boards(hass)
    await boards.async_set_users(data.get("users", []))
    await boards.async_set_blocked(data.get("blocked", []))
    if "pace" in data:
        await (await async_get_pace(hass)).async_set(data["pace"])
    if "household" in data:
        await (await async_get_household(hass)).async_restore(data["household"])
    if "mine" in data:
        await (await async_get_people(hass)).async_restore(data["mine"])
    for entry in hass.config_entries.async_entries(DOMAIN):
        options = data.get("options", {}).get(entry.entry_id)
        if options is not None and options != dict(entry.options):
            hass.config_entries.async_update_entry(entry, options=options)
    connection.send_result(msg["id"], hass.data[COPIES].listed())
