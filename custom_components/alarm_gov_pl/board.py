"""Plansza na ekranach: które konta ją widzą i co teraz pokazują."""

from __future__ import annotations

from collections.abc import Callable
import logging
import time
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.http import KEY_HASS, HomeAssistantView
from homeassistant.components.media_player import async_process_play_media_url
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store

from .const import DOMAIN, EVENT_ACK, EVENT_ALERT
from .czytanie import async_get_reading, async_own_phones
from .logic import (
    LEVELS,
    TYPE_ALL_CLEAR,
    TYPE_CANCELLED,
    TYPE_NEW,
    TYPE_UPDATED,
    is_over,
    rank,
    text_color,
)

_LOGGER = logging.getLogger(__name__)

_DATA = f"{DOMAIN}_plansza"
_IMAGE_URL = f"/api/{DOMAIN}/plansza"
_RECENT = 3600
_HOME_ALARM = "agrestbobo/dom.yaml"
_KEEP = 200
_FIELDS = (
    "identifier",
    "priority",
    "headline",
    "area",
    "instruction",
    "sender",
    "sent",
    "expires",
    "previous_expires",
    "exercise",
    "test",
    "color",
)


class Boards:
    """Ostatnie ostrzeżenia i plansze, które je pokazują."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.ekrany")
        self.users: list[str] = []
        # Konta bez przycisku „Wycisz alarm”. Nowe konta go mają
        self.blocked: list[str] = []
        self._recent: dict[str, tuple[float, dict[str, Any]]] = {}
        self._shown: dict[str, CALLBACK_TYPE] = {}
        self._listeners: set[Callable[[], None]] = set()

    async def async_load(self) -> None:
        """Wczytaj wybrane konta."""
        data = await self._store.async_load() or {}
        self.users = data.get("users", [])
        self.blocked = data.get("blocked", [])

    async def async_set_users(self, users: list[str]) -> None:
        """Zapisz konta, na których pokazuje się plansza."""
        self.users = list(dict.fromkeys(users))
        await self._async_save()

    async def async_set_blocked(self, users: list[str]) -> None:
        """Zapisz konta bez przycisku „Wycisz alarm”."""
        self.blocked = list(dict.fromkeys(users))
        await self._async_save()

    async def _async_save(self) -> None:
        await self._store.async_save({"users": self.users, "blocked": self.blocked})
        self._notify()

    @callback
    def async_remember(self, alert: dict[str, Any]) -> None:
        """Zapamiętaj zgłoszone ostrzeżenie. Wywoływać przed zdarzeniem."""
        if alert["type"] in (TYPE_NEW, TYPE_UPDATED):
            # Ten sam komunikat może zgłosić kilka obszarów, liczy się pierwszy raz
            old = self.async_get(alert["identifier"]) or {}
            alert = {
                **alert,
                "reported_at": old.get("reported_at")
                or alert.get("reported_at")
                or time.time(),
                "entries": [*old.get("entries", []), alert.get("entry_id")],
            }
            self._recent[alert["identifier"]] = (self._hass.loop.time(), alert)
        while len(self._recent) > _KEEP:
            self._recent.pop(next(iter(self._recent)))

    @callback
    def async_recent(self) -> list[str]:
        """Z ostatniej godziny i te z widoczną planszą, bez odwołanych, od najnowszego."""
        oldest = self._hass.loop.time() - _RECENT
        return [
            key
            for key, (at, _) in reversed(self._recent.items())
            if at >= oldest or key in self._shown
        ]

    @callback
    def async_alarm(self, user_id: str, is_admin: bool) -> dict[str, Any]:
        """Co karta z mapą musi wiedzieć, żeby pokazać „Wycisz alarm”.

        Alarm trwa, gdy wisi plansza albo działa automatyzacja „Alarm w domu”.
        Stan automatyzacji ekran zna sam, więc dostaje tylko jej nazwę.
        """
        return {
            "allowed": is_admin or user_id not in self.blocked,
            "board": bool(self._shown),
            "automations": home_alarms(self._hass),
        }

    @callback
    def async_get(self, identifier: str) -> dict[str, Any] | None:
        """Zwróć zapamiętane ostrzeżenie."""
        found = self._recent.get(identifier)
        return found[1] if found else None

    @callback
    def async_next(
        self,
        identifier: str,
        since: float,
        wanted: Callable[[dict[str, Any]], bool],
        acked: set[str],
        queue: str = "",
    ) -> tuple[str, dict[str, Any]]:
        """Co ma zrobić trwający alarm w domu.

        trwa, koniec, zmiana (nowa treść tego samego ostrzeżenia, syrena bez przerwy)
        albo przejecie (nowe, co najmniej tak samo pilne: alarm zaczyna się od początku).

        queue, gdy głośniki czytają treść, tak jak kolejka na telefonie: „czekaj” = trwa
        pierwsze czytanie, więc przerwie je tylko pilniejsze, „dalej” = kolej na następne.
        """
        current = self.async_get(identifier)
        # Bez obecnego (odwołane) każde nowe jest wystarczająco pilne
        level = rank(current["priority"]) if current else len(LEVELS) + 1
        fresh = [
            alert
            for _, alert in self._recent.values()
            # Próbna plansza nie jest zgłoszeniem i nie ma tej godziny
            if alert.get("reported_at", 0) > since
            and alert["identifier"] != identifier
            and alert["identifier"] not in acked
            and not is_over(alert.get("expires"))
        ]
        other = [
            alert
            for alert in fresh
            if alert.get("original_identifier") != identifier
            and wanted(alert)
            and rank(alert["priority"]) <= level
        ]
        if queue == "czekaj" and current and identifier not in acked:
            other = [alert for alert in other if rank(alert["priority"]) < level]
        if other:
            # Przy równych najnowsze, tak jak na planszy, a w kolejce po kolei
            return "przejecie", min(
                other if queue else reversed(other),
                key=lambda alert: rank(alert["priority"]),
            )
        if identifier in acked:
            return "koniec", {}
        for alert in reversed(fresh):
            if alert.get("original_identifier") != identifier:
                continue
            if not wanted(alert):
                return "koniec", {}
            urgent = rank(alert["priority"]) < level
            return "przejecie" if urgent and current else "zmiana", alert
        if current is None or is_over(current.get("expires")):
            return "koniec", {}
        return "trwa", {}

    @callback
    def async_area(self, headline: str) -> str:
        """Obszary zgłoszonych ostrzeżeń o tym tytule."""
        found = [item for _, item in self._recent.values()]
        return " ".join(
            f"{item.get('area') or ''} {' '.join(item.get('voivodeships') or [])}"
            for item in found
            if item.get("headline") == headline
        )

    @callback
    def async_shorts(self, headline: str) -> list[str]:
        """Krótkie teksty urzędowe ostrzeżeń o tym tytule."""
        return [
            item["short_message"]
            for _, item in self._recent.values()
            if item.get("headline") == headline and item.get("short_message")
        ]

    @callback
    def async_show(self, identifier: str, seconds: int) -> None:
        """Pokaż planszę na wybranych ekranach."""
        self._drop(identifier)

        @callback
        def timeout(_now: Any) -> None:
            self._shown.pop(identifier, None)
            self._notify()

        self._shown[identifier] = async_call_later(self._hass, seconds, timeout)
        self._notify()

    @callback
    def async_sample(self, color: str) -> str:
        """Przygotuj próbną planszę. Nie wysyła żadnych powiadomień."""
        self._recent["TEST-PLANSZA"] = (
            self._hass.loop.time(),
            {
                "identifier": "TEST-PLANSZA",
                "priority": "P1",
                "headline": "próba planszy",
                "area": "Tu będzie obszar ostrzeżenia",
                "instruction": "Tu będzie instrukcja, co robić. Nie ma zagrożenia.",
                "sender": "Home Assistant (próba)",
                "test": True,
                "color": color,
            },
        )
        return "TEST-PLANSZA"

    @callback
    def async_hide(self, identifier: str) -> None:
        """Schowaj planszę."""
        if self._drop(identifier):
            self._notify()

    @callback
    def _drop(self, identifier: str) -> bool:
        cancel = self._shown.pop(identifier, None)
        if cancel:
            cancel()
        return cancel is not None

    @callback
    def async_current(self, user_id: str) -> dict[str, Any] | None:
        """Najpilniejsza plansza dla konta, przy równych najnowsza."""
        if user_id not in self.users:
            return None
        alerts = [
            alert for key in reversed(self._shown) if (alert := self.async_get(key))
        ]
        if not alerts:
            return None
        alert = min(alerts, key=lambda item: rank(item["priority"]))
        return {key: alert.get(key) for key in _FIELDS} | {
            "ink": text_color(alert["color"])
        }

    @callback
    def async_on_ack(self, event: Event) -> None:
        """Potwierdzone, więc planszę można schować. Uciszony sam telefon jej nie chowa."""
        if event.data.get("telefon"):
            return
        self.async_hide(event.data["identifier"])

    @callback
    def async_on_alert(self, event: Event) -> None:
        """Odwołane albo zastąpione nowszą treścią."""
        original = event.data.get("original_identifier")
        if not original:
            return
        if event.data["type"] in (TYPE_CANCELLED, TYPE_ALL_CLEAR):
            self._recent.pop(original, None)
            self.async_hide(original)
        elif event.data["type"] == TYPE_UPDATED and self._drop(original):
            self.async_show(event.data["identifier"], _RECENT // 2)

    @callback
    def async_listen(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Powiadamiaj o każdej zmianie planszy."""
        self._listeners.add(update)
        return lambda: self._listeners.discard(update)

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    @callback
    def async_image_url(self, identifier: str) -> str | None:
        """Adres obrazu dla Google Cast. Brak obrazu nie może wstrzymać alarmu."""
        try:
            return async_process_play_media_url(
                self._hass, f"{_IMAGE_URL}/{identifier}.png"
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Bez obrazu planszy: %s", err)
            return None


def home_alarms(hass: HomeAssistant) -> list[str]:
    """Automatyzacje ze schematu „Alarm w domu”."""
    if "automation" not in hass.config.components:
        return []
    from homeassistant.components.automation import automations_with_blueprint

    return automations_with_blueprint(hass, _HOME_ALARM)


def _draw(alert: dict[str, Any]) -> bytes:
    from .image import render

    return render(alert)


class BoardImageView(HomeAssistantView):
    """Obraz ostrzeżenia. Wymaga podpisanego adresu."""

    url = f"{_IMAGE_URL}/{{name}}"
    name = f"api:{DOMAIN}:plansza"

    async def get(self, request: web.Request, name: str) -> web.Response:
        """Narysuj planszę zapamiętanego ostrzeżenia."""
        hass = request.app[KEY_HASS]
        alert = (await async_get_boards(hass)).async_get(name.removesuffix(".png"))
        if alert is None:
            return web.Response(status=404)
        body = await hass.async_add_executor_job(_draw, alert)
        return web.Response(body=body, content_type="image/png")


async def async_get_boards(hass: HomeAssistant) -> Boards:
    """Zwróć wspólne plansze."""
    if _DATA not in hass.data:
        boards = Boards(hass)
        await boards.async_load()
        hass.data.setdefault(_DATA, boards)
    return hass.data[_DATA]


async def async_setup_boards(hass: HomeAssistant) -> None:
    """Podłącz plansze do zdarzeń i widoku."""
    boards = await async_get_boards(hass)
    hass.bus.async_listen(EVENT_ACK, boards.async_on_ack)
    hass.bus.async_listen(EVENT_ALERT, boards.async_on_alert)
    hass.http.register_view(BoardImageView)
    for command in (
        _ws_board,
        _ws_alarm,
        _ws_users,
        _ws_set_users,
        _ws_silence,
        _ws_set_silence,
    ):
        websocket_api.async_register_command(hass, command)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/board"})
@websocket_api.async_response
async def _ws_board(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Przekazuj ekranowi planszę, gdy jego konto jest wybrane."""
    boards = await async_get_boards(hass)
    user = connection.user
    last: list[Any] = [None]

    @callback
    def update() -> None:
        board = boards.async_current(user.id)
        if board != last[0]:
            last[0] = board
            connection.send_event(msg["id"], {"board": board, "user": user.name})

    connection.subscriptions[msg["id"]] = boards.async_listen(update)
    connection.send_result(msg["id"])
    # Pierwszy stan zawsze, żeby po przerwie w sieci stara plansza nie została
    last[0] = boards.async_current(user.id)
    connection.send_event(msg["id"], {"board": last[0], "user": user.name})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/alarm"})
@websocket_api.async_response
async def _ws_alarm(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Przekazuj karcie z mapą, czy jest co wyciszać i czy to konto może."""
    boards = await async_get_boards(hass)
    reading = async_get_reading(hass)
    user = connection.user
    last: list[Any] = [None]

    @callback
    def update() -> None:
        # Telefon mógł dojść w trakcie, więc sprawdzamy za każdym razem
        own = async_own_phones(hass, user.id)
        alarm = {
            **boards.async_alarm(user.id, user.is_admin),
            "phone": bool(reading.ringing(own)),
        }
        if alarm != last[0]:
            last[0] = alarm
            connection.send_event(msg["id"], alarm)

    stops = boards.async_listen(update), reading.async_listen(update)

    @callback
    def stop() -> None:
        for unsubscribe in stops:
            unsubscribe()

    connection.subscriptions[msg["id"]] = stop
    connection.send_result(msg["id"])
    update()


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/screens"})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_users(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Konta w Home Assistancie i to, które pokazują planszę."""
    boards = await async_get_boards(hass)
    connection.send_result(
        msg["id"],
        [
            {
                "id": user.id,
                "name": user.name,
                "selected": user.id in boards.users,
                "admin": user.is_admin,
                "silence": user.is_admin or user.id not in boards.blocked,
            }
            for user in await hass.auth.async_get_users()
            if user.is_active and not user.system_generated
        ],
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_screens",
        vol.Required("users"): vol.All([str], vol.Length(max=100)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set_users(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz konta, na których pokazuje się plansza."""
    await (await async_get_boards(hass)).async_set_users(msg["users"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/silence"})
@websocket_api.async_response
async def _ws_silence(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Czy to konto ma w widoku Alerty przycisk „Wycisz alarm”."""
    boards = await async_get_boards(hass)
    user = connection.user
    connection.send_result(msg["id"], user.is_admin or user.id not in boards.blocked)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_silence",
        vol.Required("blocked"): vol.All([str], vol.Length(max=100)),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set_silence(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz konta bez przycisku „Wycisz alarm”."""
    await (await async_get_boards(hass)).async_set_blocked(msg["blocked"])
    connection.send_result(msg["id"])
