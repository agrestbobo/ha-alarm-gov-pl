"""Konfiguracja z ekranu: województwo, powiat i opcje."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import AlarmGovPlClient, AlarmGovPlError
from .const import (
    CONF_AREA,
    CONF_EXERCISES,
    CONF_INTERVAL,
    CONF_MAX_AGE,
    CONF_MIN_LEVEL,
    CONF_TERYT,
    DEFAULT_EXERCISES,
    DEFAULT_INTERVAL,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_LEVEL,
    DOMAIN,
    WHOLE_COUNTRY,
)
from .logic import CITY_COUNTIES

CONF_VOIVODESHIP = "wojewodztwo"
CONF_COUNTY = "powiat"


def _select(options: dict[str, str]) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[SelectOptionDict(value=k, label=v) for k, v in options.items()],
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


def _pretty(name: str) -> str:
    """POWIAT POZNAŃSKI -> powiat poznański."""
    return name.lower()


class AlarmGovPlConfigFlow(ConfigFlow, domain=DOMAIN):
    """Dodawanie obszaru."""

    VERSION = 1

    def __init__(self) -> None:
        """Przygotuj dane między krokami."""
        self._voivodeships: dict[str, str] = {}
        self._counties: dict[str, str] = {}
        self._voivodeship = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Zwróć ekran opcji."""
        return AlarmGovPlOptionsFlow()

    async def _finish(self, teryt: str, area: str) -> ConfigFlowResult:
        await self.async_set_unique_id(teryt)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=area, data={CONF_TERYT: teryt, CONF_AREA: area}
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Wybór województwa albo całego kraju."""
        client = AlarmGovPlClient(async_get_clientsession(self.hass))
        if user_input is not None:
            code = user_input[CONF_VOIVODESHIP]
            if code == WHOLE_COUNTRY:
                return await self._finish(WHOLE_COUNTRY, "cała Polska")
            self._voivodeship = code
            try:
                counties = await client.counties(code)
            except AlarmGovPlError:
                return self.async_abort(reason="cannot_connect")
            cities = {k: v for k, v in CITY_COUNTIES.items() if k[:2] == code}
            self._counties = {k: _pretty(v) for k, v in counties.items()} | cities
            return await self.async_step_powiat()

        try:
            self._voivodeships = await client.voivodeships()
        except AlarmGovPlError:
            return self.async_abort(reason="cannot_connect")
        options = {k: _pretty(v) for k, v in self._voivodeships.items()}
        options[WHOLE_COUNTRY] = "cała Polska"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_VOIVODESHIP): _select(options)}),
        )

    async def async_step_powiat(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Wybór powiatu albo całego województwa."""
        whole = _pretty(self._voivodeships[self._voivodeship])
        if user_input is not None:
            code = user_input[CONF_COUNTY]
            if code == self._voivodeship:
                return await self._finish(code, whole)
            return await self._finish(code, self._counties[code])

        options = {self._voivodeship: f"całe {whole}"}
        # Miasta na początku, bo łatwo ich nie zauważyć za długą listą powiatów
        options.update(
            sorted(self._counties.items(), key=lambda i: i[0] not in CITY_COUNTIES)
        )
        return self.async_show_form(
            step_id="powiat",
            data_schema=vol.Schema({vol.Required(CONF_COUNTY): _select(options)}),
        )


class AlarmGovPlOptionsFlow(OptionsFlow):
    """Poziom, ćwiczenia i częstotliwość."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pokaż i zapisz opcje."""
        if user_input is not None:
            for key in (CONF_INTERVAL, CONF_MAX_AGE):
                user_input[key] = int(user_input[key])
            return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MIN_LEVEL,
                        default=options.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL),
                    ): _select(
                        {
                            "P1": "tylko P1 (alarm)",
                            "P2": "P1 i P2",
                            "P3": "P1, P2 i P3",
                            "P4": "wszystkie (P1–P4)",
                        }
                    ),
                    vol.Required(
                        CONF_EXERCISES,
                        default=options.get(CONF_EXERCISES, DEFAULT_EXERCISES),
                    ): BooleanSelector(),
                    vol.Required(
                        CONF_INTERVAL,
                        default=options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=30,
                            max=300,
                            step=10,
                            unit_of_measurement="s",
                            mode=NumberSelectorMode.SLIDER,
                        )
                    ),
                    vol.Required(
                        CONF_MAX_AGE,
                        default=options.get(CONF_MAX_AGE, DEFAULT_MAX_AGE),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=2,
                            max=30,
                            step=1,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.SLIDER,
                        )
                    ),
                }
            ),
        )
