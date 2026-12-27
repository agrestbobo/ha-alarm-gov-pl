"""Karta na liście zasobów dashboardu.

Plik karty podaje integracja, a ta wstaje później niż strona. Lista zasobów jest
gotowa od początku, a sam plik przeglądarka trzyma u siebie, więc karta zna swoje
miejsce już podczas uruchamiania i nie ma „Błędu konfiguracji”.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import DOMAIN, VERSION

_LOGGER = logging.getLogger(__name__)
# Obszary wstają równocześnie, a wpis ma być jeden
_LOCK = asyncio.Lock()
_FILE = "karta.js"
# Inny adres niż dla reszty plików, bo tylko ten przeglądarka ma zapamiętać
_URL = f"/{DOMAIN}_karta/{_FILE}"


async def _async_resources(hass: HomeAssistant) -> Any | None:
    """Lista zasobów albo nic, gdy dashboardy są prowadzone w plikach YAML."""
    found = getattr(hass.data.get("lovelace"), "resources", None)
    if not hasattr(found, "async_create_item"):
        return None
    await found.async_get_info()  # wczytuje listę, jeśli nikt jej jeszcze nie czytał
    return found


def _own(resources: Any) -> list[dict[str, Any]]:
    return [
        item
        for item in resources.async_items()
        if str(item.get("url", "")).split("?")[0] == _URL
    ]


async def async_serve_card(hass: HomeAssistant) -> None:
    """Podaj plik karty tak, żeby przeglądarka go zapamiętała."""
    path = Path(__file__).parent / "frontend" / _FILE
    await hass.http.async_register_static_paths(
        [StaticPathConfig(_URL, str(path), True)]
    )


async def async_add_resource(hass: HomeAssistant) -> None:
    """Dopisz kartę do listy. Kłopot z listą nie może zatrzymać integracji."""
    url = f"{_URL}?v={VERSION}"
    try:
        async with _LOCK:
            if (resources := await _async_resources(hass)) is None:
                return
            first, *rest = _own(resources) or [None]
            if first is None:
                await resources.async_create_item({"res_type": "module", "url": url})
            elif first["url"] != url:
                await resources.async_update_item(first["id"], {"url": url})
            for item in rest:
                await resources.async_delete_item(item["id"])
    except Exception:  # noqa: BLE001
        _LOGGER.warning("Nie udało się dopisać karty do zasobów", exc_info=True)


async def async_remove_resource(hass: HomeAssistant) -> None:
    """Usuń wpis razem z integracją."""
    try:
        if (resources := await _async_resources(hass)) is not None:
            for item in _own(resources):
                await resources.async_delete_item(item["id"])
    except Exception:  # noqa: BLE001
        _LOGGER.warning("Nie udało się usunąć karty z zasobów", exc_info=True)
