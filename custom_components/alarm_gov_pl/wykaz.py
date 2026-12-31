"""Czy obserwowane obszary nadal są w wykazie alarm.gov.pl. Gminy zmieniają się zwykle 1 stycznia."""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime, timedelta
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import AlarmGovPlError
from .const import CONF_AREA, CONF_TERYT, DOMAIN, WHOLE_COUNTRY
from .logic import CITY_COUNTIES, area_name
from .osoby import async_get_people
from .source import async_get_source

_LOGGER = logging.getLogger(__name__)
_DATA = f"{DOMAIN}_wykaz"
_TICK = timedelta(hours=6)
_EVERY = timedelta(days=7)
# Po pierwszym braku i po błędzie serwera pytamy już następnego dnia
_SOON = timedelta(days=1)
# Tyle razy pod rząd musi zabraknąć obszaru, bo wykaz mógł być chwilowo niepełny
_SURE = 2
_CODE = re.compile(r"(PL|\d{2,7})\)?\s*$")


class Register:
    """Porównuje wybrane kody z wykazem i pamięta, czego w nim brakuje."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.wykaz")
        self._next: datetime | None = None
        self._busy = False
        # kod: {"razy": ile sprawdzeń bez niego, "szerszy": [kod, nazwa]}
        self._missing: dict[str, dict[str, Any]] = {}
        self._changed: dict[str, list[str]] = {}  # stary kod: [nowy kod, nowa nazwa]
        self._told: list[str] = []

    async def async_load(self) -> None:
        """Wczytaj wynik sprzed restartu."""
        saved = await self._store.async_load() or {}
        self._missing = saved.get("brak", {})
        self._changed = saved.get("zmiany", {})
        self._told = saved.get("powiadomiono", [])
        self._next = dt_util.parse_datetime(saved.get("nastepne") or "")

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "brak": self._missing,
                "zmiany": self._changed,
                "powiadomiono": self._told,
                "nastepne": self._next.isoformat() if self._next else None,
            }
        )

    # ---- co wiadomo o kodzie ----

    def wider(self, teryt: str) -> list[str] | None:
        """Kod i nazwa obszaru, który zastępuje brakujący. None, gdy nic nie brakuje."""
        found = self._missing.get(teryt)
        return found["szerszy"] if found and found["razy"] >= _SURE else None

    def notice(self, teryt: str) -> dict[str, Any] | None:
        """Dopisek do encji obszaru, dla wszystkich kont."""
        if wider := self.wider(teryt):
            return {"brak": True, "zamiast": wider[1]}
        if new := self._changed.get(teryt):
            return {"brak": False, "kod": new[0], "nazwa": new[1]}
        return None

    # ---- sprawdzanie ----

    def _entries(self) -> list[ConfigEntry]:
        return [
            entry
            for entry in self._hass.config_entries.async_entries(DOMAIN)
            if entry.disabled_by is None and entry.data[CONF_TERYT] != WHOLE_COUNTRY
        ]

    def rows(self) -> list[dict[str, str]]:
        """Wiersze automatyzacji MeshCore: automatyzacja, wpisany obszar i kod."""
        component = self._hass.data.get("automation")
        found = []
        for entity in getattr(component, "entities", None) or ():
            path = getattr(entity, "referenced_blueprint", None) or ""
            if not path.endswith("meshcore.yaml"):
                continue
            config = getattr(entity, "raw_config", None) or {}
            inputs = config.get("use_blueprint", {}).get("input", {})
            rows = inputs.get("pary") or config.get("variables", {}).get("pary")
            for row in rows if isinstance(rows, list) else ():
                area = str(row.get("obszar") or "") if isinstance(row, dict) else ""
                code = _CODE.search(area)
                if code and code[1] != WHOLE_COUNTRY:
                    found.append(
                        {
                            "automation": entity.entity_id,
                            "id": str(entity.unique_id or ""),
                            "name": str(entity.name or entity.entity_id),
                            "area": area,
                            "teryt": code[1],
                        }
                    )
        return found

    async def async_tick(self, now: datetime) -> None:
        """Sprawdź, gdy minął tydzień."""
        if self._next is None or now >= self._next:
            await self.async_check(now)

    async def async_check(self, now: datetime) -> None:
        """Porównaj z wykazem. Bez odpowiedzi serwera nic się nie zmienia."""
        if self._busy:
            return
        self._busy = True
        try:
            own = {entry.data[CONF_TERYT]: entry for entry in self._entries()}
            codes = {*own, *(row["teryt"] for row in self.rows())}
            before = {code: self.notice(code) for code in own}
            try:
                listed = await self._async_lookup(codes)
            except AlarmGovPlError as err:
                _LOGGER.debug("Wykazu obszarów nie sprawdzono: %s", err)
                self._next = now + _SOON
                await self._async_save()
                return
            missing, changed = {}, {}
            for code, (current, name, wider) in listed.items():
                if current is None:
                    times = self._missing.get(code, {}).get("razy", 0) + 1
                    missing[code] = {"razy": times, "szerszy": wider}
                elif code in own and (
                    current != code
                    or (
                        name and area_name(name) != area_name(own[code].data[CONF_AREA])
                    )
                ):
                    changed[code] = [current, name]
            self._missing, self._changed = missing, changed
            waiting = any(item["razy"] < _SURE for item in missing.values())
            self._next = now + (_SOON if waiting else _EVERY)
            self._told = [code for code in self._told if self.wider(code)]
            await self._async_tell(own)
            await self._async_save()
            for code, entry in own.items():
                if (
                    self.notice(code) != before[code]
                    and entry.state is ConfigEntryState.LOADED
                ):
                    # Od razu ostrzeżenia dla szerszego obszaru i napis na kartach
                    self._hass.async_create_task(entry.runtime_data.async_refresh())
        finally:
            self._busy = False

    async def _async_lookup(
        self, codes: Collection[str]
    ) -> dict[str, tuple[str | None, str, list[str]]]:
        """Dla każdego kodu: obecny kod albo None, nazwa i szerszy obszar."""
        if not codes:
            return {}  # nie ma czego porównywać, więc nie pytamy serwera
        client = async_get_source(self._hass).client
        regions = await client.voivodeships()
        counties: dict[str, dict[str, str]] = {}
        communes: dict[str, dict[str, str]] = {}
        found: dict[str, tuple[str | None, str, list[str]]] = {}
        for code in sorted(codes):
            region, county = code[:2], code[:4]
            country = [WHOLE_COUNTRY, "cała Polska"]
            if region not in regions:
                found[code] = (None, "", country)
                continue
            whole = [region, regions[region].lower()]
            if len(code) == 2:
                found[code] = (code, whole[1], country)
                continue
            if region not in counties:
                counties[region] = await client.counties(region)
            name = CITY_COUNTIES.get(county) or counties[region].get(county, "").lower()
            if not name or len(code) == 4:
                found[code] = (code if name else None, name, whole)
                continue
            if county in CITY_COUNTIES:
                found[code] = (code, "", whole)  # miasto nie ma innych gmin
                continue
            if county not in communes:
                communes[county] = await client.communes(county)
            # Ostatnia cyfra to rodzaj gminy, zmienia się np. po nadaniu praw miejskich.
            # Gmina miejsko-wiejska bywa w wykazie w kilku częściach, wtedy zostaje ta sama
            same = [item for item in communes[county] if item[:6] == code[:6]]
            current = code if code in same else min(same, default=None)
            label = commune_label(current, communes[county][current]) if current else ""
            found[code] = (current, label, [county, name])
        return found

    async def _async_tell(self, own: dict[str, ConfigEntry]) -> None:
        """Jedno powiadomienie na telefony administratorów."""
        new = [
            code
            for code in self._missing
            if self.wider(code) and code not in self._told
        ]
        if not new:
            return
        names = {row["teryt"]: row["area"] for row in self.rows()}
        lines = []
        for code in new:
            if code in own:
                wider = self._missing[code]["szerszy"][1]
                name = own[code].data[CONF_AREA]
                lines.append(f"{name}: na razie ostrzeżenia dla obszaru „{wider}”.")
            else:
                lines.append(f"{names.get(code, code)}: w automatyzacji MeshCore.")
        people = await async_get_people(self._hass)
        for state in self._hass.states.async_all("person"):
            user_id = state.attributes.get("user_id")
            user = await self._hass.auth.async_get_user(user_id) if user_id else None
            if user and user.is_admin:
                await people.async_send(
                    state.entity_id,
                    "Obszaru ostrzeżeń nie ma już w wykazie",
                    "\n".join([*lines, "Wybierz nowy w widoku Alerty."]),
                    tag="alarm_gov_pl_wykaz",
                )
        self._told += new

    # ---- zmiana obszaru ----

    async def async_choices(self, entry: ConfigEntry) -> list[dict[str, str]]:
        """Obszary do wyboru zamiast brakującego: szerszy i wszystko, co w nim leży."""
        teryt = entry.data[CONF_TERYT]
        if self.wider(teryt) is None:
            new = self._changed.get(teryt)
            return [{"teryt": new[0], "name": new[1]}] if new else []
        code, name = self.wider(teryt) or ("", "")
        client = async_get_source(self._hass).client
        if len(code) == 4:
            inside = {
                key: commune_label(key, value)
                for key, value in (await client.communes(code)).items()
            }
        elif code == WHOLE_COUNTRY:
            inside = {
                key: value.lower()
                for key, value in (await client.voivodeships()).items()
            }
        else:
            inside = {
                key: value.lower()
                for key, value in (await client.counties(code)).items()
            } | {k: v for k, v in CITY_COUNTIES.items() if k[:2] == code}
        used = {
            other.data[CONF_TERYT]
            for other in self._hass.config_entries.async_entries(DOMAIN)
        }
        found = {code: name} | dict(sorted(inside.items(), key=lambda item: item[1]))
        return [
            {"teryt": key, "name": value}
            for key, value in found.items()
            if key not in used
        ]

    async def async_replace(self, entry: ConfigEntry, teryt: str) -> bool:
        """Zmień obszar. Encje, historia i automatyzacje zostają te same."""
        choices = await self.async_choices(entry)
        name = next((item["name"] for item in choices if item["teryt"] == teryt), None)
        if name is None:
            return False
        old, title = entry.data[CONF_TERYT], entry.title
        self._missing.pop(old, None)
        self._changed.pop(old, None)
        await self._async_save()
        await (await async_get_people(self._hass)).async_replace_area(old, teryt)
        self._hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_TERYT: teryt, CONF_AREA: name},
            unique_id=teryt,
            title=name if title == entry.data[CONF_AREA] else title,
        )
        return True


COMMUNE_KINDS = {"1": "miasto", "2": "gmina wiejska", "3": "gmina miejsko-wiejska"}


def commune_label(code: str, name: str) -> str:
    """GMINA KRZESZOWICE -> Krzeszowice (gmina miejsko-wiejska)."""
    first, _, rest = name.partition(" ")
    short = (rest if first in ("GMINA", "MIASTO") and rest else name).title()
    kind = COMMUNE_KINDS.get(code[-1:])
    return f"{short} ({kind})" if kind else short


async def async_get_register(hass: HomeAssistant) -> Register:
    """Zwróć wspólny wynik sprawdzania."""
    if _DATA not in hass.data:
        register = Register(hass)
        await register.async_load()
        hass.data.setdefault(_DATA, register)
    return hass.data[_DATA]


async def async_setup_register(hass: HomeAssistant) -> None:
    """Sprawdzaj w tle i obsłuż wybór nowego obszaru w widoku."""
    register = await async_get_register(hass)
    for command in (_ws_rows, _ws_choices, _ws_replace):
        websocket_api.async_register_command(hass, command)

    async def begin(_hass: HomeAssistant) -> None:
        async_track_time_interval(
            hass, register.async_tick, _TICK, cancel_on_shutdown=True
        )
        hass.async_create_background_task(
            register.async_tick(dt_util.utcnow()), f"{DOMAIN}_wykaz"
        )

    async_at_started(hass, begin)


def _entry(hass: HomeAssistant, entry_id: str) -> ConfigEntry | None:
    """Obszar po identyfikatorze wpisu."""
    entry = hass.config_entries.async_get_entry(entry_id)
    return entry if entry and entry.domain == DOMAIN else None


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/missing_rows"})
@websocket_api.async_response
async def _ws_rows(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Wiersze MeshCore z obszarem, którego nie ma już w wykazie."""
    register = await async_get_register(hass)
    connection.send_result(
        msg["id"], [row for row in register.rows() if register.wider(row["teryt"])]
    )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/area_choices", vol.Required("entry_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_choices(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Co można wybrać zamiast brakującego obszaru."""
    entry = _entry(hass, msg["entry_id"])
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Nie ma takiego obszaru")
        return
    try:
        found = await (await async_get_register(hass)).async_choices(entry)
    except AlarmGovPlError:
        connection.send_error(msg["id"], "unavailable", "alarm.gov.pl nie odpowiada")
        return
    connection.send_result(msg["id"], found)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/replace_area",
        vol.Required("entry_id"): str,
        vol.Required("teryt"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_replace(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz nowy obszar."""
    entry, done = _entry(hass, msg["entry_id"]), False
    try:
        if entry is not None:
            register = await async_get_register(hass)
            done = await register.async_replace(entry, msg["teryt"])
    except AlarmGovPlError:
        connection.send_error(msg["id"], "unavailable", "alarm.gov.pl nie odpowiada")
        return
    if not done:
        connection.send_error(msg["id"], "not_found", "Nie ma takiego obszaru")
        return
    connection.send_result(msg["id"])
