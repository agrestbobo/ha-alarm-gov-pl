"""Cykliczne pobieranie ostrzeżeń i zgłaszanie zmian."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AlarmGovPlClient, AlarmGovPlError
from .const import (
    CONF_AREA,
    CONF_EXERCISES,
    CONF_INTERVAL,
    CONF_MAX_AGE,
    CONF_MIN_LEVEL,
    CONF_TERYT,
    DEFAULT_EXERCISES,
    DEFAULT_INTERVAL,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_LEVEL,
    DOMAIN,
    EVENT_ALERT,
    PORTAL_URL,
)
from .logic import (
    TYPE_CANCELLED,
    AlertEvent,
    active_alerts,
    area_codes,
    coverage,
    find_events,
    is_exercise,
)

_LOGGER = logging.getLogger(__name__)

type AlarmGovPlConfigEntry = ConfigEntry[AlarmGovPlCoordinator]


def describe(alert: dict[str, Any]) -> dict[str, Any]:
    """Pola komunikatu pod stałymi nazwami, niezależnymi od zmian w API."""
    return {
        "identifier": alert.get("identifier"),
        "priority": alert.get("priority"),
        "headline": alert.get("headline"),
        "event": alert.get("event"),
        "event_code": alert.get("eventCode"),
        "description": alert.get("description"),
        "instruction": alert.get("instruction"),
        "short_message": alert.get("shortMessage"),
        "area": alert.get("areaDesc"),
        "sender": alert.get("senderName"),
        "sent": alert.get("sentAt"),
        "effective": alert.get("effectiveAt"),
        "expires": alert.get("expiresAt"),
        "exercise": is_exercise(alert),
        **coverage(area_codes(alert)),
    }


class AlarmGovPlCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Dane jednego obszaru. data = obowiązujące ostrzeżenia."""

    config_entry: AlarmGovPlConfigEntry

    def __init__(self, hass: HomeAssistant, entry: AlarmGovPlConfigEntry) -> None:
        """Przygotuj koordynator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_AREA]}",
            update_interval=timedelta(
                seconds=entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL)
            ),
        )
        self.client = AlarmGovPlClient(async_get_clientsession(hass))
        self.teryt: str = entry.data[CONF_TERYT]
        self.connected = False
        self.last_success: datetime | None = None
        self.latest: dict[str, Any] | None = None
        self.new_events: list[dict[str, Any]] = []
        self._exercises = entry.options.get(CONF_EXERCISES, DEFAULT_EXERCISES)
        self._min_level = entry.options.get(CONF_MIN_LEVEL, DEFAULT_MIN_LEVEL)
        self._max_age = timedelta(
            minutes=entry.options.get(CONF_MAX_AGE, DEFAULT_MAX_AGE)
        )
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}"
        )
        self._seen: dict[str, dict[str, Any]] = {}
        self._details: dict[str, dict[str, Any]] = {}
        self._raw: list[dict[str, Any]] = []
        self._started = False

    async def _async_setup(self) -> None:
        """Wczytaj, co zgłoszono przed restartem."""
        stored = await self._store.async_load() or {}
        self._seen = stored.get("seen", {})
        self.latest = stored.get("latest")

    async def async_start_events(self, _hass: HomeAssistant) -> None:
        """Zgłaszaj zdarzenia dopiero, gdy HA i automatyzacje już działają."""
        self._started = True
        await self.async_refresh()

    async def _async_update_data(self) -> list[dict[str, Any]]:
        now = dt_util.utcnow()
        self.new_events = []
        try:
            self._raw = await self.client.alerts(self.teryt)
        except AlarmGovPlError as err:
            self.connected = False
            if self.last_success is None or now - self.last_success > self._max_age:
                raise UpdateFailed(str(err)) from err
            _LOGGER.debug("Chwilowy brak danych, zostaje ostatni stan: %s", err)
        else:
            self.connected = True
            self.last_success = now

        active = active_alerts(self._raw, now, self._exercises, self._min_level)
        events: list[AlertEvent] = []
        if self._started and self.connected:
            events, seen = find_events(
                self._raw, self._seen, now, self._exercises, self._min_level
            )
            changed = seen != self._seen
        await self._load_details([*(event.alert for event in events), *active])

        for event in events:
            self._publish(event)
        if self._started and self.connected and changed:
            self._seen = seen
            await self._store.async_save({"seen": self._seen, "latest": self.latest})

        return [describe(self._full(alert)) for alert in active]

    async def _load_details(self, alerts: list[dict[str, Any]]) -> None:
        """Dociągnij pełną treść. Bez niej ostrzeżenie i tak zostanie zgłoszone."""
        wanted = {alert["identifier"] for alert in alerts}
        self._details = {k: v for k, v in self._details.items() if k in wanted}
        missing = [key for key in wanted if key not in self._details][:20]
        results = await asyncio.gather(
            *(self.client.details(key) for key in missing), return_exceptions=True
        )
        for key, result in zip(missing, results, strict=True):
            if isinstance(result, dict):
                self._details[key] = result
            elif not isinstance(result, AlarmGovPlError):
                raise result
            else:
                _LOGGER.debug("Brak pełnej treści %s: %s", key, result)

    def _full(self, alert: dict[str, Any]) -> dict[str, Any]:
        return {**self._details.get(alert["identifier"], {}), **alert}

    @callback
    def _publish(self, event: AlertEvent, test: bool = False) -> None:
        full = self._full(event.alert)
        data = {
            **describe(full),
            "type": event.type,
            "priority": event.priority,
            "original_identifier": event.original_id,
            "original_headline": event.original_headline,
            "monitored_area": self.config_entry.data[CONF_AREA],
            "monitored_teryt": self.teryt,
            "url": PORTAL_URL,
            "test": test,
        }
        self.latest = data
        self.new_events.append(data)
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {**data, "teryt": area_codes(full), "entry_id": self.config_entry.entry_id},
        )

    @callback
    def async_send_test(self, kind: str, priority: str, headline: str) -> None:
        """Zgłoś próbne zdarzenie. Nie zmienia listy obowiązujących ostrzeżeń."""
        now = dt_util.utcnow()
        alert = {
            "identifier": f"TEST-{now:%Y%m%dT%H%M%S%f}",
            "capStatus": "Test",
            "msgType": "Alert",
            "priority": priority,
            "headline": f"TEST: {headline}",
            "event": "Próba",
            "description": "To jest próba integracji. Nie ma zagrożenia.",
            "instruction": "Nic nie rób, to tylko próba.",
            "shortMessage": "TEST. Nie ma zagrozenia.",
            "areaDesc": self.config_entry.data[CONF_AREA],
            "geocodes": [{"value": self.teryt}],
            "senderName": "Home Assistant (próba)",
            "sentAt": now.isoformat(),
            "effectiveAt": now.isoformat(),
            "expiresAt": (now + timedelta(minutes=5)).isoformat(),
        }
        original = alert["headline"] if kind == TYPE_CANCELLED else None
        latest = self.latest
        self.new_events = []
        self._publish(
            AlertEvent(kind, alert, priority, original_headline=original), test=True
        )
        self.latest = latest
        self.async_update_listeners()
        self.new_events = []
