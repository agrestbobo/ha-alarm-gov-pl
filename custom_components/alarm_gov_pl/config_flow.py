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
    CONF_HAZARDS,
    CONF_HISTORY_DAYS,
    CONF_HISTORY_EXERCISES,
    CONF_HISTORY_MAX,
    CONF_INTERVAL,
    CONF_MAX_AGE,
    CONF_MIN_LEVEL,
    CONF_PANEL,
    CONF_TERYT,
    DEFAULT_EXERCISES,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_HISTORY_MAX,
    DEFAULT_INTERVAL,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_LEVEL,
    DOMAIN,
    MIN_INTERVAL,
    WHOLE_COUNTRY,
)
from .logic import CITY_COUNTIES, HAZARDS
from .panel import async_sync_option, panel_wanted

CONF_VOIVODESHIP = "wojewodztwo"
CONF_COUNTY = "powiat"
CONF_COMMUNE = "gmina"

COMMUNE_KINDS = {"1": "miasto", "2": "gmina wiejska", "3": "gmina miejsko-wiejska"}


def _select(options: dict[str, str], multiple: bool = False) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[SelectOptionDict(value=k, label=v) for k, v in options.items()],
            mode=SelectSelectorMode.DROPDOWN,
            multiple=multiple,
        )
    )


def _slider(low: int, high: int, step: int, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=low,
            max=high,
            step=step,
            unit_of_measurement=unit,
            mode=NumberSelectorMode.SLIDER,
        )
    )


def _pretty(name: str) -> str:
    """POWIAT KRAKOWSKI -> powiat krakowski."""
    return name.lower()


def _commune(code: str, name: str) -> str:
    """GMINA KRZESZOWICE -> Krzeszowice (gmina miejsko-wiejska)."""
    first, _, rest = name.partition(" ")
    short = (rest if first in ("GMINA", "MIASTO") and rest else name).title()
    kind = COMMUNE_KINDS.get(code[-1:])
    return f"{short} ({kind})" if kind else short


class AlarmGovPlConfigFlow(ConfigFlow, domain=DOMAIN):
    """Dodawanie obszaru."""

    VERSION = 1

    def __init__(self) -> None:
        """Przygotuj dane między krokami."""
        self._voivodeships: dict[str, str] = {}
        self._counties: dict[str, str] = {}
        self._voivodeship = ""
        self._area: dict[str, str] = {}
        self._county = ""
        self._communes: dict[str, str] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Zwróć ekran opcji."""
        return AlarmGovPlOptionsFlow()

    async def _finish(self, teryt: str, area: str) -> ConfigFlowResult:
        await self.async_set_unique_id(teryt)
        self._abort_if_unique_id_configured()
        self._area = {CONF_TERYT: teryt, CONF_AREA: area}
        # O widok pytamy raz, przy pierwszym obszarze
        if not self._async_current_entries():
            return await self.async_step_widok()
        return self.async_create_entry(
            title=area,
            data=self._area,
            options={CONF_PANEL: panel_wanted(self.hass)},
        )

    async def async_step_widok(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Czy dodać gotowy widok do menu bocznego."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._area[CONF_AREA], data=self._area, options=user_input
            )
        return self.async_show_form(
            step_id="widok",
            data_schema=vol.Schema(
                {vol.Required(CONF_PANEL, default=True): BooleanSelector()}
            ),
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
            self._county = code
            client = AlarmGovPlClient(async_get_clientsession(self.hass))
            try:
                communes = await client.communes(code)
            except AlarmGovPlError:
                communes = {}
            # Miasto na prawach powiatu to jedna gmina, nie ma z czego wybierać
            if len(communes) < 2:
                return await self._finish(code, self._counties[code])
            self._communes = {k: _commune(k, v) for k, v in communes.items()}
            return await self.async_step_gmina()

        options = {self._voivodeship: f"całe {whole}"}
        # Miasta na początku, bo łatwo ich nie zauważyć za długą listą powiatów
        options.update(
            sorted(self._counties.items(), key=lambda i: i[0] not in CITY_COUNTIES)
        )
        return self.async_show_form(
            step_id="powiat",
            data_schema=vol.Schema({vol.Required(CONF_COUNTY): _select(options)}),
        )

    async def async_step_gmina(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Wybór gminy albo całego powiatu."""
        whole = self._counties[self._county]
        if user_input is not None:
            code = user_input[CONF_COMMUNE]
            return await self._finish(code, self._communes.get(code, whole))

        options = {self._county: f"cały {whole}"} | self._communes
        return self.async_show_form(
            step_id="gmina",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COMMUNE, default=self._county): _select(options),
                }
            ),
        )


class AlarmGovPlOptionsFlow(OptionsFlow):
    """Poziom, ćwiczenia i częstotliwość."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pokaż i zapisz opcje."""
        if user_input is not None:
            for key in (
                CONF_INTERVAL,
                CONF_MAX_AGE,
                CONF_HISTORY_DAYS,
                CONF_HISTORY_MAX,
            ):
                user_input[key] = int(user_input[key])
            async_sync_option(self.hass, self.config_entry, user_input[CONF_PANEL])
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
                    vol.Optional(
                        CONF_HAZARDS, default=options.get(CONF_HAZARDS, [])
                    ): _select(HAZARDS, multiple=True),
                    vol.Required(
                        CONF_EXERCISES,
                        default=options.get(CONF_EXERCISES, DEFAULT_EXERCISES),
                    ): BooleanSelector(),
                    vol.Required(
                        CONF_HISTORY_DAYS,
                        default=options.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS),
                    ): _slider(1, 90, 1, "dni"),
                    vol.Required(
                        CONF_HISTORY_MAX,
                        default=options.get(CONF_HISTORY_MAX, DEFAULT_HISTORY_MAX),
                    ): _slider(10, 200, 10, "szt."),
                    vol.Required(
                        CONF_HISTORY_EXERCISES,
                        default=options.get(CONF_HISTORY_EXERCISES, False),
                    ): BooleanSelector(),
                    vol.Required(
                        CONF_INTERVAL,
                        default=options.get(CONF_INTERVAL, DEFAULT_INTERVAL),
                    ): _slider(MIN_INTERVAL, 300, 10, "s"),
                    vol.Required(
                        CONF_MAX_AGE,
                        default=options.get(CONF_MAX_AGE, DEFAULT_MAX_AGE),
                    ): _slider(2, 30, 1, "min"),
                    vol.Required(
                        CONF_PANEL, default=options.get(CONF_PANEL, False)
                    ): BooleanSelector(),
                }
            ),
        )
