"""Lista obszarów do schematu MeshCore, odświeżana ze słownika alarm.gov.pl."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import AlarmGovPlError
from .const import DOMAIN
from .logic import CITY_COUNTIES, VOIVODESHIPS, area_options, set_counties
from .source import async_get_source

_DATA = f"{DOMAIN}_obszary"
_REFRESH = timedelta(days=30)
_RETRY = timedelta(days=1)


class Areas:
    """Powiaty z paczki albo nowsze, pobrane z serwera."""

    def __init__(self, hass: HomeAssistant, bundled: dict[str, str]) -> None:
        """Zacznij od listy z paczki, działa też bez internetu."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.obszary")
        self._bundled = self._counties = bundled
        set_counties(bundled)
        self._next = dt_util.utcnow()
        self._busy = False

    async def async_load(self) -> None:
        """Wczytaj listę pobraną wcześniej."""
        if saved := await self._store.async_load():
            self._counties = saved["powiaty"]
            set_counties(self._counties, self._bundled)
            if at := dt_util.parse_datetime(saved["pobrano"]):
                self._next = at + _REFRESH

    @callback
    def async_options(self) -> list[str]:
        """Lista do wyboru. Starszą niż miesiąc odświeża w tle, na następny raz."""
        if not self._busy and dt_util.utcnow() >= self._next:
            self._busy = True
            self._hass.async_create_background_task(
                self._async_refresh(), f"{DOMAIN}_obszary"
            )
        return area_options(self._counties)

    async def _async_refresh(self) -> None:
        """Pobierz powiaty, po kolei, żeby nie obciążać serwera."""
        now = dt_util.utcnow()
        self._next = now + _RETRY
        try:
            client = async_get_source(self._hass).client
            counties: dict[str, str] = {}
            for code in VOIVODESHIPS:
                counties.update(await client.counties(code))
            self._counties = {
                code: name.lower()
                for code, name in counties.items()
                if code not in CITY_COUNTIES
            }
            set_counties(self._counties, self._bundled)
            self._next = now + _REFRESH
            await self._store.async_save(
                {"pobrano": now.isoformat(), "powiaty": self._counties}
            )
        except AlarmGovPlError:
            pass  # zostaje poprzednia lista, następna próba jutro
        finally:
            self._busy = False


def _bundled() -> dict[str, str]:
    return json.loads(
        (Path(__file__).parent / "powiaty.json").read_text(encoding="utf-8")
    )


async def async_get_areas(hass: HomeAssistant) -> Areas:
    """Zwróć wspólną listę obszarów."""
    if _DATA not in hass.data:
        areas = Areas(hass, await hass.async_add_executor_job(_bundled))
        await areas.async_load()
        # Drugie wywołanie mogło w tym czasie skończyć pierwsze
        hass.data.setdefault(_DATA, areas)
    return hass.data[_DATA]
