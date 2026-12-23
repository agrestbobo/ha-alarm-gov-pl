"""Kolory poziomów: wspólne dla widoku, telefonów i świateł."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .logic import DEFAULT_COLORS, clean_colors

_DATA = f"{DOMAIN}_kolory"


class AlertColors:
    """Kolory wybrane w widoku Alerty."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.kolory")
        self.colors = dict(DEFAULT_COLORS)

    async def async_load(self) -> None:
        """Wczytaj zapisane kolory."""
        self.colors = clean_colors(await self._store.async_load())

    async def async_set(self, colors: dict[str, str]) -> None:
        """Zapisz kolory. Brakujące wracają do domyślnych."""
        self.colors = clean_colors(colors)
        await self._store.async_save(self.colors)


async def async_get_colors(hass: HomeAssistant) -> AlertColors:
    """Zwróć wspólne kolory."""
    if _DATA not in hass.data:
        colors = AlertColors(hass)
        await colors.async_load()
        hass.data.setdefault(_DATA, colors)
    return hass.data[_DATA]
