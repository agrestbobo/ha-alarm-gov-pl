"""Potwierdzenia: kto i kiedy przeczytał ostrzeżenie."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_ACK

_DATA = f"{DOMAIN}_potwierdzenia"
_KEEP = 50


class Acknowledgements:
    """Ostatnie potwierdzenia, wspólne dla wszystkich obszarów."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        self._store: Store[list[dict[str, Any]]] = Store(
            hass, 1, f"{DOMAIN}.potwierdzenia"
        )
        self.items: list[dict[str, Any]] = []

    async def async_load(self) -> None:
        """Wczytaj zapisane potwierdzenia."""
        self.items = await self._store.async_load() or []

    async def async_add(self, identifier: str, who: str, everyone: bool) -> None:
        """Zapisz potwierdzenie i ogłoś je. everyone = ucisz też inne telefony."""
        known = any(
            i["identifier"] == identifier and i["who"] == who for i in self.items
        )
        item = {
            "identifier": identifier,
            "who": who,
            "at": dt_util.utcnow().isoformat(),
        }
        if not known:
            self.items = [item, *self.items][:_KEEP]
            await self._store.async_save(self.items)
        self._hass.bus.async_fire(EVENT_ACK, {**item, "everyone": everyone})


async def async_get_acks(hass: HomeAssistant) -> Acknowledgements:
    """Zwróć wspólną listę potwierdzeń."""
    if _DATA not in hass.data:
        acks = Acknowledgements(hass)
        await acks.async_load()
        hass.data[_DATA] = acks
    return hass.data[_DATA]
