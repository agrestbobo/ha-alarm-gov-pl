"""Czy ktoś inny nadał już to samo ostrzeżenie na kanale MeshCore albo Meshtastic."""

from __future__ import annotations

from collections import deque

from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN
from .logic import same_warning

_DATA = f"{DOMAIN}_radio"
_EVENT = "meshcore_message"
_MESH_EVENT = "meshtastic_api_text_message"
_KEEP = 30 * 60


class Radio:
    """Pamięta cudze wiadomości z kanałów z ostatnich 30 minut."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Zacznij słuchać. Bez integracji sieci zdarzeń po prostu nie ma."""
        self._hass = hass
        self._heard: deque[tuple[float, str, str, str]] = deque(maxlen=300)
        # Numer kanału Meshtastic w danym węźle i nazwa, pod którą zna go schemat
        self.mesh: dict[tuple[str, int | None], str] = {}
        hass.bus.async_listen(_EVENT, self._async_heard)
        hass.bus.async_listen(_MESH_EVENT, self._async_mesh)

    @callback
    def _async_heard(self, event: Event) -> None:
        data = event.data
        if data.get("message_type") != "channel" or data.get("outgoing"):
            return
        self._add(data.get("channel"), data.get("sender_name"), data.get("message"))

    @callback
    def _async_mesh(self, event: Event) -> None:
        data = event.data.get("data") or {}
        where = (event.data.get("config_entry_id"), (data.get("to") or {}).get("channel"))
        if channel := self.mesh.get(where):
            self._add(channel, data.get("from_long_name"), data.get("message"))

    def _add(self, channel: str | None, sender: str | None, message: str | None) -> None:
        self._heard.append(
            (
                self._hass.loop.time(),
                str(channel or "").lower(),
                str(sender or "?"),
                str(message or ""),
            )
        )

    @callback
    def async_find(self, headline: str, channels: list[str]) -> dict[str, str]:
        """Najnowsza cudza wiadomość o tym samym. Puste pola = nikt nie nadał."""
        wanted = {channel.strip().lower() for channel in channels}
        boards = self._hass.data.get(f"{DOMAIN}_plansza")
        area = boards.async_area(headline) if boards else ""
        shorts = boards.async_shorts(headline) if boards else []
        since = self._hass.loop.time() - _KEEP
        for at, channel, sender, message in reversed(self._heard):
            if (
                at >= since
                and channel in wanted
                and same_warning(message, headline, area, shorts)
            ):
                return {"kto": sender, "kanal": channel, "tresc": message}
        return {"kto": "", "kanal": "", "tresc": ""}


@callback
def async_get_radio(hass: HomeAssistant) -> Radio:
    """Zwróć wspólny nasłuch."""
    if _DATA not in hass.data:
        hass.data[_DATA] = Radio(hass)
    return hass.data[_DATA]
