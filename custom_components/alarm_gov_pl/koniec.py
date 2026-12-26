"""Dlaczego ostrzeżenie zniknęło z listy trwających.

Lista trwających nie zawiera odwołań. Zniknięcie znaczy tylko tyle, że trzeba
zapytać o to jedno ostrzeżenie i dopiero jego stan mówi, co się stało.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol

from .api import AlarmGovPlNotFound
from .logic import (
    TYPE_CANCELLED,
    TYPE_UPDATED,
    AlertEvent,
    is_all_clear,
    is_expired,
    moment,
    parse_time,
    references,
)

# Ostrzeżenia, którego serwer już nie zna, szukamy tak długo
UNKNOWN_WAIT = timedelta(minutes=10)
# Lista bywa kopią sprzed minuty, więc na treść odwołania chwilę czekamy
TEXT_WAIT = timedelta(minutes=2)
# O odwołaniu czegoś, co i tak dawno się skończyło, nie ma sensu mówić
TOO_LATE = timedelta(hours=12)

_ACTIVE, _ENDED, _CANCELLED, _UPDATED, _UNKNOWN = range(5)


class Source(Protocol):
    """Skąd brać stan ostrzeżenia."""

    async def status(self, identifier: str) -> dict[str, Any]: ...
    async def recent(self) -> list[dict[str, Any]]: ...
    async def details(self, identifier: str) -> dict[str, Any]: ...


@dataclass(slots=True)
class _Verdict:
    kind: int
    message: dict[str, Any] | None = None


def watch(seen: dict[str, dict[str, Any]], alerts: list[dict[str, Any]]) -> None:
    """Zapamiętaj przy zgłoszonych ostrzeżeniach, do kiedy trwają."""
    for alert in alerts:
        old = seen.get(alert["identifier"])
        if (
            old
            and old.get("notified")
            and not old.get("closed")
            and alert.get("msgType") in ("Alert", "Update")
            and not is_all_clear(alert)
        ):
            seen[alert["identifier"]] = {**old, "expires": alert.get("expiresAt")}


def missing(seen: dict[str, dict[str, Any]], alerts: list[dict[str, Any]]) -> list[str]:
    """Zgłoszone ostrzeżenia, których nie ma już na liście trwających."""
    listed = {alert["identifier"] for alert in alerts}
    return [
        key
        for key, entry in seen.items()
        if "expires" in entry and not entry.get("closed") and key not in listed
    ]


async def _verdict(source: Source, identifier: str, now: datetime) -> _Verdict:
    """Odczytaj stan z serwera. Brak odpowiedzi zgłasza wyjątek."""
    try:
        alert = await source.status(identifier)
    except AlarmGovPlNotFound:
        return _Verdict(_UNKNOWN)
    state = alert.get("state")
    if state in (None, "Published"):
        return _Verdict(_ENDED if is_expired(alert, now) else _ACTIVE, alert)
    if state not in ("Cancelled", "Updated"):
        return _Verdict(_UNKNOWN)

    # Wskazanie poprzednika jest tylko w pełnej treści, nie na liście
    sent = moment(alert.get("sentAt"))
    newer = [
        item
        for item in await source.recent()
        if item.get("msgType") in ("Update", "Cancel")
        and item["identifier"] != identifier
        and moment(item.get("sentAt")) >= sent
    ]
    limit = asyncio.Semaphore(5)

    async def load(item: dict[str, Any]) -> dict[str, Any]:
        async with limit:
            return {**await source.details(item["identifier"]), **item}

    chain, last = {identifier}, None
    for item in sorted(
        await asyncio.gather(*(load(item) for item in newer)),
        key=lambda a: moment(a.get("sentAt")),
    ):
        if chain.intersection(references(item)):
            chain.add(item["identifier"])
            last = item
            if item["msgType"] == "Cancel":
                return _Verdict(_CANCELLED, item)
    if state == "Cancelled" or (last and last.get("state") == "Cancelled"):
        return _Verdict(_CANCELLED)
    if last is None or last.get("state") == "Updated":
        return _Verdict(_UNKNOWN)
    return _Verdict(_ENDED if is_expired(last, now) else _UPDATED, last)


def _own_cancel(
    identifier: str, entry: dict[str, Any], known: dict[str, Any], text: str
) -> dict[str, Any]:
    """Odwołanie bez komunikatu z serwera. Mówi wprost, skąd to wiadomo."""
    return {
        "capStatus": "Actual",
        **known,
        "identifier": f"{identifier}-KONIEC",
        "msgType": "Cancel",
        "references": f"-,{identifier},-",
        "headline": known.get("headline") or entry.get("headline"),
        "description": text,
        "instruction": text,
        "shortMessage": text,
    }


class Endings:
    """Pilnuje ostrzeżeń, które zniknęły z listy jednego obszaru."""

    def __init__(self, source: Source) -> None:
        """Zapamiętaj źródło."""
        self._source = source
        self._known: dict[str, dict[str, Any]] = {}
        self._since: dict[tuple[str, int], datetime] = {}

    def _waited(self, identifier: str, kind: int, now: datetime) -> timedelta:
        return now - self._since.setdefault((identifier, kind), now)

    async def check(
        self,
        seen: dict[str, dict[str, Any]],
        alerts: list[dict[str, Any]],
        now: datetime,
        on_error: Callable[[str, Exception], None],
    ) -> tuple[list[AlertEvent], list[dict[str, Any]]]:
        """Zwróć zdarzenia i ostrzeżenia, które nadal trzeba pokazywać.

        Uzupełnia rejestr seen.
        """
        watch(seen, alerts)
        gone = missing(seen, alerts)
        listed = {alert["identifier"]: alert for alert in alerts}
        self._known = {k: v for k, v in self._known.items() if k in gone} | listed
        self._since = {k: v for k, v in self._since.items() if k[0] in gone}
        before = set(seen)
        events: list[AlertEvent] = []
        kept: list[dict[str, Any]] = []

        for identifier in gone:
            entry, known = seen[identifier], self._known.get(identifier, {})
            try:
                verdict = await _verdict(self._source, identifier, now)
            except Exception as err:  # noqa: BLE001  Jedno nie zatrzymuje reszty
                on_error(identifier, err)
                # Czas bez odpowiedzi nie jest dowodem na odwołanie
                self._since = {
                    k: v for k, v in self._since.items() if k[0] != identifier
                }
                if known:
                    kept.append(known)
                continue

            kind, message = verdict.kind, verdict.message
            over = parse_time(entry["expires"])
            expired = over is not None and over <= now
            if kind != _UNKNOWN:
                self._since.pop((identifier, _UNKNOWN), None)
            if kind == _ACTIVE and message:
                alert = {**known, **message}
                self._known[identifier] = alert
                seen[identifier] = {**entry, "expires": alert.get("expiresAt")}
                kept.append(alert)
                continue
            if kind == _UNKNOWN and not expired:
                if self._waited(identifier, kind, now) < UNKNOWN_WAIT:
                    if known:
                        kept.append(known)
                    continue
                kind = _CANCELLED
                message = _own_cancel(
                    identifier,
                    entry,
                    known,
                    "Ostrzeżenie zniknęło z alarm.gov.pl przed czasem, "
                    "dlatego uznano je za odwołane.",
                )
            elif kind == _CANCELLED and message is None:
                if self._waited(identifier, kind, now) < TEXT_WAIT:
                    if known:
                        kept.append(known)
                    continue
                message = _own_cancel(
                    identifier,
                    entry,
                    known,
                    "Ostrzeżenie zostało odwołane. Szczegóły: alarm.gov.pl",
                )

            seen[identifier] = {**entry, "closed": True}
            if (
                kind not in (_CANCELLED, _UPDATED)
                or message is None
                or message["identifier"] in before
                or (over is not None and now - over > TOO_LATE)
            ):
                continue
            cancelled = kind == _CANCELLED
            priority = entry["priority"] if cancelled else message.get("priority")
            events.append(
                AlertEvent(
                    TYPE_CANCELLED if cancelled else TYPE_UPDATED,
                    message,
                    priority,
                    identifier,
                    entry.get("headline"),
                )
            )
            # Bez „expires”: ta wersja nie obejmuje obszaru, więc nie ma czego pilnować
            seen[message["identifier"]] = {
                "at": now.isoformat(),
                "notified": True,
                "priority": priority,
                "headline": message.get("headline"),
            }
        return events, kept
