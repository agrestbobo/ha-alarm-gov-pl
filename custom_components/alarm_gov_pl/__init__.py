"""Nieoficjalna integracja ostrzeżeń z alarm.gov.pl."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .ack import async_get_acks
from .board import async_get_boards, async_setup_boards
from .colors import async_get_colors
from .const import (
    CONF_INTERVAL,
    DEFAULT_INTERVAL,
    DOMAIN,
    SERVICE_ACK,
    SERVICE_BOARD,
    SERVICE_RADIO,
    SERVICE_TEST,
)
from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .logic import EVENT_TYPES, LEVELS, TYPE_NEW
from .panel import async_setup_panel, async_update_panel
from .radio import async_get_radio

PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

TEST_SCHEMA = vol.Schema(
    {
        vol.Optional("obszar"): cv.string,
        vol.Optional("typ", default=TYPE_NEW): vol.In(EVENT_TYPES),
        vol.Optional("poziom", default="P4"): vol.In(LEVELS),
        vol.Optional("naglowek", default="próba powiadomienia"): vol.All(
            cv.string, vol.Length(max=120)
        ),
    }
)

ACK_SCHEMA = vol.Schema(
    {
        vol.Optional("identyfikator"): vol.All(cv.string, vol.Length(min=1, max=120)),
        vol.Optional("kto", default="ktoś"): vol.All(cv.string, vol.Length(max=60)),
        vol.Optional("wszystkie", default=False): cv.boolean,
    }
)

BOARD_SCHEMA = vol.Schema(
    {
        vol.Optional("identyfikator"): vol.All(cv.string, vol.Length(min=1, max=120)),
        vol.Optional("minuty", default=30): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=120)
        ),
    }
)

RADIO_SCHEMA = vol.Schema(
    {
        vol.Required("naglowek"): cv.string,
        vol.Required("kanaly"): vol.All(cv.ensure_list, [cv.string]),
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Zarejestruj akcję próbnego ostrzeżenia."""

    async def send_test(call: ServiceCall) -> None:
        wanted = call.data.get("obszar")
        entry = next(
            (
                entry
                for entry in hass.config_entries.async_entries(DOMAIN)
                if entry.state is ConfigEntryState.LOADED
                and wanted in (None, entry.entry_id)
            ),
            None,
        )
        if entry is None:
            raise ServiceValidationError("Ten obszar nie jest uruchomiony")
        entry.runtime_data.async_send_test(
            call.data["typ"], call.data["poziom"], call.data["naglowek"]
        )

    hass.services.async_register(DOMAIN, SERVICE_TEST, send_test, schema=TEST_SCHEMA)

    boards = await async_get_boards(hass)

    async def acknowledge(call: ServiceCall) -> None:
        # Bez identyfikatora wycisza wszystko, co zgłoszono w ostatniej godzinie.
        # Samo "ostatnie" mogłoby być z innego obszaru niż trwający alarm.
        wanted = call.data.get("identyfikator")
        identifiers = [wanted] if wanted else boards.async_recent()
        if not identifiers:
            raise ServiceValidationError("Nie ma ostrzeżenia do potwierdzenia")
        acks = await async_get_acks(hass)
        await acks.async_add(identifiers, call.data["kto"], call.data["wszystkie"])
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                entry.runtime_data.async_update_listeners()

    hass.services.async_register(DOMAIN, SERVICE_ACK, acknowledge, schema=ACK_SCHEMA)

    async def show_board(call: ServiceCall) -> None:
        identifier = call.data.get("identyfikator")
        if identifier is None:
            colors = await async_get_colors(hass)
            identifier = boards.async_sample(colors.colors["P1"])
        if boards.async_get(identifier) is None:
            raise ServiceValidationError("Nie znam takiego ostrzeżenia")
        boards.async_show(identifier, call.data["minuty"] * 60)

    hass.services.async_register(DOMAIN, SERVICE_BOARD, show_board, schema=BOARD_SCHEMA)

    radio = async_get_radio(hass)

    async def check_radio(call: ServiceCall) -> ServiceResponse:
        return radio.async_find(call.data["naglowek"], call.data["kanaly"])

    hass.services.async_register(
        DOMAIN,
        SERVICE_RADIO,
        check_radio,
        schema=RADIO_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    await async_get_acks(hass)
    await async_setup_boards(hass)
    await async_setup_panel(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Uruchom obserwację jednego obszaru."""
    coordinator = AlarmGovPlCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(
        coordinator.source.async_add_area(
            coordinator.async_refresh,
            entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
        )
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(async_at_started(hass, coordinator.async_start_events))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await async_update_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Zatrzymaj obserwację."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Usuń zapamiętane komunikaty."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
    await async_update_panel(hass, removed=entry.entry_id)


async def _async_reload(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Zastosuj zmienione opcje."""
    await hass.config_entries.async_reload(entry.entry_id)
