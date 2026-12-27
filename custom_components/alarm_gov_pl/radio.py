"""Czy ktoś inny nadał już to samo ostrzeżenie na kanale MeshCore."""

from __future__ import annotations

from collections import deque

from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN
from .logic import same_warning

_DATA = f"{DOMAIN}_radio"
_EVENT = "meshcore_message"
_KEEP = 30 * 60


class Radio:
    """Pamięta cudze wiadomości z kanałów z ostatnich 30 minut."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Zacznij słuchać. Bez integracji MeshCore zdarzeń po prostu nie ma."""
        self._hass = hass
        self._heard: deque[tuple[float, str, str, str]] = deque(maxlen=300)
        hass.bus.async_listen(_EVENT, self._async_heard)

    @callback
    def _async_heard(self, event: Event) -> None:
        data = event.data
        if data.get("message_type") != "channel" or data.get("outgoing"):
            return
        self._heard.append(
            (
                self._hass.loop.time(),
                str(data.get("channel") or "").lower(),
                str(data.get("sender_name") or "?"),
                str(data.get("message") or ""),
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
