"""Kopia ustawień sprzed aktualizacji. Bez historii."""

from __future__ import annotations

from copy import deepcopy
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, VERSION

_KEEP = 2


class Copies:
    """Dwie ostatnie kopie, od najnowszej."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj plik, który odczyta tylko administrator."""
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.kopie", private=True
        )
        self._items: list[dict[str, Any]] = []

    async def async_start(self, data: dict[str, Any] | None) -> None:
        """Przy pierwszym uruchomieniu nowej wersji zachowaj ustawienia z poprzedniej."""
        saved = await self._store.async_load() or {}
        self._items = saved.get("kopie", [])
        if saved.get("wersja") == VERSION:
            return
        if data:
            self._keep(saved.get("wersja", ""), data)
        await self._async_save()

    def _keep(self, version: str, data: dict[str, Any]) -> None:
        item = {"version": version, "at": time.time(), "data": deepcopy(data)}
        self._items = [item, *self._items][:_KEEP]

    async def _async_save(self) -> None:
        await self._store.async_save({"wersja": VERSION, "kopie": self._items})

    def listed(self) -> list[dict[str, Any]]:
        """Do wyboru w panelu, bez treści. Pusta wersja = sprzed wprowadzenia kopii."""
        return [{key: item[key] for key in ("version", "at")} for item in self._items]

    async def async_take(
        self, at: float, current: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Wydaj kopię, a na jej miejsce zapisz obecne ustawienia, żeby można było wrócić."""
        found = next((item for item in self._items if item["at"] == at), None)
        if found is None:
            return None
        self._items.remove(found)
        self._keep(VERSION, current)
        await self._async_save()
        return deepcopy(found["data"])
