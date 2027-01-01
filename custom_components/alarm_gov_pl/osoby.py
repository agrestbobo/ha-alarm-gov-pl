"""„Moja okolica” dla kont oraz ostrzeżenia w podróży i poranne podsumowanie dla osób."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util, slugify

from .api import AlarmGovPlError
from .colors import async_get_colors
from .const import CONF_AREA, CONF_TERYT, DOMAIN, PANEL_URL, WHOLE_COUNTRY
from .koniec import (
    ACTIVE,
    UNKNOWN,
    UNKNOWN_WAIT,
    UPDATED,
    async_verdict,
)
from .logic import (
    LEVELS,
    active_alerts,
    at_home,
    clean_account,
    clean_people,
    clean_person,
    covers,
    my_areas,
    parse_time,
    rank,
    whole_sentences,
)
from .miejsca import Places
from .source import async_get_source
from .stan import METER

_LOGGER = logging.getLogger(__name__)
_DATA = f"{DOMAIN}_osoby"
_TICK = timedelta(minutes=1)
_LATE = 10  # minut. O tyle może spóźnić się podsumowanie, np. po restarcie
_BLURRED = 3000  # metrów. Gorsza dokładność mogłaby wskazać sąsiedni powiat
_ICONS = {"P1": "🔴", "P2": "🟠", "P3": "🟡", "P4": "🔵"}


def day_time(value: Any) -> str:
    """„dziś, 26.12, 22:45”."""
    at = parse_time(value)
    if at is None:
        return ""
    local = dt_util.as_local(at)
    days = (local.date() - dt_util.now().date()).days
    name = {-1: "wczoraj, ", 0: "dziś, ", 1: "jutra, "}.get(days, "")
    return f"{name}{local:%d.%m, %H:%M}"


class People:
    """Ustawienia i wysyłanie."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        # W pliku jest powiat, w którym ktoś był, więc czyta go tylko administrator
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.osoby", private=True
        )
        self._accounts: dict[str, dict[str, Any]] = {}
        self._people: dict[str, dict[str, Any]] = {}
        self._trips: dict[str, dict[str, Any]] = {}
        self._sent: dict[str, str] = {}  # dzień ostatniego podsumowania
        self.hidden: list[
            str
        ] = []  # tych osób integracja nie pokazuje i nie powiadamia
        self._places: Places | None = None
        self._busy = False
        # „Jestem bezpieczny” pyta też osobę w podróży, patrz domownicy.py
        self.on_travel: (
            Callable[[dict[str, Any], list[str]], Awaitable[None]] | None
        ) = None

    async def async_load(self) -> None:
        """Wczytaj zapisane."""
        saved = await self._store.async_load() or {}
        self._accounts = saved.get("konta", {})
        self._people = saved.get("osoby", {})
        self._trips = saved.get("podroze", {})
        self._sent = saved.get("podsumowania", {})
        self.hidden = saved.get("ukryte", [])

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                **self.settings(),
                "podroze": self._trips,
                "podsumowania": self._sent,
            }
        )

    def settings(self) -> dict[str, Any]:
        """Do kopii ustawień, bez położeń."""
        return {
            "konta": self._accounts,
            "osoby": self._people,
            "ukryte": self.hidden,
        }

    async def async_restore(self, data: dict[str, Any]) -> None:
        """Przywróć z kopii."""
        self._accounts = {
            key: clean_account({}, value)
            for key, value in data.get("konta", {}).items()
        }
        self._people = {
            key: clean_person({}, value) for key, value in data.get("osoby", {}).items()
        }
        self.hidden = clean_people(data.get("ukryte"))
        await self._async_save()

    # ---- ustawienia ----

    def account(self, user_id: str | None) -> dict[str, Any]:
        """Ustawienia konta."""
        return clean_account(self._accounts.get(user_id or "", {}), {})

    def person(self, entity_id: str) -> dict[str, Any]:
        """Ustawienia osoby."""
        return clean_person(self._people.get(entity_id, {}), {})

    async def async_set_account(self, user_id: str, change: dict[str, Any]) -> None:
        """Zapisz ustawienia konta."""
        self._accounts[user_id] = clean_account(self.account(user_id), change)
        await self._async_save()

    async def async_set_person(self, entity_id: str, change: dict[str, Any]) -> None:
        """Zapisz ustawienia osoby."""
        old = self.person(entity_id)
        new = self._people[entity_id] = clean_person(old, change)
        if not new["travel"]:
            self._trips.pop(entity_id, None)
        # Po zmianie godziny podsumowanie może przyjść jeszcze dziś
        if new["summary_time"] != old["summary_time"] or not new["summary"]:
            self._sent.pop(entity_id, None)
        await self._async_save()

    async def async_hide(self, people: Any) -> None:
        """Zapisz, których osób nie pokazywać. Ich ustawienia zostają."""
        self.hidden = clean_people(people)
        for entity_id in self.hidden:
            self._trips.pop(entity_id, None)
        await self._async_save()

    async def async_replace_area(self, old: str, new: str) -> None:
        """Nowy obszar zajmuje w „Mojej okolicy” miejsce starego."""
        for account in self._accounts.values():
            if old in (account.get("areas") or []):
                account["areas"] = [
                    new if area == old else area for area in account["areas"]
                ]
        await self._async_save()

    def observed(self) -> dict[str, str]:
        """Obserwowane obszary: kod i nazwa."""
        return {
            entry.data[CONF_TERYT]: entry.data[CONF_AREA]
            for entry in self._hass.config_entries.async_entries(DOMAIN)
            if entry.disabled_by is None
        }

    def _areas(self, state: State) -> list[str]:
        account = self.account(state.attributes.get("user_id"))
        return my_areas(account, list(self.observed()))

    def phones(self) -> dict[str, str]:
        """Telefony z aplikacją: usługa i nazwa."""
        services = self._hass.services.async_services_for_domain("notify")
        names = {
            f"mobile_app_{slugify(entry.data.get('device_name') or entry.title)}": (
                entry.title
            )
            for entry in self._hass.config_entries.async_entries("mobile_app")
        }
        return {
            name: names.get(name, name.removeprefix("mobile_app_"))
            for name in sorted(services)
            if name.startswith("mobile_app_")
        }

    def phone(self, entity_id: str) -> str | None:
        """Wybrany telefon, a bez wyboru ten, który śledzi położenie osoby."""
        if entity_id in self.hidden:
            return None
        chosen = self.person(entity_id)["phone"]
        if chosen:
            return chosen if self._hass.services.has_service("notify", chosen) else None
        return next(iter(self._own_phones(entity_id)), None)

    def _own_phones(self, entity_id: str) -> list[str]:
        """Telefony przypisane do osoby. Pierwszy to ten, który podaje położenie."""
        found: list[str] = []
        state = self._hass.states.get(entity_id)
        entities, devices = er.async_get(self._hass), dr.async_get(self._hass)
        source = state.attributes.get("source") if state else None
        trackers = list(state.attributes.get("device_trackers") or []) if state else []
        for tracker in sorted(trackers, key=lambda item: item != source):
            entity = entities.async_get(tracker)
            if not entity or entity.platform != "mobile_app" or not entity.device_id:
                continue
            device = devices.async_get(entity.device_id)
            name = f"mobile_app_{slugify(device.name or '')}" if device else ""
            if name not in found and self._hass.services.has_service("notify", name):
                found.append(name)
        return found

    def _shown_account(self, user_id: str | None) -> dict[str, Any] | None:
        if not user_id:
            return None
        account = self.account(user_id)
        return {**account, "areas": my_areas(account, list(self.observed()))}

    def listed(self, user_id: str, is_admin: bool) -> list[dict[str, Any]]:
        """Osoby, których ustawienia może zmieniać to konto."""
        return [
            {
                "id": state.entity_id,
                "name": state.name,
                "mine": state.attributes.get("user_id") == user_id,
                "account": self._shown_account(state.attributes.get("user_id")),
                "found_phone": self.phones().get(self.phone(state.entity_id) or ""),
                "own_phones": len(self._own_phones(state.entity_id)),
                "located": "latitude" in state.attributes,
                **self.person(state.entity_id),
            }
            for state in self._hass.states.async_all("person")
            if state.entity_id not in self.hidden
            and (is_admin or state.attributes.get("user_id") == user_id)
        ]

    # ---- wysyłanie ----

    async def async_send(
        self,
        entity_id: str,
        title: str,
        message: str,
        *,
        tag: str,
        loud: bool = False,
        quiet: bool = False,
        color: str = "",
        actions: list[dict[str, str]] | None = None,
    ) -> bool:
        """Wyślij na telefon osoby. False, gdy się nie udało."""
        phone = self.phone(entity_id)
        if not phone:
            return False
        level = "critical" if loud else "passive" if quiet else "active"
        data = {
            "tag": tag,
            "channel": "alarm_stream"
            if loud
            else "Podsumowanie"
            if quiet
            else "Alerty",
            "importance": "low" if quiet else "high",
            "notification_icon": "mdi:alert",
            "clickAction": f"/{PANEL_URL}",
            "url": f"/{PANEL_URL}",
            "push": {
                "interruption-level": level,
                "sound": "none"
                if quiet
                else {"name": "default", "critical": int(loud), "volume": 1.0},
            },
        }
        if not quiet:
            data |= {"ttl": 0, "priority": "high"}
        if color:
            data["color"] = color
        if actions:
            data["actions"] = actions
            data["sticky"] = "true"
        return await self._async_notify(phone, title, message, data)

    async def _async_notify(
        self, phone: str, title: str | None, message: str, data: dict[str, Any]
    ) -> bool:
        call = {"message": message, "data": data}
        if title:
            call["title"] = title
        try:
            await self._hass.services.async_call("notify", phone, call, blocking=True)
        except Exception as err:  # brak jednego telefonu nie może zatrzymać reszty
            _LOGGER.warning("Nie wysłano na %s: %s", phone, err)
            return False
        return True

    async def async_clear(self, entity_id: str, tag: str) -> None:
        """Usuń powiadomienie z telefonu."""
        if phone := self.phone(entity_id):
            await self._async_notify(phone, None, "clear_notification", {"tag": tag})

    # ---- co minutę ----

    @METER.task
    async def async_tick(self, _now: datetime | None = None) -> None:
        """Podróże i podsumowania. Błąd jednej osoby nie zatrzymuje innych."""
        if self._busy:
            return
        self._busy = True
        before = repr((self._trips, self._sent))
        try:
            for state in self._hass.states.async_all("person"):
                if state.entity_id in self.hidden:
                    continue
                config = self.person(state.entity_id)
                try:
                    if config["travel"]:
                        await self._async_trip(state, config)
                    if config["summary"]:
                        await self._async_summary(state, config)
                except Exception:
                    _LOGGER.exception("Nie sprawdzono osoby %s", state.entity_id)
            if repr((self._trips, self._sent)) != before:
                await self._async_save()
        finally:
            self._busy = False

    async def async_home_county(self) -> str | None:
        """Powiat domu, według położenia ustawionego w Home Assistancie."""
        config = self._hass.config
        return await self._async_place(config.latitude, config.longitude)

    async def _async_county(self, state: State) -> str | None:
        attributes = state.attributes
        return await self._async_place(
            attributes.get("latitude"), attributes.get("longitude")
        )

    async def _async_place(
        self, latitude: float | None, longitude: float | None
    ) -> str | None:
        if latitude is None or longitude is None:
            return None
        if self._places is None:
            self._places = await self._hass.async_add_executor_job(Places.load)
        return self._places.county(latitude, longitude)

    async def _async_full(self, alert: dict[str, Any]) -> dict[str, Any]:
        """Z instrukcją. Bez niej ostrzeżenie i tak wychodzi."""
        try:
            details = await async_get_source(self._hass).details(alert["identifier"])
        except AlarmGovPlError:
            return alert
        return {**details, **alert}

    async def _async_trip(self, state: State, config: dict[str, Any]) -> None:
        now = dt_util.utcnow()
        trip = self._trips.setdefault(
            state.entity_id, {"county": None, "since": 0, "told": {}}
        )
        # Bez pewnego położenia zostaje poprzedni powiat
        if (state.attributes.get("gps_accuracy") or 0) <= _BLURRED:
            county = await self._async_county(state)
            if county != trip["county"]:
                trip |= {"county": county, "since": now.timestamp()}
        county, told = trip["county"], trip["told"]
        source, areas = async_get_source(self._hass), self._areas(state)
        away = county is not None and not at_home(county, areas)
        if not away and not told:
            return
        try:
            everywhere = active_alerts(
                await source.alerts(WHOLE_COUNTRY), now, False, "P4"
            )
        except AlarmGovPlError:
            return
        changed = await self._async_ended(state, everywhere, trip, away, now)
        if not away:
            return
        ready = now.timestamp() - trip["since"] >= config["travel_wait"] * 60
        for alert in everywhere:
            urgent = rank(alert.get("priority")) <= rank("P1")
            if (
                alert["identifier"] in told
                # O obniżeniu mówimy także wtedy, gdy nowy poziom nie jest wybrany
                or (
                    alert["identifier"] not in changed
                    and rank(alert.get("priority")) > rank(config["travel_level"])
                )
                or not covers(alert, county)
                # O tym mówi już zwykłe powiadomienie z „Mojej okolicy”
                or any(covers(alert, area) for area in areas if area != WHOLE_COUNTRY)
                or not (urgent or ready or alert["identifier"] in changed)
            ):
                continue
            told[alert["identifier"]] = {
                "county": county,
                "headline": alert.get("headline") or "ostrzeżenie",
                "priority": alert.get("priority"),
            }
            full = await self._async_full(alert)
            await self._async_warn(
                state, config, full, county, changed.get(alert["identifier"])
            )
            if self.on_travel:
                await self.on_travel(full, [state.entity_id])

    async def _async_warn(
        self,
        state: State,
        config: dict[str, Any],
        alert: dict[str, Any],
        county: str,
        before: dict[str, Any] | None = None,
    ) -> None:
        priority = alert.get("priority")
        level = priority if priority in LEVELS else "P1"
        colors = (await async_get_colors(self._hass)).colors
        place = self._places.name(county) if self._places else "ten powiat"
        until = day_time(alert.get("expiresAt"))
        headline = alert.get("headline") or alert.get("event") or "ostrzeżenie"
        lines = [
            f"Tu, gdzie jesteś: {place}",
            whole_sentences(alert.get("instruction") or "", 2500),
            f"Obowiązuje do {until}" if until else "Obowiązuje do odwołania",
        ]
        change = ""
        if before:
            old = before.get("priority")
            change = f" (było {old})" if old and old != priority else ", zmiana"
        title = f"{_ICONS[level]} {level}{change}: {headline}"
        tag = alert["identifier"]
        await self.async_send(
            state.entity_id,
            title,
            "\n".join(filter(None, lines)),
            tag=tag,
            loud=level == "P1",
            color=colors[level],
        )
        for other in config["travel_tell"]:
            if other != state.entity_id:
                await self.async_send(
                    other,
                    f"{_ICONS[level]} {state.name}, {level}{change}: {headline}",
                    f"Tam, gdzie jest {state.name}: {place}",
                    tag=f"{tag} {state.entity_id}",
                    color=colors[level],
                )

    async def _async_ended(
        self,
        state: State,
        everywhere: list[dict[str, Any]],
        trip: dict[str, Any],
        away: bool,
        now: datetime,
    ) -> dict[str, dict[str, Any]]:
        """Ostrzeżenia, których nie ma już na liście. Zwraca zmienione: {nowe: stare}.

        Zniknięcie z listy to jeszcze nie koniec, o stan pytamy serwer.
        """
        current = {alert["identifier"]: alert for alert in everywhere}
        told, changed = trip["told"], {}
        for identifier, item in list(told.items()):
            if identifier in current:
                item.pop("lost", None)
                continue
            if not away or item["county"] != trip["county"]:
                del told[identifier]
                await self.async_clear(state.entity_id, identifier)
                continue
            try:
                verdict = await async_verdict(
                    async_get_source(self._hass), identifier, now
                )
            except AlarmGovPlError:
                item.pop("lost", None)
                continue
            if verdict.kind == UNKNOWN:
                since = item.setdefault("lost", now.timestamp())
                if now.timestamp() - since < UNKNOWN_WAIT.total_seconds():
                    continue
            elif verdict.kind == ACTIVE:
                item.pop("lost", None)
                continue
            elif verdict.kind == UPDATED and verdict.message:
                newer = current.get(verdict.message["identifier"])
                if newer is None:
                    continue  # lista bywa o minutę starsza
                if covers(newer, trip["county"]):
                    del told[identifier]
                    changed[newer["identifier"]] = item
                    await self.async_clear(state.entity_id, identifier)
                    continue
            del told[identifier]
            # Nowe alarmy bywają wydawane, zanim odwołają stare
            still = min(
                (
                    alert["priority"]
                    for alert in everywhere
                    if rank(alert.get("priority")) <= rank("P2")
                    and covers(alert, trip["county"])
                ),
                key=rank,
                default=None,
            )
            await self.async_send(
                state.entity_id,
                f"⚠️ Nadal trwa {still}. Skończyło się wcześniejsze: {item['headline']}"
                if still
                else f"✅ Już nie obowiązuje: {item['headline']}",
                "W miejscu, w którym jesteś, obowiązuje inne ostrzeżenie."
                if still
                else "Ostrzeżenie w miejscu, w którym jesteś, zakończyło się.",
                tag=identifier,
                quiet=True,
            )
        return changed

    # ---- podsumowanie ----

    async def _async_summary(self, state: State, config: dict[str, Any]) -> None:
        now = dt_util.now()
        hour, minute = map(int, config["summary_time"].split(":"))
        late = now.hour * 60 + now.minute - hour * 60 - minute
        today = now.date().isoformat()
        if (
            not 0 <= late <= _LATE
            or now.weekday() not in config["summary_days"]
            or self._sent.get(state.entity_id) == today
        ):
            return
        self._sent[state.entity_id] = today
        await self.async_summary(state, config)

    async def async_summary(
        self, state: State, config: dict[str, Any], always: bool = False
    ) -> bool:
        """Wyślij podsumowanie. always = próba, przychodzi nawet bez ostrzeżeń."""
        areas = self._areas(state)
        found: dict[str, dict[str, Any]] = {}
        unknown = not areas
        for entry in self._hass.config_entries.async_entries(DOMAIN):
            if entry.data[CONF_TERYT] not in areas or entry.disabled_by is not None:
                continue
            if entry.state is not ConfigEntryState.LOADED or (
                not entry.runtime_data.last_update_success
            ):
                unknown = True
                continue
            for alert in entry.runtime_data.data:
                if not alert["exercise"]:
                    found[alert["identifier"]] = alert
        alerts = [
            alert
            for alert in found.values()
            if rank(alert["priority"]) <= rank(config["summary_level"])
        ]
        alerts.sort(key=lambda alert: rank(alert["priority"]))
        lines = [
            f"{_ICONS.get(alert['priority'], '🔴')} {alert['headline']}"
            f" ({'do ' + day_time(alert['expires']) if alert['expires'] else 'do odwołania'})"
            for alert in alerts[:5]
        ]
        if len(alerts) > 5:
            lines.append(f"i jeszcze {len(alerts) - 5}, zobacz w Alertach")
        if unknown:
            lines.append("Nie udało się sprawdzić całej okolicy, zajrzyj do Alertów.")
        if not lines and not config["summary_empty"] and not always:
            return False
        count = len(alerts)
        title = f"Ostrzeżenia na dziś: {count}" if count else "Ostrzeżenia na dziś"
        return await self.async_send(
            state.entity_id,
            title,
            "\n".join(lines) or "W Twojej okolicy nic nie obowiązuje.",
            tag="alarm_gov_pl_podsumowanie",
            quiet=True,
        )

    async def async_try(self, state: State, what: str) -> bool:
        """Próba na telefon osoby."""
        if what == "summary":
            return await self.async_summary(state, self.person(state.entity_id), True)
        if what == "alarm":
            # Tworzy też w telefonie kanał alarm_stream, w którym wybiera się dźwięk
            return await self.async_send(
                state.entity_id,
                "🔴 P1: TEST alarmu na tym telefonie",
                "Tak zadzwoni prawdziwy alarm.\nTo próba, nie ma zagrożenia.",
                tag="alarm_gov_pl_proba",
                loud=True,
            )
        county = await self._async_county(state)
        place = self._places.name(county) if county and self._places else None
        return await self.async_send(
            state.entity_id,
            "🟠 P2: TEST ostrzeżenia w podróży",
            f"Tu, gdzie jesteś: {place}\nTo próba, nie ma zagrożenia."
            if place
            else "Nie znam położenia tego telefonu albo jest poza Polską.",
            tag="alarm_gov_pl_proba",
        )


async def async_get_people(hass: HomeAssistant) -> People:
    """Zwróć wspólne ustawienia osób."""
    if _DATA not in hass.data:
        people = People(hass)
        await people.async_load()
        hass.data.setdefault(_DATA, people)
    return hass.data[_DATA]


async def async_setup_people(hass: HomeAssistant) -> None:
    """Polecenia widoku i sprawdzanie co minutę."""
    people = await async_get_people(hass)
    for command in (_ws_mine, _ws_set_mine, _ws_set_person, _ws_try_person):
        websocket_api.async_register_command(hass, command)

    @callback
    def begin(_hass: HomeAssistant) -> None:
        async_track_time_interval(
            hass, people.async_tick, _TICK, cancel_on_shutdown=True
        )

    async_at_started(hass, begin)


async def _reply(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, number: int
) -> None:
    people = await async_get_people(hass)
    user = connection.user
    account = people.account(user.id)
    observed = people.observed()
    connection.send_result(
        number,
        {
            **account,
            "areas": my_areas(account, list(observed)),
            "observed": [
                {"teryt": code, "name": name} for code, name in observed.items()
            ],
            "people": people.listed(user.id, user.is_admin),
            "phones": people.phones() if user.is_admin else {},
            "others": [
                {"id": state.entity_id, "name": state.name}
                for state in hass.states.async_all("person")
                if people.phone(state.entity_id)
            ],
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/mine"})
@websocket_api.async_response
async def _ws_mine(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ustawienia tego konta i osób, które może zmieniać."""
    await _reply(hass, connection, msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_mine",
        vol.Required("change"): dict,
        vol.Optional("person"): str,
    }
)
@websocket_api.async_response
async def _ws_set_mine(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Każde konto zmienia tylko swoje, a administrator także konto innej osoby."""
    user_id = connection.user.id
    if "person" in msg:
        if (state := _allowed(hass, connection, msg)) is None:
            return
        user_id = state.attributes.get("user_id")
        if not user_id:
            connection.send_error(msg["id"], "not_found", "Ta osoba nie ma konta")
            return
    people = await async_get_people(hass)
    await people.async_set_account(user_id, msg["change"])
    await _reply(hass, connection, msg["id"])


def _allowed(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> State | None:
    state = hass.states.get(msg["person"])
    user = connection.user
    if (
        state is None
        or state.domain != "person"
        or not (user.is_admin or state.attributes.get("user_id") == user.id)
    ):
        connection.send_error(msg["id"], "unauthorized", "Nie możesz tego zmienić")
        return None
    return state


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_person",
        vol.Required("person"): str,
        vol.Required("change"): dict,
    }
)
@websocket_api.async_response
async def _ws_set_person(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz ustawienia osoby: własne albo, jako administrator, dowolne."""
    if (state := _allowed(hass, connection, msg)) is None:
        return
    change = msg["change"]
    if not connection.user.is_admin:
        change = {key: value for key, value in change.items() if key != "phone"}
    await (await async_get_people(hass)).async_set_person(state.entity_id, change)
    await _reply(hass, connection, msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/try_person",
        vol.Required("person"): str,
        vol.Required("what"): vol.In(["summary", "travel", "alarm"]),
    }
)
@websocket_api.async_response
async def _ws_try_person(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Wyślij próbę na telefon osoby."""
    if (state := _allowed(hass, connection, msg)) is None:
        return
    people = await async_get_people(hass)
    connection.send_result(msg["id"], await people.async_try(state, msg["what"]))
