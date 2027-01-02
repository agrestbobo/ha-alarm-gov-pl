"""Nieoficjalna integracja ostrzeżeń z alarm.gov.pl."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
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
    SERVICE_ALARM,
    SERVICE_BOARD,
    SERVICE_RADIO,
    SERVICE_READING,
    SERVICE_TEST,
)
from .coordinator import AlarmGovPlConfigEntry, AlarmGovPlCoordinator
from .czytanie import async_get_reading, async_own_phones
from .domownicy import async_setup_household
from .kopie import Copies
from .logic import EVENT_TYPES, LEVELS, TYPE_NEW, accepts
from .osoby import async_setup_people
from .panel import (
    COPIES,
    async_current_settings,
    async_setup_panel,
    async_update_panel,
)
from .radio import async_get_radio
from .radiowe import async_setup_sending
from .stan import METER
from .wykaz import async_setup_register
from .zasob import async_add_resource, async_remove_resource

PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR]

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

TEST_SCHEMA = vol.Schema(
    {
        vol.Optional("obszar"): cv.string,
        vol.Optional("typ", default=TYPE_NEW): vol.In(EVENT_TYPES),
        vol.Optional("poziom", default="P4"): vol.In(LEVELS),
        vol.Optional("naglowek", default="powiadomienie testowe"): vol.All(
            cv.string, vol.Length(max=120)
        ),
    }
)

ACK_SCHEMA = vol.Schema(
    {
        vol.Optional("identyfikator"): vol.All(cv.string, vol.Length(min=1, max=120)),
        vol.Optional("kto", default="ktoś"): vol.All(cv.string, vol.Length(max=60)),
        vol.Optional("wszystkie", default=False): cv.boolean,
        vol.Optional("moje", default=False): cv.boolean,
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

READING_SCHEMA = vol.Schema(
    {
        vol.Required("telefon"): cv.string,
        vol.Required("identyfikator"): cv.string,
        vol.Required("krok"): vol.In(("poczatek", "powtorka", "czytanie", "koniec")),
        vol.Optional("poziom", default="P1"): cv.string,
        vol.Optional("sekundy", default=0): vol.All(
            vol.Coerce(float), vol.Range(min=0, max=400)
        ),
        vol.Optional("zastepuje", default=""): vol.Any(None, cv.string),
        vol.Optional("urzadzenia", default=list): vol.All(cv.ensure_list, [cv.string]),
    }
)
RADIO_SCHEMA = vol.Schema(
    {
        vol.Required("naglowek"): cv.string,
        vol.Required("kanaly"): vol.All(cv.ensure_list, [cv.string]),
    }
)


ALARM_SCHEMA = vol.Schema(
    {
        vol.Required("identyfikator"): cv.string,
        vol.Required("od"): vol.Coerce(float),
        vol.Required("obszary"): cv.entity_ids,
        vol.Optional("zasady", default=list): [dict],
        vol.Required("poziomy"): vol.All(cv.ensure_list, [vol.In(LEVELS)]),
        vol.Optional("proby", default=False): cv.boolean,
        vol.Optional("cwiczenia", default=False): cv.boolean,
        vol.Optional("kolejka", default=""): vol.In(("", "czekaj", "dalej")),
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

    @callback
    def refresh() -> None:
        """Lista potwierdzeń na stronie."""
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                entry.runtime_data.async_update_listeners()

    async def acknowledge(call: ServiceCall) -> None:
        # Bez identyfikatora wycisza wszystko, co zgłoszono w ostatniej godzinie.
        # Samo "ostatnie" mogłoby być z innego obszaru niż trwający alarm.
        wanted = call.data.get("identyfikator")
        if call.data["moje"]:
            own = async_own_phones(hass, call.context.user_id)
            found = [
                item
                for item in async_get_reading(hass).ringing(own)
                if wanted in (None, item[1])
            ]
            if not found:
                raise ServiceValidationError("Na Twoim telefonie nic teraz nie dzwoni")
            await (await async_get_acks(hass)).async_add(
                [identifier for _, identifier in found],
                call.data["kto"],
                False,
                [phone for phone, _ in found],
            )
            refresh()
            return
        identifiers = [wanted] if wanted else boards.async_recent()
        if not identifiers:
            raise ServiceValidationError("Nie ma ostrzeżenia do potwierdzenia")
        acks = await async_get_acks(hass)
        await acks.async_add(identifiers, call.data["kto"], call.data["wszystkie"])
        refresh()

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

    async def alarm_state(call: ServiceCall) -> ServiceResponse:
        registry = er.async_get(hass)
        entries = {
            entity.config_entry_id
            for entity_id in call.data["obszary"]
            if (entity := registry.async_get(entity_id))
        }
        rules = [
            (entity.config_entry_id, rule)
            for rule in call.data["zasady"]
            if (entity := registry.async_get(str(rule.get("obszar"))))
        ]
        levels = call.data["poziomy"]

        def concerns(alert: dict[str, Any]) -> bool:
            if not call.data["zasady"]:
                return bool(entries & set(alert["entries"]))
            found = alert.get("relations", {})
            return any(
                entry in alert["entries"] and accepts(rule, found.get(entry, ""))
                for entry, rule in rules
            )

        def wanted(alert: dict[str, Any]) -> bool:
            # Te same warunki, od których zaczyna się alarm w schemacie
            if alert.get("test"):
                return call.data["proby"] and alert["priority"] in levels
            return (
                concerns(alert)
                and (alert["priority"] in levels or alert["priority"] not in LEVELS)
                and (call.data["cwiczenia"] or not alert.get("exercise"))
            )

        acked = (await async_get_acks(hass)).at_home()
        try:
            state, alert = boards.async_next(
                call.data["identyfikator"],
                call.data["od"],
                wanted,
                acked,
                call.data["kolejka"],
            )
        except Exception:
            # Błąd nie może uciszyć syreny. Alarm trwa, dopóki ktoś go nie wyciszy
            _LOGGER.exception("Nie wiadomo, co dalej z alarmem w domu, więc trwa")
            over = call.data["identyfikator"] in acked
            state, alert = "koniec" if over else "trwa", {}
        return {"stan": state, "alert": alert}

    hass.services.async_register(
        DOMAIN,
        SERVICE_ALARM,
        alarm_state,
        schema=ALARM_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )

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

    async_setup_sending(hass)

    async def queue(call: ServiceCall) -> ServiceResponse:
        reading, data = async_get_reading(hass), call.data
        phone, identifier = data["telefon"], data["identyfikator"]
        if data["krok"] == "poczatek":
            reading.devices(phone, data["urzadzenia"])
            result = reading.start(
                phone,
                identifier,
                data["poziom"],
                data["sekundy"],
                data["zastepuje"] or "",
            )
            reading.changed()
            return result
        if data["krok"] == "powtorka":
            return reading.again(phone, identifier, data["sekundy"])
        if data["krok"] == "czytanie":
            return reading.mine(phone, identifier)
        result = reading.stop(phone, identifier)
        reading.changed()
        return result

    hass.services.async_register(
        DOMAIN,
        SERVICE_READING,
        queue,
        schema=READING_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    await async_get_acks(hass)
    copies = hass.data[COPIES] = Copies(hass)
    await copies.async_start(await async_current_settings(hass))
    await async_setup_boards(hass)
    await async_setup_panel(hass)
    await async_setup_people(hass)
    await async_setup_household(hass)
    await async_setup_register(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Uruchom obserwację jednego obszaru."""
    coordinator = AlarmGovPlCoordinator(hass, entry)
    await METER.setup(hass, coordinator.async_config_entry_first_refresh())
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
    await async_add_resource(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> bool:
    """Zatrzymaj obserwację."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Usuń zapamiętane komunikaty."""
    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
    await async_update_panel(hass, removed=entry.entry_id)
    others = hass.config_entries.async_entries(DOMAIN)
    if all(other.entry_id == entry.entry_id for other in others):
        await async_remove_resource(hass)


async def _async_reload(hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
    """Zastosuj zmienione opcje."""
    await hass.config_entries.async_reload(entry.entry_id)
