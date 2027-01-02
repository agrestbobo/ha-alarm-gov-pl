"""Nadawanie przez radio: w kolejce czatu „Mesh Radio Chat + Bot”, a bez niego prosto.

Ten sam plik jest w integracjach „Ostrzeżenia dla Polski” i „Strażnik sieci dla UniFi”.
Integracja mówi dokąd, a czat kto pierwszy i którym węzłem. Gdy czatu nie ma albo nie
przyjmie wiadomości, idzie ona przez integrację danej sieci.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable
from dataclasses import dataclass, field, replace
import logging
import re
import time
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started

_LOGGER = logging.getLogger(__name__)

CHAT = "mesh_radio_chat"
NETS = {"meshcore": "MeshCore", "meshtastic": "Meshtastic"}
_ANSWER = 5  # sekund na odpowiedź czatu
_RESULT = 40  # sekund na powtórzenia po nadaniu bez czatu
_GAP = "agrestbobo_radio"  # wspólny odstęp obu integracji, gdy nadają same
_AGAIN = (0, 10, 30, 60, 120, 300)  # po tylu sekundach zgłaszamy się jeszcze raz, gdy czat dopiero wstaje
_MC_OPTION = re.compile(r"^(.*) \((\d+)\)$")
_MT_KEY = bytes.fromhex("d4f1bb3a20290759f0bcffabcf4e6901")


@dataclass(frozen=True)
class Place:
    """Kanał albo osoba w jednej sieci."""

    net: str  # meshcore albo meshtastic
    name: str
    person: bool = False
    number: int | None = None  # numer kanału w węźle
    key: str = ""  # początek klucza osoby albo urządzenie Meshtastic
    entry: str = ""  # wpis integracji, czyli węzeł
    region: str = ""
    open: bool = False  # czyta go każdy


@dataclass
class Result:
    """Co się stało z wiadomością."""

    sent: str = ""  # numer wysyłki. Pusty = nie wiadomo, czy wyszła
    count: int = 0  # ile powtórzeń słychać, a przy osobie 1 = potwierdziła
    done: bool = False
    reason: str = ""
    queued: bool = False  # szła przez czat
    _mark: asyncio.Event = field(default_factory=asyncio.Event, repr=False)

    def set(self, **values: Any) -> None:
        """Zapisz stan i obudź czekającego."""
        for name, value in values.items():
            setattr(self, name, max(self.count, value) if name == "count" else value)
        self._mark.set()

    async def wait(self, seconds: float) -> None:
        """Poczekaj na ostatnie słowo."""
        try:
            async with asyncio.timeout(seconds):
                while not self.done:
                    self._mark.clear()
                    await self._mark.wait()
        except TimeoutError:
            pass


def is_open(net: str, name: str, key: bytes | None = None) -> bool:
    """Czy kanał czyta każdy. W Meshtastic decyduje klucz, a nieznany traktujemy jak publiczny."""
    if net == "meshcore":
        return name.startswith("#") or name.lower() == "public"
    return key is None or len(key) <= 1 or key[:-1] == _MT_KEY[:-1]


def mesh_channels(rows: list[dict[str, Any]], names: dict[int, str]) -> list[tuple[int, str, bool]]:
    """Włączone kanały Meshtastic: numer, nazwa i czy czyta go każdy."""
    rows = [row for row in rows if row.get("role") in ("PRIMARY", "SECONDARY")]
    keys = {row["index"]: base64.b64decode((row.get("settings") or {}).get("psk") or "") for row in rows}
    main = next((keys[row["index"]] for row in rows if row["role"] == "PRIMARY"), b"")
    found: list[tuple[int, str, bool]] = []
    for row in sorted(rows, key=lambda row: row["index"]):
        index = row["index"]
        name = str((row.get("settings") or {}).get("name") or names.get(index) or index).strip()
        if name in (item[1] for item in found):
            name = f"{name} ({index})"
        # Kanał dodatkowy bez klucza używa klucza głównego
        found.append((index, name, is_open("meshtastic", name, keys[index] or main)))
    return found


class Sender:
    """Wysyła wiadomości jednej integracji."""

    def __init__(self, hass: HomeAssistant, source: str, name: str, kinds: dict[str, dict[str, str]]) -> None:
        """Kinds: rodzaje z nazwą i proponowanym miejscem w kolejce czatu."""
        self._hass = hass
        self._source = source
        self._name = name
        self._kinds = kinds
        self._known = False
        self._deaf: float | None = None  # od kiedy czat nie odpowiada
        self._later: CALLBACK_TYPE | None = None

    # ---- czat ----

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Zgłoś się do czatu, żeby administrator widział wiersze, zanim cokolwiek wyjdzie."""

        @callback
        def appeared(event: Event) -> None:
            # Czat zainstalowany albo włączony później niż ta integracja
            if (event.data.get("domain"), event.data.get("service")) == (CHAT, "register_messages"):
                self._try_later(1)

        async def started(_hass: HomeAssistant) -> None:
            await self._introduce(0)

        stop = [
            async_at_started(self._hass, started),
            self._hass.bus.async_listen("service_registered", appeared),
            self._hass.bus.async_listen("homeassistant_stop", lambda _event: self._cancel()),
        ]

        @callback
        def close() -> None:
            self._cancel()
            for off in stop:
                off()

        return close

    @callback
    def _cancel(self) -> None:
        if self._later:
            self._later()
            self._later = None

    @callback
    def _try_later(self, attempt: int) -> None:
        async def again(_now: Any) -> None:
            self._later = None
            await self._introduce(attempt)

        self._cancel()
        self._later = async_call_later(self._hass, _AGAIN[attempt], again)

    async def _introduce(self, attempt: int) -> None:
        # Akcje czatu są od razu, a sam czat wstaje dopiero po połączeniu z węzłem
        if not self._hass.services.has_service(CHAT, "register_messages") or await self.async_register():
            return
        if attempt + 1 < len(_AGAIN):
            self._try_later(attempt + 1)

    async def async_register(self) -> bool:
        """Zgłoś rodzaje wiadomości. Fałsz = czatu nie ma albo jeszcze nie wstał."""
        answer = await self._chat(
            "register_messages", {"source": self._source, "name": self._name, "kinds": self._kinds}
        )
        self._known = answer is not None
        return self._known

    async def async_state(self) -> dict[str, Any]:
        """Do panelu: ok, silent (czat nie odpowiada), old (nie ma jeszcze kolejki) albo none (nie ma czatu)."""
        entries = self._hass.config_entries.async_entries(CHAT)
        # Akcje zostają po usunięciu czatu aż do ponownego uruchomienia, więc liczy się wpis
        if not any(not entry.disabled_by for entry in entries):
            return {"state": "none", "since": None}
        # Czat sprzed 0.29 działa, tylko nie przyjmuje cudzych wiadomości, więc to nie awaria
        if CHAT in self._hass.config.components and not self._hass.services.has_service(CHAT, "register_messages"):
            return {"state": "old", "since": None}
        if await self.async_register():
            return {"state": "ok", "since": None}
        self._deaf = self._deaf or time.time()
        return {"state": "silent", "since": round(self._deaf)}

    async def _chat(self, action: str, data: dict[str, Any]) -> dict[str, Any] | None:
        """Odpowiedź czatu albo None, gdy go nie ma lub nie odpowiada."""
        if not self._hass.services.has_service(CHAT, action):
            return None
        try:
            async with asyncio.timeout(_ANSWER):
                answer = await self._hass.services.async_call(CHAT, action, data, blocking=True, return_response=True)
            self._deaf = None
            return answer or {}
        except Exception as err:  # noqa: BLE001 - bez czatu nadajemy sami
            self._deaf = self._deaf or time.time()
            _LOGGER.debug("Czat, %s: %s", action, err)
            return None

    async def _queued(self, place: Place, text: str, kind: str, expires: int) -> Result | None:
        """Oddaj wiadomość do kolejki. None = nie przyjęta, więc trzeba nadać samemu."""
        if not self._known and not await self.async_register():
            return None
        states: dict[str, Result] = {}

        @callback
        def moved(event: Event) -> None:
            data = event.data
            result = states.setdefault(str(data.get("id")), Result(queued=True))
            state = data.get("state")
            if state in ("sent", "repeated", "delivered", "unconfirmed"):
                heard = 1 if state in ("repeated", "delivered") else 0
                result.set(sent=str(data.get("id")), count=max(heard, int(data.get("count") or 0)))
            elif state in ("failed", "expired", "cancelled"):
                result.set(reason=str(data.get("reason") or state))
            if data.get("final"):
                result.set(done=True)

        # Wolny węzeł nadaje od razu, więc słuchamy, zanim czat odpowie
        stop = self._hass.bus.async_listen(f"{CHAT}_delivery", moved)
        try:
            data = {"message": text, "source": self._source, "kind": kind, "network": place.net, "expires": expires}
            if place.person:
                # Klucz jest pewniejszy niż nazwa, ale w Meshtastic czat zna tylko numer węzła
                data["person"] = place.key if place.net == "meshcore" and place.key else place.name
            else:
                data["channel"] = place.name
            if place.region:
                data["region"] = place.region
            answer = await self._chat("send_message", data)
            if answer and answer.get("reason") == "not_allowed":
                self._known = False  # nowy czat albo skasowany wiersz
                answer = await self._chat("send_message", data) if await self.async_register() else None
            if not answer or not answer.get("id"):
                return None
            reason = answer.get("reason")
            # Tych odmów nie obchodzimy: limit i otwarte kanały ustawił administrator, a treść się nie zmieści
            if reason in ("limit", "not_open", "blocked", "queue_full", "too_long", "empty"):
                return Result(done=True, reason=reason, queued=True)
            if reason:
                return None
            result = states.setdefault(str(answer["id"]), Result(queued=True))
            await result.wait(expires + 90)
            return result
        finally:
            stop()

    # ---- wysyłka ----

    async def async_send(
        self, places: list[Place], text: str, kind: str, gap: float = 20, expires: int = 300
    ) -> list[Result]:
        """Nadaj tę samą treść we wszystkich miejscach i powiedz, co z tego wyszło."""

        async def one(place: Place) -> Result:
            if (result := await self._queued(place, text, kind, expires)) is not None:
                return result
            return await self._direct(place, text, gap)

        return list(await asyncio.gather(*(one(place) for place in places)))

    async def _direct(self, place: Place, text: str, gap: float) -> Result:
        """Nadaj prosto przez integrację sieci, po kolei i z odstępem dla przekaźników."""
        turn = self._hass.data.setdefault(_GAP, {})
        # Sieci się nie znają, więc każda ma własną kolej
        lane = turn.setdefault(place.net, {"lock": asyncio.Lock(), "last": 0.0})
        send = self._meshcore if place.net == "meshcore" else self._meshtastic
        result = Result()
        stop: list[CALLBACK_TYPE] = []
        try:
            async with lane["lock"]:
                await asyncio.sleep(max(0.0, lane["last"] + gap - time.monotonic()))
                try:
                    await send(place, text, result, stop)
                except Exception as err:  # noqa: BLE001 - powód idzie do użytkownika
                    _LOGGER.debug("%s: %s", place, err)
                    if not result.reason and not result.sent:
                        result.set(reason="send_failed", done=True)
                lane["last"] = time.monotonic()
            await result.wait(_RESULT)
        finally:
            for off in stop:
                off()
        return result

    def _listen(self, stop: list[CALLBACK_TYPE], name: str, action: Callable[[dict[str, Any]], None]) -> None:
        @callback
        def heard(event: Event) -> None:
            action(dict(event.data))

        stop.append(self._hass.bus.async_listen(name, heard))

    async def _slot_name(self, place: Place, number: int) -> str | None:
        """Nazwa kanału prosto z węzła. None = nie odpowiedział albo nie umie."""
        if not self._hass.services.has_service("meshcore", "execute_command"):
            return None
        data = {"command": f"get_channel {number}", **({"entry_id": place.entry} if place.entry else {})}
        try:
            answer = await self._hass.services.async_call(
                "meshcore", "execute_command", data, blocking=True, return_response=True
            )
        except Exception as err:  # noqa: BLE001 - bez odpowiedzi nadajemy jak dotąd
            _LOGGER.debug("Kanał %s: %s", number, type(err).__name__)
            return None
        name = answer.get("channel_name") if isinstance(answer, dict) else None
        return None if name is None else str(name).strip("\x00 ").lower()

    async def _checked(self, place: Place) -> Place | None:
        """Ten sam kanał pod numerem, pod którym naprawdę jest. None = węzeł już go nie ma.

        Integracja MeshCore czyta kanały raz, przy połączeniu, a aplikacja w telefonie może je potem zmienić.
        """
        wanted = place.name.strip().lower()
        if await self._slot_name(place, place.number or 0) in (None, wanted):
            return place
        for number in range(40):
            name = await self._slot_name(place, number)
            if name is None:
                break
            if name == wanted:
                return replace(place, number=number)
        return None

    async def _meshcore(self, place: Place, text: str, result: Result, stop: list[CALLBACK_TYPE]) -> None:
        if not place.person:
            found = await self._checked(place)
            if found is None:
                result.set(reason="no_channel", done=True)
                return
            place = found
        wanted = "direct" if place.person else "channel"

        def mine(data: dict[str, Any]) -> bool:
            if place.entry and data.get("entry_id", place.entry) != place.entry:
                return False
            if place.person:
                return data.get("message_type") == "direct"
            return data.get("channel_idx") == place.number

        def sent(data: dict[str, Any]) -> None:
            if not result.sent and mine(data) and data.get("message") == text:
                result.set(sent=str(data.get("send_id") or "?"))

        def failed(data: dict[str, Any]) -> None:
            if not result.sent and mine(data) and data.get("message_type", wanted) == wanted:
                result.set(reason=str(data.get("reason") or "send_failed"), done=True)

        def repeated(data: dict[str, Any]) -> None:
            if result.sent and data.get("send_id") == result.sent:
                heard = int(bool(data.get("ack_received"))) if place.person else int(data.get("repeater_count") or 0)
                result.set(count=heard, done=not data.get("progressive", False))

        self._listen(stop, "meshcore_message_sent", sent)
        self._listen(stop, "meshcore_message_send_failed", failed)
        self._listen(stop, "meshcore_delivery_update", repeated)
        data: dict[str, Any] = {"message": text, **({"entry_id": place.entry} if place.entry else {})}
        if place.person:
            data["pubkey_prefix"] = place.key
        else:
            data["channel_idx"] = place.number
            # Bez regionu nie podajemy go wcale, starsza integracja MeshCore go nie zna
            if place.region:
                data["scope"] = f"#{place.region}"
        action = "send_message" if place.person else "send_channel_message"
        await self._hass.services.async_call("meshcore", action, data, blocking=True)

    async def _meshtastic(self, place: Place, text: str, result: Result, stop: list[CALLBACK_TYPE]) -> None:
        def sent(data: dict[str, Any]) -> None:
            if (data.get("data") or {}).get("message") == text:
                result.set(sent=str(data.get("message_id") or "?"))

        self._listen(stop, "meshtastic_api_text_message_out", sent)
        data: dict[str, Any] = {"message": text, "ack": True}
        if place.person:
            data["to"] = place.key
        else:
            data["channel"] = self._mesh_entity(place)
        action = "send_direct_message" if place.person else "broadcast_channel_message"
        try:
            await self._hass.services.async_call("meshtastic", action, data, blocking=True)
        except Exception:
            # Radio nadało, ale nikt tego nie powtórzył ani nie potwierdził
            if not result.sent:
                raise
            result.set(done=True)
            return
        result.set(sent=result.sent or "?", count=1, done=True)

    def _mesh_entity(self, place: Place) -> str:
        """Encja kanału, bo tak wskazuje go akcja Meshtastic."""
        registry = er.async_get(self._hass)
        for item in er.async_entries_for_config_entry(registry, place.entry):
            state = self._hass.states.get(item.entity_id)
            if "_channel_" in item.unique_id and state and state.attributes.get("index") == place.number:
                return item.entity_id
        raise ValueError("no_channel")


# ---- co jest do wyboru ----


def meshcore_channels(hass: HomeAssistant) -> list[Place]:
    """Kanały wszystkich węzłów MeshCore z ich listy wyboru."""
    found = []
    for item in er.async_get(hass).entities.values():
        if item.platform != "meshcore" or not item.unique_id.endswith("_channel_select"):
            continue
        state = hass.states.get(item.entity_id)
        for option in (state.attributes.get("options") or []) if state else []:
            if match := _MC_OPTION.match(str(option)):
                name = match[1].strip()
                if name == "(unused)":  # tak integracja MeshCore opisuje puste miejsce w węźle
                    continue
                found.append(
                    Place(
                        "meshcore",
                        name,
                        number=int(match[2]),
                        entry=item.config_entry_id or "",
                        open=is_open("meshcore", name),
                    )
                )
    return found


async def async_meshtastic_channels(hass: HomeAssistant) -> list[Place]:
    """Kanały węzłów Meshtastic. Klucze zna tylko klient integracji, a on nie obiecuje stałości."""
    found = []
    for entry in hass.config_entries.async_entries("meshtastic"):
        client = getattr(getattr(entry, "runtime_data", None), "client", None)
        try:
            async with asyncio.timeout(_ANSWER):
                rows, names = await client.async_get_channels(), await client.async_get_channel_ids()
            for index, name, public in mesh_channels(rows, names):
                found.append(Place("meshtastic", name, number=index, entry=entry.entry_id, open=public))
        except Exception as err:  # noqa: BLE001 - radio się łączy albo integracja się zmieniła
            _LOGGER.debug("Kanały Meshtastic: %s", err)
    return found


async def async_people(hass: HomeAssistant) -> list[Place]:
    """Osoby, do których można napisać: kontakty MeshCore i węzły Meshtastic."""
    found: dict[tuple[str, str], Place] = {}
    for entry in hass.config_entries.async_entries("meshcore"):
        try:
            async with asyncio.timeout(_ANSWER):
                answer = await hass.services.async_call(
                    "meshcore", "get_contacts", {"entry_id": entry.entry_id}, blocking=True, return_response=True
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Kontakty MeshCore: %s", err)
            continue
        for item in (answer or {}).get("contacts") or []:
            name, key = str(item.get("adv_name") or "").strip(), str(item.get("public_key") or "")
            # Typ 1 to czat. Do przekaźnika i serwera pokoju wiadomości się nie pisze
            if name and key and item.get("type", 1) == 1 and item.get("added_to_node", True):
                found.setdefault(("meshcore", key[:12]), Place("meshcore", name, True, key=key[:12], entry=entry.entry_id))
    for entry in hass.config_entries.async_entries("meshtastic"):
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
            if not device.via_device_id:  # własny węzeł
                continue
            if name := device.name_by_user or device.name:
                found.setdefault(("meshtastic", device.id), Place("meshtastic", name, True, key=device.id, entry=entry.entry_id))
    return sorted(found.values(), key=lambda item: (item.net, item.name.lower()))
