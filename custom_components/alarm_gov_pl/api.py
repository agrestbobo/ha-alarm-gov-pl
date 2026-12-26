"""Klient publicznego API alarm.gov.pl."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import API_TIMEOUT, API_URL, MAX_CACHE_AGE, USER_AGENT, WHOLE_COUNTRY
from .logic import clean_alert

_BIGGEST = 20_000_000  # bajtów, zwykle jest to ułamek megabajta
_IDENTIFIER = re.compile(r"^[A-Za-z0-9._-]{1,120}$")


class AlarmGovPlError(Exception):
    """Nie udało się pobrać poprawnych danych."""


class AlarmGovPlNotFound(AlarmGovPlError):
    """Serwer nie zna takiego komunikatu."""


def _usable(alerts: list[Any]) -> list[dict[str, Any]]:
    return [
        alert
        for item in alerts
        if (alert := clean_alert(item)) and _IDENTIFIER.match(alert["identifier"])
    ]


class AlarmGovPlClient:
    """Tylko odczyt, bez klucza i bez rejestracji."""

    def __init__(self, session: ClientSession) -> None:
        """Zapamiętaj sesję HTTP."""
        self._session = session

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        try:
            async with self._session.get(
                f"{API_URL}/{path}",
                params=params,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=ClientTimeout(total=API_TIMEOUT),
            ) as response:
                if response.status == 404:
                    raise AlarmGovPlNotFound(f"HTTP 404 dla {path}")
                if response.status != 200:
                    raise AlarmGovPlError(f"HTTP {response.status} dla {path}")
                # Przy awarii serwera pośredniego można dostać kopię sprzed wielu godzin
                age = response.headers.get("Age", "0")
                if age.isdigit() and int(age) > MAX_CACHE_AGE.total_seconds():
                    raise AlarmGovPlError(f"Nieaktualna kopia danych ({age} s)")
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    body += chunk
                    if len(body) > _BIGGEST:
                        raise AlarmGovPlError(f"Za duża odpowiedź dla {path}")
                return json.loads(body)
        except (ClientError, asyncio.TimeoutError, ValueError) as err:
            raise AlarmGovPlError(f"{type(err).__name__} dla {path}") from err

    async def active(self, teryt: str = WHOLE_COUNTRY) -> list[dict[str, Any]]:
        """Obowiązujące komunikaty. Odwołań tu nie ma, patrz koniec.py."""
        params = {"active": "true"}
        if teryt != WHOLE_COUNTRY:
            params["teryt"] = teryt
        data = await self._get("alerts", params)
        alerts = data.get("alerts") if isinstance(data, dict) else None
        if not isinstance(alerts, list):
            raise AlarmGovPlError("Odpowiedź bez listy alerts")
        return _usable(alerts)

    async def recent(self, teryt: str) -> list[dict[str, Any]]:
        """Ostatnie komunikaty dla obszaru, także zakończone (najwyżej 200)."""
        params = None if teryt == WHOLE_COUNTRY else {"teryt": teryt}
        data = await self._get("alerts", params)
        alerts = data.get("alerts") if isinstance(data, dict) else None
        if not isinstance(alerts, list):
            raise AlarmGovPlError("Odpowiedź bez listy alerts")
        return _usable(alerts)

    async def details(self, identifier: str) -> dict[str, Any]:
        """Pełna treść jednego komunikatu."""
        if not _IDENTIFIER.match(identifier):
            raise AlarmGovPlError("Niepoprawny identyfikator")
        data = await self._get(f"alerts/{identifier}")
        if not isinstance(data, dict):
            raise AlarmGovPlError("Niepoprawny opis komunikatu")
        return clean_alert({**data, "identifier": identifier}) or {}

    async def _areas(self, path: str, params: dict[str, str] | None) -> dict[str, str]:
        data = await self._get(f"teryt-dictionary/{path}", params)
        areas = {
            str(item["teryt"]): str(item["name"])
            for item in (data if isinstance(data, list) else [])
            if isinstance(item, dict) and item.get("teryt") and item.get("name")
        }
        if not areas:
            raise AlarmGovPlError("Pusty słownik obszarów")
        return areas

    async def voivodeships(self) -> dict[str, str]:
        """Kod TERYT i nazwa województw."""
        return await self._areas("wojewodztwa", None)

    async def counties(self, voivodeship: str) -> dict[str, str]:
        """Kod TERYT i nazwa powiatów w województwie."""
        return await self._areas("powiaty", {"wojewodztwo": voivodeship})

    async def communes(self, county: str) -> dict[str, str]:
        """Kod TERYT i nazwa gmin w powiecie."""
        return await self._areas("gminy", {"powiat": county})
