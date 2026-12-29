"""Kolejka czytania na głos. Telefon nie umie poczekać, aż skończy poprzednie."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .logic import rank

_DATA = f"{DOMAIN}_czytanie"
# Tyle bez znaku życia i dzwonienie uznajemy za przerwane, np. wyłączoną automatyzacją
_FORGET = 600


class Reading:
    """Kto teraz czyta na danym telefonie i które ostrzeżenie ma się powtarzać."""

    def __init__(self, clock: Callable[[], float]) -> None:
        """Zegar w sekundach."""
        self._clock = clock
        # Zaplanowane czytania: [od, do, kto, poziom], w kolejności
        self._slots: dict[str, list[tuple[float, float, str, int]]] = {}
        self._ringing: dict[str, dict[str, list[float]]] = {}
        self._order = 0
        # Kto dzwoni na których telefonach (identyfikatory urządzeń)
        self._devices: dict[str, set[str]] = {}
        self._listeners: set[Callable[[], None]] = set()

    @callback
    def async_listen(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Powiadamiaj, gdy telefon zaczyna albo przestaje dzwonić."""
        self._listeners.add(update)
        return lambda: self._listeners.discard(update)

    @callback
    def changed(self) -> None:
        """Coś zaczęło albo przestało dzwonić."""
        for update in list(self._listeners):
            update()

    @callback
    def devices(self, phone: str, devices: list[str]) -> None:
        """Zapamiętaj telefony tej automatyzacji."""
        self._devices[phone] = set(devices)

    @callback
    def ringing(self, devices: set[str]) -> list[tuple[str, str]]:
        """Co dzwoni teraz na tych telefonach: automatyzacja i ostrzeżenie."""
        return [
            (phone, identifier)
            for phone in list(self._ringing)
            if self._devices.get(phone, set()) & devices
            for identifier in self._line(phone)
        ]

    def _line(self, phone: str) -> dict[str, list[float]]:
        """Dzwoniące na tym telefonie: [poziom, kolejność, ostatni znak życia]."""
        now = self._clock()
        self._ringing[phone] = {
            key: item
            for key, item in self._ringing.get(phone, {}).items()
            if now - item[2] < _FORGET
        }
        return self._ringing[phone]

    def busy(self) -> bool:
        """Czy na którymś telefonie dzwoni teraz ostrzeżenie."""
        return any(self._line(phone) for phone in list(self._ringing))

    def _voice(self, phone: str) -> tuple[float, float, str, int] | None:
        """Czytanie, które zaczęło się ostatnie. Mogło potrwać dłużej, niż liczymy."""
        now = self._clock()
        begun = [slot for slot in self._slots.get(phone, []) if slot[0] <= now]
        return begun[-1] if begun else None

    def _until(self, phone: str) -> float:
        return max((slot[1] for slot in self._slots.get(phone, [])), default=0.0)

    @callback
    def start(
        self, phone: str, identifier: str, priority: str, seconds: float, old: str
    ) -> dict[str, Any]:
        """Pierwsze czytanie. Czeka na swoją kolej, chyba że jest pilniejsze."""
        stale = self.stop(phone, old)["przerwij"]
        now, line = self._clock(), self._line(phone)
        self._order += 1
        line[identifier] = [rank(priority), -self._order, now]
        voice = self._voice(phone)
        level = rank(priority)
        cut = stale or (voice is not None and voice[1] > now and level < voice[3])
        begin = now if cut else max(now, self._until(phone))
        slots = [slot for slot in self._slots.get(phone, []) if slot[1] > now]
        self._slots[phone] = sorted(
            [*slots, (begin, begin + seconds, identifier, level)]
        )
        return {"czekaj": round(begin - now, 1), "przerwij": cut, "czytaj": True}

    @callback
    def again(self, phone: str, identifier: str, seconds: float) -> dict[str, Any]:
        """Powtórka. Dzwoni tylko najpilniejsze, przy równych najnowsze.

        koniec = ktoś w tej chwili potwierdził albo odwołano, więc nie powtarzaj.
        """
        now, line = self._clock(), self._line(phone)
        if identifier in line:
            line[identifier][2] = now
        first = min(line, key=lambda key: line[key][:2], default=identifier)
        # Ułamek sekundy zapasu, bo automatyzacja budzi się co do chwili
        ready = self._until(phone) <= now + 0.5
        mine = first == identifier and ready and identifier in line
        if mine:
            level = int(line[identifier][0])
            self._slots[phone] = [(now, now + seconds, identifier, level)]
        over = identifier not in line
        found = {"czekaj": 0, "przerwij": False, "czytaj": mine and not over}
        return {**found, "koniec": over}

    @callback
    def mine(self, phone: str, identifier: str) -> dict[str, Any]:
        """Czy po sygnale nadal jest kolej na to ostrzeżenie. Pilniejsze mogło je przerwać."""
        voice = self._voice(phone)
        return {
            "czekaj": 0,
            "przerwij": False,
            "czytaj": voice is None or voice[2] == identifier,
        }

    @callback
    def stop(self, phone: str, identifier: str) -> dict[str, Any]:
        """Potwierdzone, odwołane albo zastąpione nowszą wersją."""
        self._line(phone).pop(identifier, None)
        voice = self._voice(phone)
        cut = voice is not None and voice[2] == identifier
        self._slots[phone] = [
            slot for slot in self._slots.get(phone, []) if slot[2] != identifier
        ]
        return {"czekaj": 0, "przerwij": cut, "czytaj": False}


@callback
def async_own_phones(hass: HomeAssistant, user_id: str | None) -> set[str]:
    """Telefony, w których aplikacja jest zalogowana na to konto."""
    registry = dr.async_get(hass)
    return {
        device.id
        for entry in hass.config_entries.async_entries("mobile_app")
        if user_id and entry.data.get("user_id") == user_id
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
    }


@callback
def async_get_reading(hass: HomeAssistant) -> Reading:
    """Jedna kolejka dla całej integracji."""
    if _DATA not in hass.data:
        hass.data[_DATA] = Reading(hass.loop.time)
    return hass.data[_DATA]
