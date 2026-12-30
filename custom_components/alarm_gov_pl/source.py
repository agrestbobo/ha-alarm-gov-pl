"""Jedno pobieranie z serwera wspólne dla wszystkich obszarów."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Awaitable, Callable
from datetime import datetime
import time
from typing import Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later

from .api import AlarmGovPlClient, AlarmGovPlError
from .const import DOMAIN, MIN_INTERVAL, WHOLE_COUNTRY
from .logic import covers

_DATA = f"{DOMAIN}_zrodlo"
# Tyle komunikatów naraz oddaje serwer. Przy pełnej liście mogło coś się nie zmieścić
_SERVER_LIMIT = 200
_KEEP_DETAILS = 500
# Zapas, żeby zegar obudzony ułamek sekundy wcześniej nie pominął kolejki
_MARGIN = 5


class AlarmGovPlSource:
    """Pobiera listę dla całego kraju i rozdziela ją na obszary."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj źródło."""
        self._hass = hass
        self.client = AlarmGovPlClient(async_get_clientsession(hass))
        self._lock = asyncio.Lock()
        self._at: float | None = None
        self._alerts: list[dict[str, Any]] = []
        self._error: str | None = None
        self.good: float | None = None  # ostatnia udana odpowiedź
        self.failed: deque[float] = deque(
            maxlen=1440
        )  # nieudane próby, minuta po minucie
        self._details: dict[str, dict[str, Any]] = {}
        self._loading: dict[str, asyncio.Task[dict[str, Any]]] = {}
        self._fresh: dict[str, tuple[float, asyncio.Task[Any]]] = {}
        self._areas: dict[Callable[[], Awaitable[None]], int] = {}
        self._cancel: CALLBACK_TYPE | None = None

    async def alerts(self, teryt: str) -> list[dict[str, Any]]:
        """Obowiązujące komunikaty dla obszaru. Serwer pytany raz na minutę."""
        async with self._lock:
            now = self._hass.loop.time()
            if self._at is None or now - self._at >= MIN_INTERVAL - _MARGIN:
                self._at = now
                try:
                    self._alerts = await self.client.active()
                    self._error = None
                    self.good = time.time()
                except AlarmGovPlError as err:
                    self._error = str(err)
                    self.failed.append(time.time())
            # Nieudana próba też liczy się dla wszystkich, żeby nie dobijać serwera
            if self._error is not None:
                raise AlarmGovPlError(self._error)
            alerts = self._alerts
        if len(alerts) >= _SERVER_LIMIT and teryt != WHOLE_COUNTRY:
            # O powiat, bo zapisany kod gminy mógł się od dodania obszaru zmienić
            alerts = await self.client.active(teryt[:4])
        return [alert for alert in alerts if covers(alert, teryt)]

    async def _once(self, key: str, load: Callable[[], Awaitable[Any]]) -> Any:
        """Zapytaj raz na minutę, a wynik albo błąd oddaj wszystkim obszarom."""
        now = self._hass.loop.time()
        self._fresh = {
            name: item
            for name, item in self._fresh.items()
            if now - item[0] < MIN_INTERVAL - _MARGIN
        }
        if key not in self._fresh:

            async def run() -> Any:
                return await load()

            self._fresh[key] = (now, self._hass.async_create_task(run()))
        return await asyncio.shield(self._fresh[key][1])

    async def status(self, identifier: str) -> dict[str, Any]:
        """Bieżący stan jednego komunikatu, nie z pamięci."""
        return await self._once(identifier, lambda: self.client.details(identifier))

    async def recent(self) -> list[dict[str, Any]]:
        """Ostatnie komunikaty w kraju, razem z odwołaniami."""
        return await self._once("", lambda: self.client.recent(WHOLE_COUNTRY))

    async def details(self, identifier: str) -> dict[str, Any]:
        """Pełna treść komunikatu, pobierana raz dla wszystkich obszarów."""
        if identifier in self._details:
            return self._details[identifier]
        task = self._loading.get(identifier)
        if task is None:
            task = self._hass.async_create_task(self.client.details(identifier))
            self._loading[identifier] = task
            task.add_done_callback(lambda _: self._loading.pop(identifier, None))
        data = await asyncio.shield(task)
        self._details[identifier] = data
        while len(self._details) > _KEEP_DETAILS:
            self._details.pop(next(iter(self._details)))
        return data

    @callback
    def async_add_area(
        self, refresh: Callable[[], Awaitable[None]], interval: int
    ) -> CALLBACK_TYPE:
        """Odświeżaj obszar razem z innymi. Obowiązuje najkrótszy odstęp."""
        self._areas[refresh] = max(MIN_INTERVAL, int(interval))
        self._schedule()

        @callback
        def remove() -> None:
            self._areas.pop(refresh, None)
            self._schedule()

        return remove

    @callback
    def _schedule(self) -> None:
        if self._cancel:
            self._cancel()
            self._cancel = None
        if self._areas:
            self._cancel = async_call_later(
                self._hass, min(self._areas.values()), self._refresh
            )

    async def _refresh(self, _now: datetime) -> None:
        self._cancel = None
        # Najpierw następny termin, żeby żaden błąd nie zatrzymał sprawdzania
        self._schedule()
        await asyncio.gather(
            *(refresh() for refresh in list(self._areas)), return_exceptions=True
        )


@callback
def async_get_source(hass: HomeAssistant) -> AlarmGovPlSource:
    """Wspólne źródło dla całej integracji."""
    if _DATA not in hass.data:
        hass.data[_DATA] = AlarmGovPlSource(hass)
    return hass.data[_DATA]
