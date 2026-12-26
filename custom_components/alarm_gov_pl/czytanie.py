"""Kolejka czytania na głos. Telefon nie umie poczekać, aż skończy poprzednie."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .logic import rank

_DATA = f"{DOMAIN}_czytanie"
# Tyle bez znaku życia i dzwonienie uznajemy za przerwane, np. wyłączoną automatyzacją
_FORGET = 300


class Reading:
    """Kto teraz czyta na danym telefonie i które ostrzeżenie ma się powtarzać."""

    def __init__(self, clock: Callable[[], float]) -> None:
        """Zegar w sekundach."""
        self._clock = clock
        self._busy: dict[str, tuple[float, str, int]] = {}  # do kiedy, kto, poziom
        self._ringing: dict[str, dict[str, list[float]]] = {}
        self._order = 0

    def _line(self, phone: str) -> dict[str, list[float]]:
        """Dzwoniące na tym telefonie: [poziom, kolejność, ostatni znak życia]."""
        now = self._clock()
        self._ringing[phone] = {
            key: item
            for key, item in self._ringing.get(phone, {}).items()
            if now - item[2] < _FORGET
        }
        return self._ringing[phone]

    @callback
    def start(
        self, phone: str, identifier: str, priority: str, seconds: float, old: str
    ) -> dict[str, Any]:
        """Pierwsze czytanie. Czeka na swoją kolej, chyba że jest pilniejsze."""
        stale = self.stop(phone, old)["przerwij"]
        now, line = self._clock(), self._line(phone)
        self._order += 1
        line[identifier] = [rank(priority), -self._order, now]
        until, _, level = self._busy.get(phone, (0.0, "", 0))
        cut = stale or (until > now and rank(priority) < level)
        begin = now if cut else max(now, until)
        self._busy[phone] = (begin + seconds, identifier, rank(priority))
        return {"czekaj": round(begin - now, 1), "przerwij": cut, "czytaj": True}

    @callback
    def again(self, phone: str, identifier: str, seconds: float) -> dict[str, Any]:
        """Powtórka. Dzwoni tylko najpilniejsze, przy równych najnowsze."""
        now, line = self._clock(), self._line(phone)
        if identifier in line:
            line[identifier][2] = now
        first = min(line, key=lambda key: line[key][:2], default=identifier)
        # Ułamek sekundy zapasu, bo automatyzacja budzi się co do chwili
        ready = self._busy.get(phone, (0.0,))[0] <= now + 0.5
        mine = first == identifier and ready
        if mine:
            level = int(line[identifier][0]) if identifier in line else 1
            self._busy[phone] = (now + seconds, identifier, level)
        return {"czekaj": 0, "przerwij": False, "czytaj": mine}

    @callback
    def stop(self, phone: str, identifier: str) -> dict[str, Any]:
        """Potwierdzone, odwołane albo zastąpione nowszą wersją."""
        self._line(phone).pop(identifier, None)
        cut = self._busy.get(phone, (0.0, ""))[1] == identifier
        if cut:
            self._busy.pop(phone)
        return {"czekaj": 0, "przerwij": cut, "czytaj": False}


@callback
def async_get_reading(hass: HomeAssistant) -> Reading:
    """Jedna kolejka dla całej integracji."""
    if _DATA not in hass.data:
        hass.data[_DATA] = Reading(hass.loop.time)
    return hass.data[_DATA]
