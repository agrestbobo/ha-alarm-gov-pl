"""Nieoficjalna integracja ostrzeżeń z alarm.gov.pl."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, SERVICE_TEST
from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .logic import EVENT_TYPES, LEVELS, TYPE_NEW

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
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Uruchom obserwację jednego obszaru."""
    coordinator = AlarmGovPlCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(async_at_started(hass, coordinator.async_start_events))
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Zatrzymaj obserwację."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Usuń zapamiętane komunikaty."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()


async def _async_reload(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Zastosuj zmienione opcje."""
    await hass.config_entries.async_reload(entry.entry_id)
