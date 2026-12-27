"""Tempo czytania na głos: jedno dla telefonów i głośników, żeby wszędzie było równo."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

from .api import AlarmGovPlError
from .board import home_alarms
from .const import DOMAIN, EVENT_ALERT
from .czytanie import async_get_reading
from .logic import VOICES, clean_pace, reading_seconds, slowest, spoken
from .source import async_get_source

_DATA = f"{DOMAIN}_tempo"
_SPEAKERS = "dom"
_SAMPLE = "przyklad"
_START = "Próba. Nie ma zagrożenia. "
_EXAMPLE = {
    "priority": "P2",
    "headline": "Silny wiatr",
    "area": "Kraków, powiat krakowski, powiat wielicki",
    "instruction": (
        "Zamknij okna i drzwi. Zabierz z balkonu rzeczy, które może porwać wiatr. "
        "Nie parkuj pod drzewami. Jeżeli jesteś na zewnątrz, wejdź do budynku. "
        "Trzymaj się z daleka od drzew, linii energetycznych i rusztowań. "
        "Śledź komunikaty i stosuj się do poleceń służb."
    ),
}


def _speakers(value: Any) -> tuple[list[str], list[str]]:
    """Głośniki i silnik mowy z ustawień alarmu w domu, gdziekolwiek są."""
    players, engines = [], []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("glosniki", "glos"):
                found = [item] if isinstance(item, str) else list(item or [])
                (players if key == "glosniki" else engines).extend(found)
            else:
                more = _speakers(item)
                players, engines = players + more[0], engines + more[1]
    return players, engines


class Pace:
    """Zapisane tempo i przerwa oraz próby czytania."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.tempo")
        self.settings = clean_pace({})
        self._alerts: dict[str, dict[str, Any]] = {}
        self._trial: tuple[str, asyncio.Task[None]] | None = None

    async def async_load(self) -> None:
        """Wczytaj ustawienia."""
        self.settings = clean_pace(await self._store.async_load())
        self._hass.bus.async_listen(EVENT_ALERT, self._async_on_alert)

    async def async_set(self, change: dict[str, Any]) -> None:
        """Zapisz zmianę. Brakujące pola zostają."""
        self.settings = clean_pace({**self.settings, **change})
        await self._store.async_save(self.settings)

    def seconds(self, text: str) -> float:
        """Ile potrwa czytanie tego tekstu."""
        return reading_seconds(text, self.settings["speed"])

    def voice(self, alert: dict[str, Any], chosen: dict[str, Any] | None = None) -> str:
        """Co czytać, według wyboru w karcie."""
        chosen = chosen or self.settings
        end = dt_util.parse_datetime(str(alert.get("expires") or ""))
        until = ""
        if end:
            end, today = dt_util.as_local(end), dt_util.now().date()
            days = {0: "dziś", 1: "jutro"}
            day = days.get((end.date() - today).days, f"{end:%d.%m}")
            until = f"{day}, {end:%H:%M}"
        return spoken(alert, chosen["mode"], chosen["own"], until)

    def _home(self) -> tuple[list[str], str]:
        component = self._hass.data.get("automation")
        for entity_id in home_alarms(self._hass):
            entity = component.get_entity(entity_id) if component else None
            inputs = getattr(entity, "_blueprint_inputs", None) or getattr(
                entity, "raw_config", None
            )
            players, engines = _speakers(inputs or {})
            if players and engines:
                return players, engines[0]
        return [], ""

    def voices(self) -> dict[str, str]:
        """Kto umie czytać: telefony z Androidem i głośniki z alarmu w domu."""
        found = {}
        for entry in self._hass.config_entries.async_entries("mobile_app"):
            name = entry.data.get("device_name") or entry.title
            service = f"mobile_app_{slugify(name)}"
            if entry.data.get(
                "manufacturer"
            ) != "Apple" and self._hass.services.has_service("notify", service):
                found[service] = entry.title
        if self._home()[0]:
            found[_SPEAKERS] = "Głośniki w domu"
        return found

    def _history(self) -> dict[str, dict[str, Any]]:
        """Ostatnie ostrzeżenia ze wszystkich obszarów, od najnowszego."""
        rows = {
            row["identifier"]: row
            for entry in self._hass.config_entries.async_loaded_entries(DOMAIN)
            for row in entry.runtime_data.past
            if not str(row.get("headline")).upper().startswith("ODWO")
        }
        newest = sorted(rows.values(), key=lambda row: str(row["sent"]), reverse=True)
        return {row["identifier"]: row for row in newest[:8]}

    def shown(self) -> dict[str, Any]:
        """Wszystko, co rysuje karta."""
        voices = self.voices()
        return {
            **self.settings,
            "voices": [{"id": key, "name": name} for key, name in voices.items()],
            "texts": [
                {
                    key: row.get(key)
                    for key in ("identifier", "priority", "headline", "sent", "area")
                }
                for row in self._history().values()
            ],
        }

    async def _alert(self, identifier: str) -> dict[str, Any]:
        if identifier == _SAMPLE:
            end = dt_util.now().replace(hour=23, minute=0)
            return {**_EXAMPLE, "expires": end.isoformat()}
        if identifier in self._alerts:
            return self._alerts[identifier]
        if identifier not in self._history():
            raise ValueError("Nie ma już tego ostrzeżenia na liście")
        full = await async_get_source(self._hass).details(identifier)
        alert = {
            "headline": full.get("headline") or full.get("event"),
            "area": full.get("areaDesc"),
            "instruction": full.get("instruction"),
            "priority": full.get("priority"),
            "expires": full.get("expiresAt"),
        }
        self._alerts[identifier] = alert
        return alert

    async def async_preview(
        self, identifier: str, change: dict[str, Any]
    ) -> dict[str, Any]:
        """Jak zabrzmi wybór, także jeszcze niezapisany."""
        text = self.voice(await self._alert(identifier), clean_pace(change))
        return {"preview": text, "preview_seconds": self.seconds(text)}

    async def async_try(
        self, voice: str, identifier: str, times: int
    ) -> dict[str, Any]:
        """Przeczytaj na głos, bez syreny i świateł."""
        if voice not in self.voices():
            raise ValueError("Nie widzę tego urządzenia")
        alarms = [self._hass.states.get(name) for name in home_alarms(self._hass)]
        if async_get_reading(self._hass).busy() or any(
            state and state.attributes.get("current") for state in alarms
        ):
            raise ValueError("Trwa ostrzeżenie. Najpierw je potwierdź")
        await self.async_stop()
        alert = await self._alert(identifier)
        # Do pomiaru zawsze pełna treść, bo z krótkiej wynik byłby niedokładny
        text = _START + (spoken(alert) if times == 1 else self.voice(alert))
        # Pierwsze czytanie od razu, żeby błąd był widoczny w karcie
        await self._speak(voice, text)
        wait = self.seconds(text) + self.settings["pause"]
        task = self._hass.async_create_background_task(
            self._repeat(voice, text, wait, times - 1), f"{DOMAIN}_tempo"
        )
        self._trial = (voice, task)
        return {"characters": len(text), "seconds": wait * times}

    async def _repeat(self, voice: str, text: str, wait: float, times: int) -> None:
        for _ in range(times):
            await asyncio.sleep(wait)
            await self._speak(voice, text)
        # Do końca czytania prawdziwe ostrzeżenie ma co przerwać
        await asyncio.sleep(wait * 1.5)

    async def _speak(self, voice: str, text: str) -> None:
        call = self._hass.services.async_call
        if voice == _SPEAKERS:
            players, engine = self._home()
            data = {"entity_id": engine, "media_player_entity_id": players}
            await call("tts", "speak", {**data, "message": text}, blocking=True)
            return
        data = {"tts_text": text, "ttl": 0, "priority": "high"}
        await call("notify", voice, {"message": "TTS", "data": data}, blocking=True)

    async def async_stop(self) -> None:
        """Przerwij próbę."""
        if self._trial is None:
            return
        (voice, task), self._trial = self._trial, None
        if task.done():
            return
        task.cancel()
        call = self._hass.services.async_call
        if voice == _SPEAKERS:
            data = {"entity_id": self._home()[0]}
            await call("media_player", "media_stop", data, blocking=True)
        else:
            await call("notify", voice, {"message": "command_stop_tts"}, blocking=True)

    async def _async_on_alert(self, _event: Event) -> None:
        """Prawdziwe ostrzeżenie jest ważniejsze niż próba."""
        await self.async_stop()

    async def async_measure(self, voice: str, characters: int, seconds: float) -> None:
        """Zapisz pomiar. Dla całego domu liczy się najwolniejszy głos."""
        voices = self.voices()
        speed = characters / seconds
        if voice not in voices or not 4 <= speed <= 40:
            raise ValueError(
                "Wynik się nie zgadza. Zmierz jeszcze raz, do końca czytania"
            )
        old = {k: v for k, v in self.settings["measured"].items() if k in voices}
        measured = {**old, voice: round(speed, 1)}
        await self.async_set({"measured": measured, "speed": slowest(measured)})


async def async_get_pace(hass: HomeAssistant) -> Pace:
    """Zwróć wspólne tempo."""
    if _DATA not in hass.data:
        pace = hass.data[_DATA] = Pace(hass)
        await pace.async_load()
    return hass.data[_DATA]


@callback
def async_setup_pace(hass: HomeAssistant) -> None:
    """Podłącz polecenia karty."""
    websocket_api.async_register_command(hass, _ws_pace)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/pace",
        vol.Optional("action", default="show"): vol.In(
            ("show", "set", "try", "stop", "measure", "preview")
        ),
        vol.Optional("speed"): vol.Coerce(float),
        vol.Optional("pause"): vol.Coerce(float),
        vol.Optional("mode"): vol.In(VOICES),
        vol.Optional("own"): vol.All(str, vol.Length(max=500)),
        vol.Optional("voice", default=""): str,
        vol.Optional("identifier", default=_SAMPLE): vol.All(str, vol.Length(max=120)),
        vol.Optional("times", default=1): vol.All(int, vol.Range(min=1, max=2)),
        vol.Optional("characters", default=0): vol.All(int, vol.Range(min=0, max=9999)),
        vol.Optional("seconds", default=1): vol.All(
            vol.Coerce(float), vol.Range(min=1, max=900)
        ),
    }
)
@websocket_api.async_response
async def _ws_pace(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Jedno polecenie karty. Odpowiada nowym stanem."""
    pace, more = await async_get_pace(hass), {}
    try:
        if msg["action"] == "set":
            keys = ("speed", "pause", "mode", "own")
            await pace.async_set({key: msg[key] for key in keys if key in msg})
        elif msg["action"] == "preview":
            change = {key: msg[key] for key in ("mode", "own") if key in msg}
            more = await pace.async_preview(msg["identifier"], change)
        elif msg["action"] == "try":
            more = await pace.async_try(msg["voice"], msg["identifier"], msg["times"])
        elif msg["action"] == "stop":
            await pace.async_stop()
        elif msg["action"] == "measure":
            # Najpierw zapis, bo przerwanie niczego już nie zmienia
            await pace.async_measure(msg["voice"], msg["characters"], msg["seconds"])
            await pace.async_stop()
    except (ValueError, AlarmGovPlError) as err:
        connection.send_error(msg["id"], "failed", str(err))
        return
    except Exception as err:  # noqa: BLE001 - np. telefon bez zasięgu albo silnik mowy
        connection.send_error(msg["id"], "failed", f"Nie udało się przeczytać: {err}")
        return
    connection.send_result(msg["id"], {**pace.shown(), **more})
