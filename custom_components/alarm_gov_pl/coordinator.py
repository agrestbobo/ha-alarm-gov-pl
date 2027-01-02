"""Cykliczne pobieranie ostrzeżeń i zgłaszanie zmian."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .ack import Acknowledgements, async_get_acks
from .api import AlarmGovPlError
from .board import Boards, async_get_boards
from .colors import AlertColors, async_get_colors
from .const import (
    CONF_AREA,
    CONF_EXERCISES,
    CONF_HAZARDS,
    CONF_HISTORY_DAYS,
    CONF_HISTORY_EXERCISES,
    CONF_HISTORY_MAX,
    CONF_MAX_AGE,
    CONF_MIN_LEVEL,
    CONF_TERYT,
    DEFAULT_EXERCISES,
    DEFAULT_HISTORY_DAYS,
    DEFAULT_HISTORY_MAX,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_LEVEL,
    DOMAIN,
    EVENT_ALERT,
    HISTORY_INTERVAL,
    PORTAL_URL,
)
from .kalibracja import Pace, async_get_pace
from .koniec import Endings
from .logic import (
    OWN,
    SCOPE_PART,
    TYPE_ALL_CLEAR,
    TYPE_CANCELLED,
    AlertEvent,
    active_alerts,
    area_codes,
    coverage,
    covers,
    earlier_codes,
    event_colors,
    find_events,
    history_status,
    is_exercise,
    merge_history,
    on_screen,
    rank,
    relation,
    replaced_at,
    still_active,
    what_changed,
)
from .obszary import async_get_areas
from .source import async_get_source
from .stan import METER
from .wykaz import Register, async_get_register

_LOGGER = logging.getLogger(__name__)

type AlarmGovPlConfigEntry = ConfigEntry[AlarmGovPlCoordinator]


def describe(alert: dict[str, Any]) -> dict[str, Any]:
    """Pola komunikatu pod stałymi nazwami, niezależnymi od zmian w API."""
    # Tekst zawsze jest tekstem, bo brak jednego pola nie może zatrzymać syreny
    return {
        "identifier": alert.get("identifier"),
        "priority": alert.get("priority"),
        "headline": alert.get("headline") or alert.get("event") or "ostrzeżenie",
        "event": alert.get("event") or "",
        "event_code": alert.get("eventCode"),
        "description": alert.get("description") or "",
        "instruction": alert.get("instruction") or "",
        "short_message": alert.get("shortMessage") or "",
        "area": alert.get("areaDesc") or "",
        "sender": alert.get("senderName") or "",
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
            update_interval=None,  # odświeża wspólne źródło, patrz source.py
        )
        self.source = async_get_source(hass)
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
        self._hazards: list[str] = entry.options.get(CONF_HAZARDS, [])
        self._history_days = entry.options.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS)
        self._history_max = entry.options.get(CONF_HISTORY_MAX, DEFAULT_HISTORY_MAX)
        self._history_exercises = entry.options.get(CONF_HISTORY_EXERCISES, False)
        self._history: list[dict[str, Any]] = []
        self._history_at: datetime | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.{entry.entry_id}"
        )
        self._seen: dict[str, dict[str, Any]] = {}
        self._details: dict[str, dict[str, Any]] = {}
        self._raw: list[dict[str, Any]] = []
        self._endings = Endings(self.source)
        self._started = False
        self.acks: Acknowledgements | None = None
        self.colors: AlertColors | None = None
        self.boards: Boards | None = None
        self.pace: Pace | None = None
        self.register: Register | None = None

    @property
    def _watched(self) -> str:
        """Obszar, o który pytamy. Gdy wybranego nie ma już w wykazie, szerszy."""
        wider = self.register.wider(self.teryt) if self.register else None
        return wider[0] if wider else self.teryt

    async def _async_setup(self) -> None:
        """Wczytaj, co zgłoszono przed restartem."""
        self.acks = await async_get_acks(self.hass)
        self.colors = await async_get_colors(self.hass)
        self.boards = await async_get_boards(self.hass)
        self.pace = await async_get_pace(self.hass)
        self.register = await async_get_register(self.hass)
        await async_get_areas(self.hass)  # wykaz powiatów, żeby rozpoznać całe województwo
        stored = await self._store.async_load() or {}
        self._seen = stored.get("seen", {})
        self.latest = stored.get("latest")
        self._history = stored.get("history", [])

    async def async_start_events(self, _hass: HomeAssistant) -> None:
        """Zgłaszaj zdarzenia dopiero, gdy HA i automatyzacje już działają."""
        self._started = True
        await self.async_refresh()

    @METER.task
    async def _async_update_data(self) -> list[dict[str, Any]]:
        now = dt_util.utcnow()
        self.new_events = []
        try:
            self._raw = await self.source.alerts(self._watched)
        except AlarmGovPlError as err:
            self.connected = False
            if self.last_success is None or now - self.last_success > self._max_age:
                raise UpdateFailed(str(err)) from err
            _LOGGER.debug("Chwilowy brak danych, zostaje ostatni stan: %s", err)
        else:
            self.connected = True
            self.last_success = now

        # Rodzaj zagrożenia i wskazanie odwołanego alertu są tylko w pełnej treści
        await self._load_details(self._raw)
        alerts = [self._full(alert) for alert in self._raw]
        settings = (self._exercises, self._min_level, self._hazards)

        events: list[AlertEvent] = []
        save = False
        if self._started and self.connected:
            events, seen = find_events(alerts, self._seen, now, *settings)
            ended, kept = await self._endings.check(
                seen,
                alerts,
                now,
                lambda key, err: _LOGGER.debug("Nie wiadomo, co z %s: %s", key, err),
            )
            events += ended
            # Po zmianie obszaru zostają w rejestrze ostrzeżenia dla poprzedniego
            alerts += [alert for alert in kept if covers(alert, self._watched)]
            save = seen != self._seen
            self._seen = seen
            # Bez tego, co właśnie odwołano, i bez wybranego poziomu, bo to ostrzega
            ended_ids = {event.original_id for event in events}
            active = [
                alert
                for alert in active_alerts(alerts, now, self._exercises, "P4")
                if alert["identifier"] not in ended_ids
            ]
            for event in events:
                try:
                    self._publish(event, active=active)
                except Exception:  # Pozostałe ostrzeżenia muszą wyjść
                    _LOGGER.exception("Nie zgłoszono %s", event.alert["identifier"])
        if self.connected:
            save = await self._update_history(now, bool(events)) or save
        if save:
            await self._store.async_save(
                {
                    "seen": self._seen,
                    "latest": self.latest,
                    "history": self._history,
                }
            )

        return [
            {**describe(alert), **what_changed(alert, self._history)}
            for alert in active_alerts(alerts, now, *settings)
        ]

    @property
    def kept(self) -> int:
        """Ile wpisów jest w historii tego obszaru."""
        return len(self._history)

    @property
    def past(self) -> list[dict[str, Any]]:
        """Wpisy w historii."""
        return self._history

    async def _update_history(self, now: datetime, changed: bool) -> bool:
        """Uzupełnij historię z serwera. Zwraca True, gdy trzeba ją zapisać."""
        due = self._history_at is None or now - self._history_at >= HISTORY_INTERVAL
        if not (due or changed):
            return False
        try:
            # O powiat, bo zapisany kod gminy mógł się od dodania obszaru zmienić
            found = await self.source.client.recent(self._watched[:4])
            alerts = [alert for alert in found if covers(alert, self._watched)]
        except AlarmGovPlError as err:
            _LOGGER.debug("Historia bez zmian: %s", err)
            return False
        self._history_at = now
        # Rodzaj zagrożenia i województwa są tylko w pełnej treści, potrzebne do filtrowania
        known = {
            e["identifier"]
            for e in self._history
            if e.get("event_code") and "county_codes" in e
        }
        recent = [
            alert
            for alert in alerts
            if alert.get("msgType") != "Cancel"
            and (self._history_exercises or not is_exercise(alert))
        ][: self._history_max]
        kept = self._details
        await self._load_details(
            self._raw + [a for a in recent if a["identifier"] not in known]
        )
        alerts = [self._full(alert) for alert in alerts]
        self._details = kept | self._details
        history = merge_history(
            self._history,
            [
                alert
                for alert in alerts
                if self._history_exercises or not is_exercise(alert)
            ],
            now,
            self._history_days,
            self._history_max,
        )
        if not self._history_exercises:
            history = [entry for entry in history if not entry["exercise"]]
        if history == self._history:
            return False
        self._history = history
        return True

    @property
    def history(self) -> list[dict[str, Any]]:
        """Historia z bieżącym stanem każdego wpisu."""
        now = dt_util.utcnow()
        newer = replaced_at(self._history)
        return [
            {
                **{key: value for key, value in entry.items() if key not in ("replaces", "codes")},
                "status": history_status(entry, now),
                "replaced_at": newer.get(entry["identifier"]),
            }
            for entry in self._history
            if rank(entry["priority"]) <= rank(self._min_level)
        ]

    async def _load_details(self, alerts: list[dict[str, Any]]) -> None:
        """Dociągnij pełną treść. Bez niej ostrzeżenie i tak zostanie zgłoszone."""
        wanted = {alert["identifier"] for alert in alerts}
        self._details = {k: v for k, v in self._details.items() if k in wanted}
        missing = [key for key in wanted if key not in self._details]
        limit = asyncio.Semaphore(5)

        async def load(key: str) -> dict[str, Any]:
            async with limit:
                return await self.source.details(key)

        results = await asyncio.gather(
            *(load(key) for key in missing), return_exceptions=True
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

    def _relations(self, codes: list[str]) -> dict[str, str]:
        """Kod i wpis dodanego obszaru: poziom, na którym ostrzeżenie go dotyczy. Bez pustych."""
        found = {}
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            teryt = entry.data[CONF_TERYT]
            wider = self.register.wider(teryt) if self.register else None
            level = relation(codes, teryt)
            if level in ("", SCOPE_PART) and wider and covers({"geocodes": [{"value": c} for c in codes]}, wider[0]):
                # Obszaru nie ma już w wykazie, więc lepiej ostrzec o całej okolicy
                level = OWN
            if level:
                found[teryt] = found[entry.entry_id] = level
        return found

    @callback
    def _publish(
        self,
        event: AlertEvent,
        test: bool = False,
        active: list[dict[str, Any]] | None = None,
    ) -> None:
        full = event.alert
        entry_id = self.config_entry.entry_id
        # Obszary, które zgłosiły to wcześniej. Pozwala powiadomić tylko raz,
        # gdy ktoś obserwuje np. miasto i województwo.
        reported: dict[str, list[str]] = self.hass.data.setdefault(
            f"{DOMAIN}_zgloszone", {}
        )
        # Jedno odwołanie może dotyczyć kilku ostrzeżeń
        earlier = reported.setdefault(
            f"{event.type} {full['identifier']} {event.original_id}", []
        )
        over = event.type in (TYPE_CANCELLED, TYPE_ALL_CLEAR)
        still = still_active(full, event.priority, active or []) if over else None
        data = {
            **describe(full),
            **what_changed(full, self._history),
            "still_priority": still.get("priority") if still else None,
            "still_headline": still.get("headline") if still else None,
            "still_area": still.get("areaDesc") if still else None,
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
        codes = area_codes(full)
        before = earlier_codes(full, self._history)
        voice = self.pace.voice(data)
        colors = event_colors(event.priority, self.colors.colors)
        payload = {
            **data,
            **colors,
            **on_screen(data),
            "voice": voice,
            "voice_seconds": self.pace.seconds(voice),
            "voice_pause": self.pace.settings["pause"],
            "teryt": codes,
            "entry_id": entry_id,
            # Na jakim poziomie dotyczy każdego dodanego obszaru, teraz i we wcześniejszych
            # wersjach. Według tego automatyzacje decydują, kogo powiadomić
            "relations": self._relations(codes),
            "earlier_relations": [self._relations(item) for item in before],
            "image": self.boards.async_image_url(full["identifier"]),
            "reported_at": (self.boards.async_get(full["identifier"]) or {}).get(
                "reported_at"
            )
            or time.time(),
        }
        self.boards.async_remember(payload)
        self.new_events.append(data)
        places = {
            entry.entry_id: entry.data[CONF_TERYT]
            for entry in self.hass.config_entries.async_entries(DOMAIN)
        }
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {
                **payload,
                "reported_by": list(earlier),
                "reported_teryt": [places[item] for item in earlier if item in places],
            },
        )
        earlier.append(entry_id)
        while len(reported) > 500:
            reported.pop(next(iter(reported)))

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
            "description": "To jest próba integracji.",
            "instruction": "Nie ma zagrożenia.",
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
