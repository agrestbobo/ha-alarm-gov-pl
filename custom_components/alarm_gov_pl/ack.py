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

    async def async_add(
        self,
        identifiers: list[str],
        who: str,
        everyone: bool,
        phones: list[str] | None = None,
    ) -> None:
        """Zapisz potwierdzenia i ogłoś je. everyone = ucisz też inne telefony.

        phones = uciszone telefony (jeden na każdy identyfikator). Dom dzwoni wtedy dalej.
        """
        at = dt_util.utcnow().isoformat()
        items = [{"identifier": key, "who": who, "at": at} for key in identifiers]
        if phones is not None:
            items = [{**item, "phone": True} for item in items]

        def key_of(item: dict[str, Any]) -> tuple[str, str, bool]:
            return item["identifier"], item["who"], bool(item.get("phone"))

        known = {key_of(item) for item in self.items}
        new = {key_of(item): item for item in items if key_of(item) not in known}
        if new:
            self.items = [*new.values(), *self.items][:_KEEP]
            # Najpierw cisza, potem zapis na dysk
            self._store.async_delay_save(lambda: self.items, 1)
        for number, item in enumerate(items):
            data = {**item, "everyone": everyone}
            data.pop("phone", None)
            if phones is not None:
                data["telefon"] = phones[number]
            self._hass.bus.async_fire(EVENT_ACK, data)

    def at_home(self) -> set[str]:
        """Potwierdzone także dla domu. Uciszony sam telefon nie kończy syreny."""
        return {item["identifier"] for item in self.items if not item.get("phone")}


async def async_get_acks(hass: HomeAssistant) -> Acknowledgements:
    """Zwróć wspólną listę potwierdzeń."""
    if _DATA not in hass.data:
        acks = Acknowledgements(hass)
        await acks.async_load()
        hass.data[_DATA] = acks
    return hass.data[_DATA]
