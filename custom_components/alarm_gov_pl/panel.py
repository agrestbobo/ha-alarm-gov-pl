"""Widok „Alerty” w menu bocznym i dane, których potrzebuje."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

from .api import AlarmGovPlError
from .colors import async_get_colors
from .const import CONF_PANEL, DOMAIN, PANEL_URL, VERSION
from .logic import LEVELS
from .obszary import async_get_areas
from .source import async_get_source

_REGISTERED = f"{DOMAIN}_panel"


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Udostępnij widok, dźwięki i polecenie pobierające pełną treść."""
    path = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}", str(path), False)]
    )
    for script in ("plansza", "karta", "mapa"):
        frontend.add_extra_js_url(hass, f"/{DOMAIN}/{script}.js?v={VERSION}")
    websocket_api.async_register_command(hass, _ws_details)
    websocket_api.async_register_command(hass, _ws_colors)
    websocket_api.async_register_command(hass, _ws_set_colors)
    websocket_api.async_register_command(hass, _ws_areas)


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
