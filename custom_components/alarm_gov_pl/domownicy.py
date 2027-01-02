"""„Jestem bezpieczny” przy alarmie i próba powiadomień raz w miesiącu."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import hashlib
import logging
import re
import time
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .board import home_alarms
from .const import CONF_AREA, DOMAIN, EVENT_ALERT
from .logic import (
    TYPE_NEW,
    TYPE_UPDATED,
    clean_drill,
    clean_safety,
    drill_day,
    rank,
    references,
    touches,
)
from .osoby import People, async_get_people
from .stan import METER

_LOGGER = logging.getLogger(__name__)
_DATA = f"{DOMAIN}_domownicy"
_TICK = timedelta(minutes=1)
_ROUND = 12 * 3600  # sekund. Tyle najdłużej widać pytanie w widoku
_CLOSE = 5 * 60  # tyle widać jeszcze „Wszyscy bezpieczni”
_ANSWERS = 30 * 60  # sekund na potwierdzenie próby
_ASK = 24 * 3600  # tyle ważne jest pytanie, czy zacząć próbę
_ACTION = "ALARM_GOV_PL_D_"
_DRILL = "alarm_gov_pl_proba"  # znacznik powiadomienia, żeby następne zastąpiło poprzednie
_DEVICES = re.compile(r"^(media_player|light|switch|siren)\.[a-z0-9_]+$")


def _hour(moment: float) -> str:
    return dt_util.as_local(dt_util.utc_from_timestamp(moment)).strftime("%H:%M")


def _found(value: Any) -> set[str]:
    """Encje wybrane w schemacie, gdziekolwiek są w jego polach."""
    if isinstance(value, str):
        return {value} if _DEVICES.match(value) else set()
    if isinstance(value, dict):
        return set().union(*map(_found, value.values()))
    if isinstance(value, list):
        return set().union(*map(_found, value))
    return set()


class Household:
    """Pytania do domowników i ich odpowiedzi."""

    def __init__(self, hass: HomeAssistant, people: People) -> None:
        """Przygotuj pamięć."""
        self._hass = hass
        self._people = people
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.domownicy", private=True
        )
        self.safety = clean_safety({}, {})
        self.drill = clean_drill({}, {})
        self.round: dict[str, Any] | None = None
        self.test: dict[str, Any] | None = None
        self.last: dict[str, Any] | None = None
        self._listeners: set[Callable[[], None]] = set()

    async def async_load(self) -> None:
        """Wczytaj zapisane, także pytanie, na które ktoś jeszcze nie odpowiedział."""
        saved = await self._store.async_load() or {}
        self.safety = clean_safety({}, saved.get("bezpieczny", {}))
        self.drill = clean_drill({}, saved.get("proba", {}))
        self.round, self.test = saved.get("pytanie"), saved.get("trwa")
        self.last = saved.get("ostatnia")
        if self.round:  # zapisane przed 0.15.0
            self.round.setdefault("open", [self.round["id"]])

    async def async_save(self) -> None:
        """Zapisz i pokaż w widoku."""
        await self._store.async_save(
            {
                **self.settings(),
                "pytanie": self.round,
                "trwa": self.test,
                "ostatnia": self.last,
            }
        )
        for update in list(self._listeners):
            update()

    def settings(self) -> dict[str, Any]:
        """Do kopii ustawień."""
        return {"bezpieczny": self.safety, "proba": self.drill}

    async def async_restore(self, data: dict[str, Any]) -> None:
        """Przywróć z kopii."""
        self.safety = clean_safety({}, data.get("bezpieczny", {}))
        self.drill = clean_drill({}, data.get("proba", {}))
        await self.async_save()

    @callback
    def async_listen(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Powiadom widok o zmianie."""
        self._listeners.add(update)
        return lambda: self._listeners.discard(update)

    def _seen(self, people: list[str]) -> list[str]:
        return [person for person in people if person not in self._people.hidden]

    @property
    def asked(self) -> list[str]:
        """Kogo pytać „Jestem bezpieczny”, bez ukrytych osób."""
        return self._seen(self.safety["who"])

    @property
    def tested(self) -> list[str]:
        """Czyje telefony sprawdzać, bez ukrytych osób."""
        return self._seen(self.drill["who"])

    @property
    def owner(self) -> str:
        """Kto prowadzi próbę. Ukryta osoba nie może."""
        return next(iter(self._seen([self.drill["owner"]])), "")

    def _name(self, person: str) -> str:
        state = self._hass.states.get(person)
        return state.name if state else person.partition(".")[2]

    def _action(self, kind: str, ident: str, person: str) -> str:
        # Osobny przycisk dla każdego, żeby nikt nie odpowiedział za kogoś innego
        mark = hashlib.sha256(f"{kind} {ident} {person}".encode()).hexdigest()[:16]
        return f"{_ACTION}{mark}"

    async def _send(self, person: str, title: str, message: str, **more: Any) -> bool:
        return await self._people.async_send(person, title, message, **more)

    # ---- „Jestem bezpieczny” ----

    @METER.task
    async def async_on_alert(self, event: Event) -> None:
        """Ostrzeżenie dla domu: zapytaj wszystkich wybranych."""
        alert = event.data
        if alert.get("test") or alert.get("exercise"):
            return
        if alert["type"] not in (TYPE_NEW, TYPE_UPDATED):
            await self._called_off(
                {alert.get("original_identifier"), alert["identifier"]}
            )
            return
        # Także wtedy, gdy nowa wersja jest już poniżej wybranego poziomu
        if self._same(alert):
            await self.async_save()
        home = await self._people.async_home_county()
        if home and touches(alert.get("teryt") or [], home):
            await self.async_ask(alert, self.asked)

    def _same(self, alert: dict[str, Any]) -> bool:
        """Czy to ostrzeżenie z trwającego pytania albo jego nowsza wersja."""
        current = self.round
        if not current or current.get("test"):
            return False
        old = {alert.get("original_identifier"), *references(alert)}
        fresh = alert["identifier"]
        if fresh not in current["open"] and not old & set(current["open"]):
            return False
        rest = [ident for ident in current["open"] if ident not in {*old, fresh}]
        current["open"] = [*rest, fresh]
        return True

    async def _called_off(self, idents: set[str | None]) -> None:
        """Pytanie kończy odwołanie ostatniego z ostrzeżeń, których dotyczy."""
        current = self.round
        if not current or current.get("test") or not idents & set(current["open"]):
            return
        current["open"] = [i for i in current["open"] if i not in idents]
        if current["open"]:
            await self.async_save()
        else:
            await self.async_finish("odwołane")

    async def async_ask(self, alert: dict[str, Any], who: list[str]) -> None:
        """Zapytaj. Kto już odpowiedział, dostaje pytanie znowu tylko przy wyższym poziomie.

        Nowsza wersja ostrzeżenia i następne w ciągu godziny to nadal to samo pytanie.
        """
        same = self._same(alert)
        who = [person for person in who if person in self.asked]
        if (
            not self.safety["on"]
            or not who
            or rank(alert.get("priority")) > rank(self.safety["level"])
        ):
            return
        now = time.time()
        current = self.round
        headline = alert.get("headline") or "ostrzeżenie"
        priority = alert.get("priority") or "P1"
        if current and not current.get("test") and (same or now - current["at"] < 3600):
            if not same:
                current["open"].append(alert["identifier"])
            higher = rank(priority) < rank(current["priority"])
            if higher:
                current |= {"at": now, "reminded": False}
            else:
                who = [person for person in who if person not in current["people"]]
            if higher or same:
                current |= {"headline": headline, "priority": priority}
            current["people"] |= dict.fromkeys(who)
            if who:
                current["closed"] = False
        else:
            current = self.round = {
                "id": alert["identifier"],
                "open": [alert["identifier"]],
                "at": now,
                "headline": headline,
                "priority": priority,
                "people": dict.fromkeys(who),
                "reminded": False,
            }
        await self.async_save()
        await self._question(who)

    async def async_try_safety(self) -> None:
        """Próba na prawdziwych telefonach, bez alarmu."""
        self.round = {
            "id": f"TEST-{time.time():.0f}",
            "open": [],
            "at": time.time(),
            "headline": "próba, nie ma zagrożenia",
            "priority": "P1",
            "people": dict.fromkeys(self.asked),
            "reminded": False,
            "test": True,
        }
        await self.async_save()
        await self._question(self.asked)

    async def _question(self, who: list[str]) -> None:
        current = self.round
        if not current:
            return
        test = "TEST: " if current.get("test") else ""
        for person in who:
            await self._send(
                person,
                f"{test}Czy jesteś bezpieczny?",
                f"{current['priority']}: {current['headline']}\n"
                "Odpowiedz, żeby domownicy wiedzieli, że nic Ci nie jest.",
                tag="alarm_gov_pl_bezpieczny",
                actions=[
                    {
                        "action": self._action("round", current["id"], person),
                        "title": "Jestem bezpieczny",
                    }
                ],
            )

    async def async_answer(self, person: str) -> None:
        """Ktoś odpowiedział. Reszta od razu to widzi."""
        current = self.round
        if not current or current["people"].get(person, 0) is not None:
            return
        current["people"][person] = time.time()
        await self.async_save()
        await self._tell()

    def _lines(self) -> str:
        people = self.round["people"] if self.round else {}
        return "\n".join(
            f"✅ {self._name(person)}, {_hour(at)}"
            if at
            else f"⏳ {self._name(person)}, jeszcze bez odpowiedzi"
            for person, at in people.items()
        )

    async def _tell(self) -> None:
        """Stan dla tych, którzy już odpowiedzieli. Pozostali nadal widzą pytanie."""
        current = self.round
        if not current:
            return
        done = all(current["people"].values())
        test = "TEST: " if current.get("test") else ""
        for person in self.asked:
            if current["people"].get(person, 1) is None:
                continue
            await self._send(
                person,
                f"{test}{'Wszyscy bezpieczni' if done else 'Odpowiedzi domowników'}",
                self._lines(),
                tag="alarm_gov_pl_bezpieczny",
                quiet=not done,
            )

    async def async_finish(self, why: str, keep: bool = False) -> None:
        """Koniec pytania. Kto nie odpowiedział, nie musi."""
        current, self.round = self.round, None
        if not current:
            return
        if keep and not current.get("test"):
            # Odpowiedzi zostają, żeby zmiana ostrzeżenia nie pytała od nowa
            self.round = current
            current |= {"closed": True, "reminded": True}
        _LOGGER.debug("Koniec pytania: %s", why)
        await self.async_save()
        for person, at in current["people"].items():
            if at is None:
                await self._people.async_clear(person, "alarm_gov_pl_bezpieczny")

    # ---- próba raz w miesiącu ----

    async def _offer(self) -> None:
        """Najpierw pytanie, żeby próba nikogo nie zaskoczyła."""
        self.test = {"id": f"{time.time():.0f}", "at": time.time(), "state": "asked"}
        await self.async_save()
        names = ", ".join(map(self._name, self.tested))
        await self._send(
            self.owner,
            "Czas na próbę powiadomień",
            f"Telefony: {names}. Syrena i światła się nie włączą, sprawdzę tylko, "
            "czy są dostępne.",
            tag=_DRILL,
            actions=[
                {"action": self._action("drill", "start", ""), "title": "Zacznij"},
                {"action": self._action("drill", "skip", ""), "title": "Nie teraz"},
            ],
        )

    async def async_start_drill(self) -> None:
        """Wyślij próbę na wybrane telefony."""
        ident = f"{time.time():.0f}"
        self.test = {
            "id": ident,
            "at": time.time(),
            "state": "running",
            "people": dict.fromkeys(self.tested),
            "failed": [],
        }
        if self.owner not in self.tested:
            await self._people.async_clear(self.owner, _DRILL)
        for person in self.tested:
            sent = await self._send(
                person,
                "TEST: próba powiadomień",
                "To tylko próba, nie ma zagrożenia. Kliknij, żeby potwierdzić, "
                "że powiadomienia u Ciebie działają.",
                tag=_DRILL,
                actions=[
                    {
                        "action": self._action("test", ident, person),
                        "title": "Dotarło",
                    }
                ],
            )
            if not sent:
                self.test["failed"].append(person)
        await self.async_save()
        await self._maybe_done()

    async def _forget(self) -> None:
        """Bez próby: zabierz pytanie z telefonu."""
        self.test = None
        await self.async_save()
        if self.owner:
            await self._people.async_clear(self.owner, _DRILL)

    async def _confirm(self, person: str) -> None:
        if self.test and self.test["people"].get(person, 0) is None:
            self.test["people"][person] = at = time.time()
            await self.async_save()
            # Bez tego powiadomienie z przyciskiem zostaje i wygląda, jakby nic się nie stało
            await self._send(
                person,
                f"Potwierdzone {_hour(at)}",
                "Powiadomienia na tym telefonie działają. To była tylko próba.",
                tag=_DRILL,
                quiet=True,
            )
            await self._maybe_done()

    def _devices(self) -> list[str]:
        """Głośniki i światła z alarmu w domu, których teraz nie ma."""
        component = self._hass.data.get("automation")
        missing = []
        for entity_id in home_alarms(self._hass):
            entity = component.get_entity(entity_id) if component else None
            inputs = getattr(entity, "_blueprint_inputs", None) or getattr(
                entity, "raw_config", None
            )
            for device in sorted(_found(inputs or {})):
                state = self._hass.states.get(device)
                # Własne działania w schemacie mają też nazwy akcji, np. light.turn_on
                if state is None and self._hass.services.has_service(
                    *device.split(".", 1)
                ):
                    continue
                if state is None or state.state in ("unavailable", "unknown"):
                    missing.append(state.name if state else device)
        return missing

    async def _maybe_done(self, late: bool = False) -> None:
        test = self.test
        if not test or test["state"] != "running":
            return
        waiting = [
            person
            for person, at in test["people"].items()
            if at is None and person not in test["failed"]
        ]
        if waiting and not late:
            return
        broken = [
            entry.data[CONF_AREA]
            for entry in self._hass.config_entries.async_entries(DOMAIN)
            if entry.disabled_by is None
            and not (
                entry.state is ConfigEntryState.LOADED
                and entry.runtime_data.last_update_success
            )
        ]
        problems = [f"Nie wysłano na telefon: {self._name(p)}" for p in test["failed"]]
        problems += [f"Bez potwierdzenia: {self._name(p)}" for p in waiting]
        problems += [f"Niedostępne: {name}" for name in self._devices()]
        problems += [f"Brak danych z alarm.gov.pl: {name}" for name in broken]
        good = [
            f"{self._name(p)}: potwierdzone {_hour(at)}"
            for p, at in test["people"].items()
            if at
        ]
        self.last = {"at": test["at"], "problems": problems, "good": good}
        self.test = None
        await self.async_save()
        for person in waiting:
            await self._people.async_clear(person, _DRILL)
        await self._send(
            self.owner,
            f"Próba powiadomień: {'są problemy' if problems else 'wszystko działa'}",
            "\n".join([f"⚠️ {line}" for line in problems] + [f"✅ {x}" for x in good]),
            tag="alarm_gov_pl_proba_wynik",
        )

    # ---- wspólne ----

    async def async_on_action(self, event: Event) -> None:
        """Przycisk w powiadomieniu."""
        action = str(event.data.get("action") or "")
        if not action.startswith(_ACTION):
            return
        if self.round:
            for person in self.round["people"]:
                if action == self._action("round", self.round["id"], person):
                    await self.async_answer(person)
                    return
        if not self.test:
            return
        if self.test["state"] == "asked":
            if action == self._action("drill", "start", ""):
                await self.async_start_drill()
            elif action == self._action("drill", "skip", ""):
                await self._forget()
            return
        for person in self.test["people"]:
            if action == self._action("test", self.test["id"], person):
                await self._confirm(person)
                return

    @METER.task
    async def async_tick(self, _now: datetime | None = None) -> None:
        """Przypomnienia i terminy."""
        now = time.time()
        if (current := self.round) and now - current["at"] > _ROUND:
            await self.async_finish("minęło 12 godzin")
        elif (
            current
            and self.safety["remind"]
            and not current["reminded"]
            and now - current["at"] >= self.safety["remind"] * 60
        ):
            current["reminded"] = True
            await self.async_save()
            waiting = [person for person, at in current["people"].items() if not at]
            await self._question(waiting)
        elif (
            current
            and not current.get("closed")
            and all(current["people"].values())
            and now - max(current["people"].values()) >= _CLOSE
        ):
            current["closed"] = True  # odpowiedzi zostają, jak po „Zakończ pytanie”
            await self.async_save()
        if (test := self.test) and test["state"] == "running":
            if now - test["at"] > _ANSWERS:
                await self._maybe_done(late=True)
        elif test and now - test["at"] > _ASK:
            await self._forget()
        elif not test and self.drill["on"] and self.owner:
            local = dt_util.now()
            hour, minute = map(int, self.drill["time"].split(":"))
            late = local.hour * 60 + local.minute - hour * 60 - minute
            month = local.strftime("%Y-%m")
            if (
                0 <= late <= 10
                and local.date()
                == drill_day(
                    local.year, local.month, self.drill["week"], self.drill["day"]
                )
                and self.drill["done"] != month
            ):
                self.drill["done"] = month
                await self._offer()

    def shown(self, user_id: str, is_admin: bool) -> dict[str, Any]:
        """Dla widoku. Ustawienia i wynik próby widzi tylko administrator."""
        mine = [
            state.entity_id
            for state in self._hass.states.async_all("person")
            if state.attributes.get("user_id") == user_id
        ]
        current = None
        if (
            self.round
            and not self.round.get("closed")
            and (is_admin or set(mine) & set(self.asked))
        ):
            current = {
                **{key: self.round[key] for key in ("at", "headline", "priority")},
                "test": bool(self.round.get("test")),
                "people": [
                    {
                        "id": person,
                        "name": self._name(person),
                        "at": at,
                        "can": is_admin or person in mine,
                    }
                    for person, at in self.round["people"].items()
                ],
            }
        data: dict[str, Any] = {"round": current}
        if is_admin:
            running = self.test["state"] if self.test else None
            data["safety"] = {**self.safety, "who": self.asked}
            data["drill"] = {**self.drill, "who": self.tested, "owner": self.owner}
            data["everyone"] = [
                {
                    "id": state.entity_id,
                    "name": state.name,
                    "hidden": state.entity_id in self._people.hidden,
                }
                for state in self._hass.states.async_all("person")
            ]
            data |= {"last": self.last, "running": running}
            if self.test and running == "running":
                data["answers"] = [
                    {
                        "name": self._name(person),
                        "at": at,
                        "failed": person in self.test["failed"],
                    }
                    for person, at in self.test["people"].items()
                ]
            data["people"] = [
                {"id": state.entity_id, "name": state.name}
                for state in self._hass.states.async_all("person")
                if self._people.phone(state.entity_id)
            ]
        return data

    def mine(self, person: str, user_id: str, is_admin: bool) -> bool:
        """Czy to konto może odpowiedzieć za tę osobę."""
        state: State | None = self._hass.states.get(person)
        return is_admin or bool(state and state.attributes.get("user_id") == user_id)


async def async_get_household(hass: HomeAssistant) -> Household:
    """Zwróć wspólny stan."""
    if _DATA not in hass.data:
        household = Household(hass, await async_get_people(hass))
        await household.async_load()
        hass.data.setdefault(_DATA, household)
    return hass.data[_DATA]


async def async_setup_household(hass: HomeAssistant) -> None:
    """Podłącz do zdarzeń i widoku."""
    household = await async_get_household(hass)
    people = await async_get_people(hass)
    people.on_travel = household.async_ask
    hass.bus.async_listen(EVENT_ALERT, household.async_on_alert)
    hass.bus.async_listen("mobile_app_notification_action", household.async_on_action)
    for command in (_ws_household, _ws_answer, _ws_set, _ws_try):
        websocket_api.async_register_command(hass, command)

    @callback
    def begin(_hass: HomeAssistant) -> None:
        async_track_time_interval(
            hass, household.async_tick, _TICK, cancel_on_shutdown=True
        )

    async_at_started(hass, begin)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/household"})
@websocket_api.async_response
async def _ws_household(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Przekazuj widokowi odpowiedzi domowników na bieżąco."""
    household = await async_get_household(hass)
    user = connection.user

    @callback
    def update() -> None:
        connection.send_event(msg["id"], household.shown(user.id, user.is_admin))

    connection.subscriptions[msg["id"]] = household.async_listen(update)
    connection.send_result(msg["id"])
    update()


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/safe", vol.Required("person"): str}
)
@websocket_api.async_response
async def _ws_answer(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """„Jestem bezpieczny” kliknięte w widoku."""
    household = await async_get_household(hass)
    user = connection.user
    if not household.mine(msg["person"], user.id, user.is_admin):
        connection.send_error(msg["id"], "unauthorized", "Nie możesz tego zmienić")
        return
    await household.async_answer(msg["person"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_household",
        vol.Optional("safety", default={}): dict,
        vol.Optional("drill", default={}): dict,
        vol.Optional("hidden"): [str],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_set(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zapisz, kto bierze udział i kiedy."""
    household = await async_get_household(hass)
    if "hidden" in msg:
        await (await async_get_people(hass)).async_hide(msg["hidden"])
    household.safety = clean_safety(household.safety, msg["safety"])
    household.drill = clean_drill(household.drill, msg["drill"])
    if not household.safety["on"] and household.round:
        await household.async_finish("wyłączone")
    await household.async_save()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/try_household",
        vol.Required("what"): vol.In(["safety", "drill", "end"]),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_try(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Próba na życzenie albo zakończenie pytania."""
    household = await async_get_household(hass)
    if msg["what"] == "end":
        await household.async_finish("zakończone przez administratora", keep=True)
    elif msg["what"] == "safety":
        # Prawdziwego pytania próba nie może zastąpić
        current = household.round
        if current and not (current.get("test") or current.get("closed")):
            connection.send_error(msg["id"], "busy", "Trwa prawdziwe ostrzeżenie")
            return
        await household.async_try_safety()
    else:
        await household.async_start_drill()
    connection.send_result(msg["id"])
