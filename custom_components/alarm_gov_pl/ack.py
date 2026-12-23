"""Potwierdzenia: kto i kiedy przeczytał ostrzeżenie."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_ACK

_DATA = f"{DOMAIN}_potwierdzenia"
_KEEP = 200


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

    async def async_add(self, identifiers: list[str], who: str, everyone: bool) -> None:
        """Zapisz potwierdzenia i ogłoś je. everyone = ucisz też inne telefony."""
        at = dt_util.utcnow().isoformat()
        items = [{"identifier": key, "who": who, "at": at} for key in identifiers]
        known = {(item["identifier"], item["who"]) for item in self.items}
        new = [item for item in items if (item["identifier"], who) not in known]
        if new:
            self.items = [*new, *self.items][:_KEEP]
            # Najpierw cisza, potem zapis na dysk
            self._store.async_delay_save(lambda: self.items, 1)
        for item in items:
            self._hass.bus.async_fire(EVENT_ACK, {**item, "everyone": everyone})


async def async_get_acks(hass: HomeAssistant) -> Acknowledgements:
    """Zwróć wspólną listę potwierdzeń."""
    if _DATA not in hass.data:
        acks = Acknowledgements(hass)
        await acks.async_load()
        hass.data[_DATA] = acks
    return hass.data[_DATA]
