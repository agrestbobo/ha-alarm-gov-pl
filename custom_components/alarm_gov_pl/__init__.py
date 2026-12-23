"""Nieoficjalna integracja ostrzeżeń z alarm.gov.pl."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]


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
