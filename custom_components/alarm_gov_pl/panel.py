"""Widok „Alerty” w menu bocznym i dane, których potrzebuje."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AlarmGovPlClient, AlarmGovPlError
from .const import CONF_PANEL, DOMAIN, PANEL_URL, VERSION

_REGISTERED = f"{DOMAIN}_panel"


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Udostępnij plik widoku i polecenie pobierające pełną treść."""
    path = Path(__file__).parent / "frontend" / "panel.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"/{DOMAIN}/panel.js", str(path), False)]
    )
    websocket_api.async_register_command(hass, _ws_details)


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
    client = AlarmGovPlClient(async_get_clientsession(hass))
    try:
        data = await client.details(msg["identifier"])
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
