"""Reguły PL-CAP bez zależności od Home Assistanta (łatwe do testowania)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
import re
from typing import Any

LEVELS = ("P1", "P2", "P3", "P4")
TYPE_NEW = "new"
TYPE_UPDATED = "updated"
TYPE_CANCELLED = "cancelled"
TYPE_ALL_CLEAR = "all_clear"
EVENT_TYPES = [TYPE_NEW, TYPE_UPDATED, TYPE_CANCELLED, TYPE_ALL_CLEAR]

SEEN_KEEP = timedelta(days=7)

# Pola tekstowe komunikatu, na których polega reszta kodu
_TEXTS = (
    "identifier",
    "msgType",
    "capStatus",
    "state",
    "priority",
    "headline",
    "event",
    "eventCode",
    "description",
    "instruction",
    "shortMessage",
    "areaDesc",
    "senderName",
    "sentAt",
    "effectiveAt",
    "expiresAt",
    "references",
)

_TIMES = ("sentAt", "effectiveAt", "expiresAt")

# Słownik zdarzeń PL-CAP, wersja 2026.3
HAZARDS = {
    "MET-BURZA": "burza",
    "MET-WIATR": "silny wiatr",
    "MET-UPAL": "upał",
    "HYD-POWODZ": "powódź",
    "FIRE-LAS": "pożar lasu",
    "FIRE-BUDYNEK": "pożar obiektu",
    "CBRNE-CHEM": "zagrożenie chemiczne",
    "CBRNE-RAD": "zagrożenie radiacyjne",
    "HEALTH-EPID": "zagrożenie epidemiczne",
    "ENV-POWIETRZE": "zanieczyszczenie powietrza",
    "INFRA-ENERGIA": "awaria energetyczna",
    "INFRA-WODA": "awaria wodociągów",
    "TRANSPORT-DROGA": "zamknięcie drogi i utrudnienia",
    "SECURITY-TERROR": "zagrożenie terrorystyczne",
    "SECURITY-MIL": "zagrożenie militarne",
    "SECURITY-AIR": "zagrożenie z powietrza",
    "RESCUE-EWAK": "ewakuacja",
    "OTHER-ALARM": "inne zagrożenie",
}

DEFAULT_COLORS = {"P1": "#e53935", "P2": "#fb8c00", "P3": "#fbc02d", "P4": "#1e88e5"}

# Żarówka z kolorem ekranowym świeci blado, więc domyślne mają mocniejsze odpowiedniki
_LIGHT_COLORS = {
    "P1": [255, 0, 0],
    "P2": [255, 160, 0],  # przy 110 żarówki wyglądają na czerwone
    "P3": [255, 200, 0],
    "P4": [0, 90, 255],
}

SCOPE_COUNTRY = "kraj"
SCOPE_VOIVODESHIP = "wojewodztwo"
SCOPE_COUNTY = "powiat"
SCOPE_UNKNOWN = "nieznany"
SCOPE_PART = "czesc"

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


# Słownik alarm.gov.pl nie podaje miast na prawach powiatu
CITY_COUNTIES = {
    "0261": "Jelenia Góra",
    "0262": "Legnica",
    "0264": "Wrocław",
    "0265": "Wałbrzych",
    "0461": "Bydgoszcz",
    "0462": "Grudziądz",
    "0463": "Toruń",
    "0464": "Włocławek",
    "0661": "Biała Podlaska",
    "0662": "Chełm",
    "0663": "Lublin",
    "0664": "Zamość",
    "0861": "Gorzów Wielkopolski",
    "0862": "Zielona Góra",
    "1061": "Łódź",
    "1062": "Piotrków Trybunalski",
    "1063": "Skierniewice",
    "1261": "Kraków",
    "1262": "Nowy Sącz",
    "1263": "Tarnów",
    "1461": "Ostrołęka",
    "1462": "Płock",
    "1463": "Radom",
    "1464": "Siedlce",
    "1465": "Warszawa",
    "1661": "Opole",
    "1861": "Krosno",
    "1862": "Przemyśl",
    "1863": "Rzeszów",
    "1864": "Tarnobrzeg",
    "2061": "Białystok",
    "2062": "Łomża",
    "2063": "Suwałki",
    "2261": "Gdańsk",
    "2262": "Gdynia",
    "2263": "Słupsk",
    "2264": "Sopot",
    "2461": "Bielsko-Biała",
    "2462": "Bytom",
    "2463": "Chorzów",
    "2464": "Częstochowa",
    "2465": "Dąbrowa Górnicza",
    "2466": "Gliwice",
    "2467": "Jastrzębie-Zdrój",
    "2468": "Jaworzno",
    "2469": "Katowice",
    "2470": "Mysłowice",
    "2471": "Piekary Śląskie",
    "2472": "Ruda Śląska",
    "2473": "Rybnik",
    "2474": "Siemianowice Śląskie",
    "2475": "Sosnowiec",
    "2476": "Świętochłowice",
    "2477": "Tychy",
    "2478": "Zabrze",
    "2479": "Żory",
    "2661": "Kielce",
    "2861": "Elbląg",
    "2862": "Olsztyn",
    "3061": "Kalisz",
    "3062": "Konin",
    "3063": "Leszno",
    "3064": "Poznań",
    "3261": "Koszalin",
    "3262": "Szczecin",
    "3263": "Świnoujście",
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


def moment(value: Any) -> datetime:
    """Czas do sortowania. Bez poprawnego czasu komunikat jest najstarszy."""
    return parse_time(value) or datetime.min.replace(tzinfo=UTC)


def clean_alert(alert: Any) -> dict[str, Any] | None:
    """Komunikat z polami oczekiwanych typów albo None, gdy nie da się go użyć.

    Jeden dziwny komunikat nie może zatrzymać pozostałych.
    """
    if not isinstance(alert, dict) or not isinstance(alert.get("identifier"), str):
        return None
    result = {
        key: value if isinstance(value, str) or value is None else str(value)
        for key, value in alert.items()
        if key in _TEXTS
    }
    for key in _TIMES:
        # Rok 9999 znaczy „bez końca”, a szablony nie umieją go zamienić na czas lokalny
        if key in result and not (
            (at := parse_time(result[key])) and 1970 < at.year < 9000
        ):
            result[key] = None
    if "geocodes" in alert:
        codes = alert["geocodes"]
        result["geocodes"] = [
            code if isinstance(code, dict) else {"value": code}
            for code in (codes if isinstance(codes, list) else [])
            if isinstance(code, dict | str | int)
        ]
    return {**alert, **result}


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


def what_changed(
    alert: dict[str, Any], history: list[dict[str, Any]]
) -> dict[str, Any]:
    """Co było przed zmianą: pierwsze ostrzeżenie, poprzedni koniec, obszar i poziom."""
    known = {entry["identifier"]: entry for entry in history}
    waiting, chain = references(alert), {}
    while waiting:
        ref = waiting.pop()
        if ref in known and ref not in chain and ref != alert.get("identifier"):
            chain[ref] = known[ref]
            waiting += known[ref].get("replaces") or []
    order = sorted(chain.values(), key=lambda entry: moment(entry.get("sent")))
    area = order[-1].get("area") if order else None
    level = order[-1].get("priority") if order else None
    return {
        "changed": bool(order) or alert.get("msgType") == "Update",
        "first_sent": order[0].get("sent") if order else None,
        "previous_expires": order[-1].get("expires") if order else None,
        # Tylko gdy obszar albo poziom jest inny
        "previous_area": area if area and area != alert.get("areaDesc") else None,
        "previous_priority": level if level != alert.get("priority") else None,
        # Od najstarszej wersji. Odwołanie wskazuje tylko ostatnią
        "previous_identifiers": [entry["identifier"] for entry in order],
        # Poziomy z całej serii. Kto dostał P1, ma się dowiedzieć o spadku i końcu
        "previous_priorities": sorted(
            {entry["priority"] for entry in order if entry.get("priority")}
        ),
    }


def still_active(
    cancelled: dict[str, Any], priority: Any, active: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """Pilne ostrzeżenie, które po odwołaniu nadal trwa na tym samym terenie.

    RCB wydaje czasem nowy alarm i dopiero potem odwołuje stary.
    """
    codes = area_codes(cancelled)
    for alert in active:  # od najpilniejszego
        if (
            is_exercise(alert) == is_exercise(cancelled)
            and rank(alert.get("priority")) <= max(2, rank(priority))
            and (not codes or any(covers(alert, code) for code in codes))
        ):
            return alert
    return None


def replaced_at(history: list[dict[str, Any]]) -> dict[str, str]:
    """Kiedy wyszła nowsza wersja: {stary identyfikator: czas nowszego}."""
    result: dict[str, str] = {}
    for entry in sorted(
        history, key=lambda entry: moment(entry.get("sent")), reverse=True
    ):
        result |= {ref: entry["sent"] for ref in entry.get("replaces") or []}
    return result


def area_codes(alert: dict[str, Any]) -> list[str]:
    """Kody TERYT obszaru, bez powtórzeń."""
    codes = [str(code.get("value")) for code in alert.get("geocodes") or []]
    return list(dict.fromkeys(code for code in codes if code != "None"))


def area_options(counties: dict[str, str]) -> list[str]:
    """Obszary do wyboru w schemacie, np. "Poznań (3064)". Liczy się kod w nawiasie."""
    names = list(counties.values())
    result = ["cała Polska (PL)"]
    result += [f"województwo {name} ({code})" for code, name in VOIVODESHIPS.items()]
    result += [f"{name} ({code})" for code, name in CITY_COUNTIES.items()]
    for code, name in sorted(counties.items()):
        # Powiaty o tej samej nazwie, np. bielski, rozróżnia województwo
        same = names.count(name) > 1 and code[:2] in VOIVODESHIPS
        result.append(f"{name}{f', {VOIVODESHIPS[code[:2]]}' if same else ''} ({code})")
    return result


def plain(text: Any) -> str:
    """Małe litery bez polskich znaków, do porównywania wiadomości radiowych."""
    table = str.maketrans("ąćęłńóśźż", "acelnoszz")
    return " ".join(str(text or "").lower().translate(table).split())


# Zwykła rozmowa o burzy to nie ostrzeżenie
_WARNING = re.compile(r"\bp[1-4]\b|alarm|uwaga|ostrzez|komunikat|\brcb\b")


def places(text: Any) -> tuple[set[str], set[str]]:
    """Powiaty i województwa wymienione w tekście, bez polskich znaków."""
    text = plain(text)
    counties = set(re.findall(r"\bpow(?:iat|iaty|\.)?\s+([a-z-]{4,})", text))
    regions = {plain(name) for name in VOIVODESHIPS.values()}
    return counties, set(re.findall(r"[a-z-]+", text)) & regions


def _apart(ours: set[str], theirs: set[str]) -> bool:
    """Oba teksty podają miejsce i żadne się nie zgadza. Nazwa w radiu bywa ucięta."""
    return bool(ours and theirs) and not any(
        a.startswith(b) or b.startswith(a) for a in ours for b in theirs
    )


def same_warning(
    message: Any, headline: Any, area: Any = "", shorts: Iterable[Any] = ()
) -> bool:
    """Czy wiadomość z radia mówi o tym samym ostrzeżeniu, a nie o odwołaniu.

    Początek tytułu bywa taki sam w całej Polsce, więc liczy się też miejsce.
    Integracja nadaje krótki tekst urzędowy (shorts), a w nim tytuł jest inny.
    """
    # Po myślniku w tytule jest już miejsce, porównywane niżej
    title = str(headline or "").split(" — ")[0]
    start = plain(title).removeprefix("test: ")[:18].strip()
    text = re.sub(r"czekaj na [^.]*odwola[^.]*", "", plain(message))
    # Bez miejsca krótki tekst jest taki sam dla całej Polski, więc nic nie mówi
    official = any(
        any(places(short)) and plain(short)[:60] in plain(message) for short in shorts
    )
    if "odwol" in text or not (official or (len(start) > 5 and start in text)):
        return False
    if not _WARNING.search(text):
        return False
    ours, theirs = places(f"{headline} {area}"), places(message)
    return not (_apart(ours[0], theirs[0]) or _apart(ours[1], theirs[1]))


def clean_colors(colors: Any) -> dict[str, str]:
    """Kolory wszystkich poziomów. Brakujące i błędne zastępuje domyślnymi."""
    colors = colors if isinstance(colors, dict) else {}
    return {
        level: value.lower()
        if isinstance(value := colors.get(level), str)
        and re.fullmatch(r"#[0-9a-fA-F]{6}", value)
        else default
        for level, default in DEFAULT_COLORS.items()
    }


def event_colors(priority: Any, colors: dict[str, str]) -> dict[str, Any]:
    """Kolor na ekran i dla świateł. Nieznany poziom ma kolor P1."""
    level = priority if priority in LEVELS else "P1"
    value = colors[level]
    if value == DEFAULT_COLORS[level]:
        light = _LIGHT_COLORS[level]
    else:
        light = [int(value[i : i + 2], 16) for i in (1, 3, 5)]
    # Przy czystej czerwieni (x + y = 1) część żarówek Zigbee gaśnie
    return {"color": value, "light_color": [max(16, part) for part in light]}


def text_color(background: str) -> str:
    """Czarny albo biały, zależnie co lepiej widać na tym tle."""
    red, green, blue = (int(background[i : i + 2], 16) for i in (1, 3, 5))
    return "#000000" if red * 299 + green * 587 + blue * 114 > 150000 else "#ffffff"


def area_name(name: str) -> str:
    """Nazwa do porównania: „Chełm (gmina wiejska)” i „GMINA CHEŁM” to to samo."""
    short = name.partition(" (")[0].casefold()
    return re.sub(r"^(gmina|miasto|powiat|województwo) ", "", short).strip()


def overlap(one: str, other: str) -> bool:
    """Czy jeden obszar leży w drugim.

    Ostatnia cyfra kodu gminy to jej rodzaj i zmienia się, gdy wieś zostaje miastem,
    więc gminy porównujemy po sześciu pierwszych.
    """
    one, other = one[:6], other[:6]
    return one.startswith(other) or other.startswith(one)


def covers(alert: dict[str, Any], teryt: str) -> bool:
    """Czy komunikat dotyczy obszaru. Dopasowuje w obie strony, jak serwer.

    Powiat dostaje ostrzeżenia dla swojego województwa i dla swoich gmin.
    Komunikat bez obszaru dotyczy wszystkich, żeby go nie zgubić.
    """
    codes = area_codes(alert)
    return (
        teryt == "PL" or not codes or any(c == "PL" or overlap(c, teryt) for c in codes)
    )


def includes(teryt: str) -> str | None:
    """Co jeszcze obejmuje obszar. Nazwa mówi tylko o ostatnim wyborze."""
    more = {
        2: "powiatów, gmin i całej Polski",
        4: "gmin, województwa i całej Polski",
        7: "powiatu, województwa i całej Polski",
    }.get(len(teryt))
    return f"Także ostrzeżenia dla {more}" if more and teryt != "PL" else None


# Wykazy powiatów: aktualny i ten z paczki. Komplet z jednego wystarczy, bo po zmianie
# podziału RCB i nasz wykaz mogą się chwilę różnić
_COUNTIES: list[dict[str, set[str]]] = []


def set_counties(*lists: Iterable[str]) -> None:
    """Podaj wykazy powiatów bez miast na prawach powiatu, te dopisujemy sami."""
    _COUNTIES.clear()
    for codes in lists:
        groups: dict[str, set[str]] = {}
        for code in {*codes, *CITY_COUNTIES}:
            groups.setdefault(code[:2], set()).add(code)
        _COUNTIES.append(groups)


def whole_voivodeships(codes: list[str]) -> list[str]:
    """Województwa objęte w całości: własnym kodem albo kompletem powiatów.

    RCB zapisuje to na oba sposoby.
    """
    given = set(codes)
    return [
        code
        for code in VOIVODESHIPS
        if "PL" in given
        or code in given
        or any(groups.get(code, {""}) <= given for groups in _COUNTIES)
    ]


OWN = "own"


def relation(codes: list[str], teryt: str) -> str:
    """Na jakim poziomie ostrzeżenie dotyczy obszaru.

    own = dokładnie na jego poziomie, powiat / wojewodztwo / kraj = na poziomie
    jednostki nad nim, czesc = tylko mniejszego miejsca w środku, pusty = wcale.
    """
    known = [code for code in codes if code == "PL" or re.fullmatch(r"\d{2}|\d{4}|\d{6,7}", code)]
    if not known:
        return OWN  # nie wiadomo, kogo dotyczy, więc wszystkich
    whole = whole_voivodeships(known)
    if len(whole) == len(VOIVODESHIPS):
        return OWN if teryt == "PL" else SCOPE_COUNTRY
    if teryt[:2] in whole:
        return OWN if len(teryt) == 2 else SCOPE_VOIVODESHIP
    if teryt == "PL":
        return SCOPE_PART
    inside = SCOPE_PART if any(code.startswith(teryt) for code in known) else ""
    if len(teryt) == 2:
        return inside
    county = teryt[:4]
    # Miasto na prawach powiatu to jedna gmina, więc jej kod też oznacza całe miasto
    if county in known or (
        county in CITY_COUNTIES and any(code[:6] == f"{county}01" for code in known)
    ):
        return OWN if len(teryt) == 4 else SCOPE_COUNTY
    return OWN if len(teryt) > 4 and any(code[:6] == teryt[:6] for code in known) else inside


def accepts(rule: dict[str, Any], level: str) -> bool:
    """Czy wiersz z przełącznikami bierze ostrzeżenie z tego poziomu."""
    if level == SCOPE_PART:
        return rule.get(level) is True  # tylko gdy ktoś sam to włączył
    return level == OWN or (level in (SCOPE_COUNTY, SCOPE_VOIVODESHIP, SCOPE_COUNTRY) and rule.get(level) is not False)


def earlier_codes(alert: dict[str, Any], history: list[dict[str, Any]]) -> list[list[str]]:
    """Kody obszaru z wcześniejszych wersji tego samego ostrzeżenia."""
    before = set(what_changed(alert, history)["previous_identifiers"])
    return [entry["codes"] for entry in history if entry["identifier"] in before and "codes" in entry]


def coverage(codes: list[str]) -> dict[str, Any]:
    """Zasięg ostrzeżenia, żeby łatwo rozdzielać je na kanały i odbiorców.

    scope = "powiat", gdy wszystkie kody leżą w jednym powiecie, "wojewodztwo",
    gdy obejmuje więcej powiatów lub województw, "kraj" dla całej Polski.
    """
    regions = sorted({code[:2] for code in codes if code[:2] in VOIVODESHIPS})
    counties = {code[:4] for code in codes if len(code) >= 4}
    if len(whole_voivodeships(codes)) == len(VOIVODESHIPS):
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
        "county_codes": sorted(code for code in counties if code[:2] in VOIVODESHIPS),
        # Powiaty, z których są tylko niektóre gminy
        "partial_codes": sorted(
            {code[:4] for code in codes if len(code) > 4 and code[:4] not in codes}
        ),
        # Ostrzeżenie dla całego województwa, a nie tylko dla niektórych powiatów
        "whole_codes": regions
        if "PL" in codes
        else sorted({code for code in codes if code in VOIVODESHIPS}),
        "voivodeship_codes": regions,
        "voivodeships": [VOIVODESHIPS[code] for code in regions],
    }


def is_exercise(alert: dict[str, Any]) -> bool:
    """Czy to ćwiczenie, test lub komunikat techniczny."""
    return alert.get("capStatus") != "Actual"


def is_all_clear(alert: dict[str, Any]) -> bool:
    """Osobna informacja o końcu zagrożenia, wysyłana jako zwykły Alert."""
    return alert.get("msgType") != "Cancel" and bool(alert.get("spo13Closure"))


def hazard_wanted(alert: dict[str, Any], hazards: list[str]) -> bool:
    """Czy rodzaj zagrożenia jest wybrany. Nieznany rodzaj zawsze przechodzi."""
    code = alert.get("eventCode")
    return not hazards or code not in HAZARDS or code in hazards


def is_over(expires: Any) -> bool:
    """Czy minął podany czas końca."""
    at = parse_time(expires)
    return at is not None and at <= datetime.now(UTC)


def is_expired(alert: dict[str, Any], now: datetime) -> bool:
    """Czy minął czas obowiązywania. Brak czasu oznacza: nadal obowiązuje."""
    expires = parse_time(alert.get("expiresAt"))
    return expires is not None and expires <= now


def active_alerts(
    alerts: list[dict[str, Any]],
    now: datetime,
    exercises: bool,
    min_level: str,
    hazards: list[str] | None = None,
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
        and hazard_wanted(alert, hazards or [])
        and alert["identifier"] not in replaced
    ]
    return sorted(
        sorted(result, key=lambda a: moment(a.get("sentAt")), reverse=True),
        key=lambda a: rank(a.get("priority")),
    )


def find_events(
    alerts: list[dict[str, Any]],
    seen: dict[str, dict[str, Any]],
    now: datetime,
    exercises: bool,
    min_level: str,
    hazards: list[str] | None = None,
) -> tuple[list[AlertEvent], dict[str, dict[str, Any]]]:
    """Porównaj odpowiedź API z tym, co już zgłoszono.

    Zwraca nowe zdarzenia i zaktualizowany rejestr. Rejestr trzyma też komunikaty
    pominięte (notified=False), żeby ich odwołanie nie wywołało powiadomienia.
    """
    oldest = (now - SEEN_KEEP).isoformat()
    seen = {key: value for key, value in seen.items() if value.get("at", "") >= oldest}
    events: list[AlertEvent] = []

    for alert in sorted(alerts, key=lambda a: moment(a.get("sentAt"))):
        identifier = alert["identifier"]
        if identifier in seen or is_expired(alert, now):
            continue
        # Lista z API nie zawiera pola references, jest dopiero w pełnej treści.
        # Bez niego nie wiadomo, co odwołano, więc próbujemy znów za chwilę.
        if alert.get("msgType") == "Cancel" and "references" not in alert:
            continue

        # Od najstarszego. Rejestr ma kolejność zgłaszania
        refs = references(alert)
        previous = [
            (ref, old)
            for ref, old in seen.items()
            if ref in refs and old.get("notified")
        ]
        priority = alert.get("priority")
        found: list[AlertEvent] = []

        if alert.get("msgType") == "Cancel":
            # Odwołanie może wskazać całą serię. Zastąpionych już nie odwołuj osobno
            still = [item for item in previous if not item[1].get("closed")]
            found = [
                AlertEvent(TYPE_CANCELLED, alert, old["priority"], ref, old["headline"])
                for ref, old in still or previous[-1:]
            ]
        elif exercises or not is_exercise(alert):
            wanted = rank(priority) <= rank(min_level)
            if previous or (wanted and hazard_wanted(alert, hazards or [])):
                kind = TYPE_NEW
                if is_all_clear(alert):
                    kind = TYPE_ALL_CLEAR
                elif previous or alert.get("msgType") == "Update":
                    kind = TYPE_UPDATED
                found = [
                    AlertEvent(
                        kind,
                        alert,
                        priority,
                        previous[-1][0] if previous else None,
                        previous[-1][1]["headline"] if previous else None,
                    )
                ]

        events += found
        if found:
            seen |= {ref: {**old, "closed": True} for ref, old in previous}
        seen[identifier] = {
            "at": now.isoformat(),
            "notified": bool(found),
            "priority": found[-1].priority if found else priority,
            "headline": alert.get("headline"),
        }

    return events, seen


_PLACES = ("voivodeship_codes", "county_codes", "whole_codes", "partial_codes")


def merge_history(
    history: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    now: datetime,
    days: int,
    limit: int,
) -> list[dict[str, Any]]:
    """Dopisz komunikaty do historii: najnowsze pierwsze, odwołania jako stan wpisu."""
    entries = {entry["identifier"]: entry for entry in history}
    for alert in alerts:
        if alert.get("msgType") not in ("Alert", "Update") or is_all_clear(alert):
            continue
        old = entries.get(alert["identifier"], {})
        entries[alert["identifier"]] = {
            "identifier": alert["identifier"],
            "priority": alert.get("priority"),
            "headline": alert.get("headline") or "",
            "area": alert.get("areaDesc") or "",
            "sent": alert.get("sentAt") or old.get("sent") or now.isoformat(),
            "expires": alert.get("expiresAt"),
            "state": alert.get("state") or old.get("state"),
            "replaces": references(alert) or old.get("replaces", []),
            "exercise": is_exercise(alert),
            "event_code": alert.get("eventCode") or old.get("event_code"),
            "codes": area_codes(alert) or old.get("codes", []),
            **(
                {
                    key: value
                    for key, value in coverage(area_codes(alert)).items()
                    if key in _PLACES
                }
                if area_codes(alert) or "county_codes" not in old
                else {key: old.get(key, []) for key in _PLACES}
            ),
        }
    oldest = now - timedelta(days=days)
    result = []
    for entry in entries.values():
        sent = parse_time(entry["sent"])
        if sent is None or sent >= oldest:
            result.append(entry)
    result.sort(key=lambda entry: moment(entry["sent"]), reverse=True)
    return result[:limit]


def history_status(entry: dict[str, Any], now: datetime) -> str:
    """Stan wpisu: active, cancelled, updated albo expired."""
    if entry.get("state") == "Cancelled":
        return "cancelled"
    if entry.get("state") == "Updated":
        return "updated"
    expires = parse_time(entry.get("expires"))
    return "expired" if expires and expires <= now else "active"


ACCOUNT = {"areas": None, "level": "P4", "badge": True}
PERSON: dict[str, Any] = {
    "phone": "",
    "travel": False,
    "travel_level": "P2",
    "travel_wait": 10,
    "travel_tell": [],
    "summary": False,
    "summary_time": "07:00",
    "summary_days": [0, 1, 2, 3, 4, 5, 6],
    "summary_level": "P4",
    "summary_empty": False,
}


def _texts(value: Any, limit: int = 100) -> list[str]:
    items = value if isinstance(value, list) else []
    return list(dict.fromkeys(item[:255] for item in items if isinstance(item, str)))[
        :limit
    ]


def clean_account(old: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
    """Ustawienia konta: „Moja okolica” i liczba w menu. areas=None to domyślne."""
    new = {**ACCOUNT, **old}
    if "areas" in change:
        new["areas"] = None if change["areas"] is None else _texts(change["areas"])
    if change.get("level") in LEVELS:
        new["level"] = change["level"]
    if isinstance(change.get("badge"), bool):
        new["badge"] = change["badge"]
    return new


def clean_person(old: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
    """Ustawienia osoby: ostrzeżenia w podróży i poranne podsumowanie."""
    new = {**PERSON, **old}
    for key in ("travel", "summary", "summary_empty"):
        if isinstance(change.get(key), bool):
            new[key] = change[key]
    for key in ("travel_level", "summary_level"):
        if change.get(key) in LEVELS:
            new[key] = change[key]
    if isinstance(change.get("travel_wait"), int | float):
        new["travel_wait"] = max(0, min(30, int(change["travel_wait"])))
    if "travel_tell" in change:
        new["travel_tell"] = _texts(change["travel_tell"], 20)
    if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(change.get("summary_time") or "")):
        new["summary_time"] = change["summary_time"]
    if isinstance(change.get("summary_days"), list):
        new["summary_days"] = [day for day in range(7) if day in change["summary_days"]]
    if re.fullmatch(r"(mobile_app_[a-z0-9_]{1,200})?", str(change.get("phone", "-"))):
        new["phone"] = change["phone"]
    return new


def clean_people(people: Any) -> list[str]:
    """Lista osób Home Assistanta."""
    return [item for item in _texts(people) if item.startswith("person.")]


def my_areas(account: dict[str, Any], observed: list[str]) -> list[str]:
    """„Moja okolica”. Bez wyboru: wszystkie obserwowane poza całym krajem."""
    if account.get("areas") is None:
        return [teryt for teryt in observed if teryt != "PL"]
    return [teryt for teryt in observed if teryt in account["areas"]]


def at_home(county: str, areas: list[str]) -> bool:
    """Czy powiat należy do okolicy. Cała Polska się nie liczy, bo nie byłoby podróży."""
    return any(
        area != "PL" and (county.startswith(area) or area.startswith(county))
        for area in areas
    )


SAFETY: dict[str, Any] = {"on": False, "level": "P1", "who": [], "remind": 5}
DRILL: dict[str, Any] = {
    "on": False,
    "week": 1,
    "day": 5,
    "time": "12:00",
    "who": [],
    "owner": "",
    "done": "",  # miesiąc ostatniej próby
}


def clean_safety(old: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
    """Ustawienia „Jestem bezpieczny”. Tylko P1 albo P1 i P2, bo niższe są zbyt częste."""
    new = {**SAFETY, **old}
    if isinstance(change.get("on"), bool):
        new["on"] = change["on"]
    if change.get("level") in ("P1", "P2"):
        new["level"] = change["level"]
    if "who" in change:
        new["who"] = _texts(change["who"], 20)
    if isinstance(change.get("remind"), int | float):
        new["remind"] = max(0, min(30, int(change["remind"])))
    return new


def clean_drill(old: dict[str, Any], change: dict[str, Any]) -> dict[str, Any]:
    """Ustawienia próby raz w miesiącu."""
    new = {**DRILL, **old}
    if isinstance(change.get("on"), bool):
        new["on"] = change["on"]
    for key, high in (("week", 4), ("day", 6)):
        if type(change.get(key)) is int and int(key == "week") <= change[key] <= high:
            new[key] = change[key]
    if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(change.get("time") or "")):
        new["time"] = change["time"]
    if "who" in change:
        new["who"] = _texts(change["who"], 20)
    for key in ("owner", "done"):
        if isinstance(change.get(key), str):
            new[key] = change[key][:255]
    return new


MORE = " Dalszy ciąg w widoku Alerty."


def whole_sentences(text: str, limit: int) -> str:
    """Treść słowo w słowo. Skraca ją tylko limit wielkości powiadomienia, na końcu zdania.

    Limit jest w bajtach, bo tak liczy telefon, a polska litera zajmuje dwa.
    """
    text = text.strip()
    if len(text.encode()) <= limit:
        return text
    part = text.encode()[:limit].decode(errors="ignore")
    found = re.match(r"(?s)(.*(?<! np)(?<! tj)(?<! ul)(?<!m\.in)[.!?])\s", part)
    return (found[1] if found else part.rsplit(" ", 1)[0] + "…") + MORE


VOICES = ("full", "short", "title", "own")
_FIELDS = re.compile(r"\{(poziom|tytu[łl]|obszar|instrukcja|do kiedy)\}")


def _sentences(*parts: Any) -> str:
    texts = [text for part in parts if (text := str(part or "").strip())]
    return " ".join(text if text[-1] in ".!?:…" else f"{text}." for text in texts)


def spoken(
    alert: dict[str, Any], mode: str = "full", own: str = "", until: str = ""
) -> str:
    """Co czytać na głos, jednakowo na telefonie i na głośnikach.

    Domyślnie tytuł, obszar i instrukcja słowo w słowo od nadawcy. Krócej albo inaczej
    tylko wtedy, gdy użytkownik sam tak wybrał. Zapowiedź na początku jest zawsze.
    """
    start, headline = "", str(alert.get("headline") or "").strip()
    if alert.get("test"):
        # Tytuł z własnej automatyzacji też może zaczynać się od „próba”
        headline = headline.removeprefix("TEST: ")
        start = "" if headline.lower().startswith("próba") else "Próba. "
        headline = headline[:1].upper() + headline[1:]
    elif alert.get("exercise"):
        start = "Ćwiczenie. "
    if alert.get("type") == TYPE_UPDATED:
        start += "Zmiana ostrzeżenia. "
    area, instruction = alert.get("area"), str(alert.get("instruction") or "")
    body = ""
    if mode == "title":
        body = _sentences(headline, area)
    elif mode == "short":
        body = _sentences(headline, area, whole_sentences(instruction, 330))
    elif mode == "own":
        values = {
            "poziom": alert.get("priority"),
            "obszar": area,
            "instrukcja": instruction,
            "do kiedy": until,
        }
        body = _FIELDS.sub(
            lambda found: str(values.get(found[1], headline) or "").strip(), own
        ).strip()
    # Pusty własny tekst nie może uciszyć alarmu
    body = body or _sentences(headline, area, instruction)
    return whole_sentences(start + body, 3000)


DEFAULT_SPEED = 10.0  # znaków na sekundę, z zapasem na wolniejszy głos


def reading_seconds(text: str, speed: float = DEFAULT_SPEED) -> float:
    """Ile potrwa czytanie."""
    return round(len(text) / speed + 1, 1)


def slowest(measured: dict[str, float]) -> float:
    """Wspólne tempo z pomiarów: najwolniejszy głos i 5% zapasu."""
    return min(20.0, max(5.0, int(min(measured.values()) / 1.05 * 10) / 10))


def clean_pace(data: Any) -> dict[str, Any]:
    """Tempo i przerwa. Błędne wartości zastępuje domyślnymi."""
    data = data if isinstance(data, dict) else {}

    def number(value: Any, low: float, high: float, default: float) -> float:
        good = isinstance(value, int | float) and not isinstance(value, bool)
        return float(min(high, max(low, value))) if good else default

    measured = data.get("measured")
    return {
        "speed": number(data.get("speed"), 5, 20, DEFAULT_SPEED),
        "pause": number(data.get("pause"), 1, 15, 2.0),
        "mode": data.get("mode") if data.get("mode") in VOICES else "full",
        "own": str(data.get("own") or "")[:500],
        "measured": {
            str(key): number(value, 4, 40, DEFAULT_SPEED)
            for key, value in (measured if isinstance(measured, dict) else {}).items()
        },
    }


def on_screen(alert: dict[str, Any]) -> dict[str, str]:
    """Obszar i instrukcja na ekran. Android nie przyjmie powiadomienia ponad 4 KB."""
    area = str(alert.get("area") or "")
    if len(area.encode()) > 1200:
        part = area.encode()[:1200].decode(errors="ignore").rsplit(", ", 1)[0]
        area = f"{part} i inne, cała lista w widoku Alerty"
    return {
        "screen_area": area,
        "screen_instruction": whole_sentences(
            str(alert.get("instruction") or ""), 1500
        ),
    }


def drill_day(year: int, month: int, week: int, day: int) -> date:
    """Np. pierwsza sobota miesiąca: week=1, day=5."""
    first = date(year, month, 1)
    return first + timedelta(days=(day - first.weekday()) % 7 + 7 * (week - 1))


def touches(codes: list[str], county: str) -> bool:
    """Czy ostrzeżenie obejmuje powiat. Bez podanego obszaru lepiej zapytać."""
    return not codes or any(
        code == "PL" or code.startswith(county) or county.startswith(code)
        for code in codes
    )
