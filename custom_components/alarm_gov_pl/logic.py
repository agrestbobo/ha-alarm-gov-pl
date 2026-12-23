"""Reguły PL-CAP bez zależności od Home Assistanta (łatwe do testowania)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

LEVELS = ("P1", "P2", "P3", "P4")
TYPE_NEW = "new"
TYPE_UPDATED = "updated"
TYPE_CANCELLED = "cancelled"
TYPE_ALL_CLEAR = "all_clear"
EVENT_TYPES = [TYPE_NEW, TYPE_UPDATED, TYPE_CANCELLED, TYPE_ALL_CLEAR]

SEEN_KEEP = timedelta(days=7)

SCOPE_COUNTRY = "kraj"
SCOPE_VOIVODESHIP = "wojewodztwo"
SCOPE_COUNTY = "powiat"
SCOPE_UNKNOWN = "nieznany"

VOIVODESHIPS = {
    "02": "dolnośląskie",
    "04": "kujawsko-pomorskie",
    "06": "lubelskie",
    "08": "lubuskie",
    "10": "łódzkie",
    "12": "małopolskie",
    "14": "mazowieckie",
    "16": "opolskie",
    "18": "podkarpackie",
    "20": "podlaskie",
    "22": "pomorskie",
    "24": "śląskie",
    "26": "świętokrzyskie",
    "28": "warmińsko-mazurskie",
    "30": "wielkopolskie",
    "32": "zachodniopomorskie",
}


@dataclass
class AlertEvent:
    """Zmiana, o której trzeba powiadomić."""

    type: str
    alert: dict[str, Any]
    priority: str
    original_id: str | None = None
    original_headline: str | None = None


def parse_time(value: Any) -> datetime | None:
    """Zamień czas ISO 8601 z API na datetime ze strefą."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


def rank(priority: Any) -> int:
    """1 = najpilniejszy. Nieznany poziom traktuj jak pilny, żeby go nie zgubić."""
    return LEVELS.index(priority) + 1 if priority in LEVELS else 1


def references(alert: dict[str, Any]) -> list[str]:
    """Identyfikatory poprzedników z pola references (sender,identifier,sent)."""
    result = []
    for item in str(alert.get("references") or "").split():
        parts = item.split(",")
        if len(parts) >= 2 and parts[1]:
            result.append(parts[1])
    return result


def area_codes(alert: dict[str, Any]) -> list[str]:
    """Kody TERYT obszaru, bez powtórzeń."""
    codes = [str(code.get("value")) for code in alert.get("geocodes") or []]
    return list(dict.fromkeys(code for code in codes if code != "None"))


def coverage(codes: list[str]) -> dict[str, Any]:
    """Zasięg ostrzeżenia, żeby łatwo rozdzielać je na kanały i odbiorców.

    scope = "powiat", gdy wszystkie kody leżą w jednym powiecie, "wojewodztwo",
    gdy obejmuje więcej powiatów lub województw, "kraj" dla całej Polski.
    """
    regions = sorted({code[:2] for code in codes if code[:2] in VOIVODESHIPS})
    counties = {code[:4] for code in codes if len(code) >= 4}
    if "PL" in codes or len(regions) == len(VOIVODESHIPS):
        scope = SCOPE_COUNTRY
        regions = sorted(VOIVODESHIPS)
    elif not regions:
        scope = SCOPE_UNKNOWN
    elif len(counties) == 1 and not any(len(code) == 2 for code in codes):
        scope = SCOPE_COUNTY
    else:
        scope = SCOPE_VOIVODESHIP
    return {
        "scope": scope,
        "voivodeship_codes": regions,
        "voivodeships": [VOIVODESHIPS[code] for code in regions],
    }


def is_exercise(alert: dict[str, Any]) -> bool:
    """Czy to ćwiczenie, test lub komunikat techniczny."""
    return alert.get("capStatus") != "Actual"


def is_all_clear(alert: dict[str, Any]) -> bool:
    """Osobna informacja o końcu zagrożenia, wysyłana jako zwykły Alert."""
    return alert.get("msgType") != "Cancel" and bool(alert.get("spo13Closure"))


def is_expired(alert: dict[str, Any], now: datetime) -> bool:
    """Czy minął czas obowiązywania. Brak czasu oznacza: nadal obowiązuje."""
    expires = parse_time(alert.get("expiresAt"))
    return expires is not None and expires <= now


def active_alerts(
    alerts: list[dict[str, Any]], now: datetime, exercises: bool, min_level: str
) -> list[dict[str, Any]]:
    """Ostrzeżenia, które obowiązują teraz, od najpilniejszego."""
    replaced = {ref for alert in alerts for ref in references(alert)}
    result = [
        alert
        for alert in alerts
        if alert.get("msgType") in ("Alert", "Update")
        and alert.get("state", "Published") == "Published"
        and not is_all_clear(alert)
        and not is_expired(alert, now)
        and (exercises or not is_exercise(alert))
        and rank(alert.get("priority")) <= rank(min_level)
        and alert["identifier"] not in replaced
    ]
    return sorted(
        sorted(result, key=lambda a: str(a.get("sentAt")), reverse=True),
        key=lambda a: rank(a.get("priority")),
    )


def find_events(
    alerts: list[dict[str, Any]],
    seen: dict[str, dict[str, Any]],
    now: datetime,
    exercises: bool,
    min_level: str,
) -> tuple[list[AlertEvent], dict[str, dict[str, Any]]]:
    """Porównaj odpowiedź API z tym, co już zgłoszono.

    Zwraca nowe zdarzenia i zaktualizowany rejestr. Rejestr trzyma też komunikaty
    pominięte (notified=False), żeby ich odwołanie nie wywołało powiadomienia.
    """
    oldest = (now - SEEN_KEEP).isoformat()
    seen = {key: value for key, value in seen.items() if value.get("at", "") >= oldest}
    events: list[AlertEvent] = []

    for alert in sorted(alerts, key=lambda a: str(a.get("sentAt"))):
        identifier = alert["identifier"]
        if identifier in seen or is_expired(alert, now):
            continue

        previous = [
            (ref, seen[ref])
            for ref in references(alert)
            if ref in seen and seen[ref].get("notified")
        ]
        priority = alert.get("priority")
        event: AlertEvent | None = None

        if alert.get("msgType") == "Cancel":
            if previous:
                ref, old = previous[0]
                event = AlertEvent(
                    TYPE_CANCELLED, alert, old["priority"], ref, old["headline"]
                )
        elif exercises or not is_exercise(alert):
            if previous or rank(priority) <= rank(min_level):
                kind = TYPE_NEW
                if is_all_clear(alert):
                    kind = TYPE_ALL_CLEAR
                elif previous:
                    kind = TYPE_UPDATED
                event = AlertEvent(
                    kind,
                    alert,
                    priority,
                    previous[0][0] if previous else None,
                    previous[0][1]["headline"] if previous else None,
                )

        if event:
            events.append(event)
        seen[identifier] = {
            "at": now.isoformat(),
            "notified": event is not None,
            "priority": event.priority if event else priority,
            "headline": alert.get("headline"),
        }

    return events, seen
