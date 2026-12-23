# Ostrzeżenia alarm.gov.pl dla Home Assistanta (nieoficjalna)

Integracja pokazuje w Home Assistancie ostrzeżenia z publicznego API [alarm.gov.pl](https://alarm.gov.pl) (PL-CAP) dla wybranej gminy, powiatu, województwa albo całego kraju.

> **To projekt prywatny, niezwiązany z MSWiA, RCB ani PSP.**
> Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Działa tylko, gdy działa internet, prąd, Home Assistant i serwer alarm.gov.pl. Nie opieraj na niej bezpieczeństwa swojego ani innych.

**Wersja testowa (0.2).** Portal alarm.gov.pl działa od grudnia 2026 i jego API może się zmieniać.

## Instalacja

1. **Ustawienia → Marketplace → ⋮ → Własne repozytoria**, wklej `https://github.com/agrestbobo/ha-alarm-gov-pl`, typ: integracja.
2. Zainstaluj i uruchom ponownie Home Assistanta.
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → Ostrzeżenia alarm.gov.pl**.
4. Wybierz województwo, powiat i ewentualnie gminę. Kolejny obszar dodajesz tak samo.
5. Dodaj [gotową zakładkę](#gotowa-zakładka) i [powiadomienia na telefon](#powiadomienia-na-telefon).

Nie trzeba konta ani klucza. Do serwera trafia tylko kod TERYT wybranego obszaru.

## Encje

| Encja | Co pokazuje |
| --- | --- |
| Aktywne ostrzeżenia | liczba obowiązujących, w atrybucie `alerts` ich treść |
| Najwyższy poziom | brak, P1, P2, P3, P4 |
| Pilne ostrzeżenie | włączone, gdy obowiązuje P1 lub P2 |
| Ostatni komunikat | nagłówek i pełna treść ostatniej zmiany |
| Zmiana ostrzeżenia | encja zdarzeń: nowe, zmienione, odwołane, koniec zagrożenia |
| Historia | liczba komunikatów, w atrybucie `history` ich lista ze stanem: trwa, odwołane, zmienione, zakończone |
| Połączenie | czy ostatnie sprawdzenie się udało |

Gdy przez ustawiony czas (domyślnie 5 minut) nie ma świeżych danych, encje stają się **niedostępne**. Brak danych nigdy nie jest pokazywany jako brak ostrzeżeń.

## Opcje obszaru

Każdy obszar ma własne (⚙️ przy obszarze):

| Opcja | Zakres | Domyślnie |
| --- | --- | --- |
| Uwzględniaj poziomy | od samego P1 do wszystkich | wszystkie |
| Tylko wybrane zagrożenia | 18 rodzajów ze słownika PL-CAP | wszystkie |
| Uwzględniaj ćwiczenia i testy | tak / nie | nie |
| Trzymaj historię przez | 1–90 dni | 30 dni |
| Najwięcej wpisów w historii | 10–200 | 50 |
| Ćwiczenia i testy w historii | tak / nie | nie |
| Sprawdzaj co | 60–300 s | 60 s |
| Uznaj brak danych po | 2–30 min | 5 min |

Historia uzupełnia się z serwera (do 200 ostatnich komunikatów), więc od razu widać też te sprzed instalacji.

## Gotowa zakładka

Skopiuj [dashboard/alerty.yaml](dashboard/alerty.yaml) i wklej jako nowy widok w YAML. Używa tylko wbudowanych kart i sama znajduje dodane obszary.

## Powiadomienia na telefon

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Ftelefon.yaml)

Wszystko wybierasz z list i suwaków: telefony, obszary, poziomy, głośne poziomy, powtarzanie do potwierdzenia, czytanie na głos i dodatkowe akcje. Dla każdej osoby zrób osobną automatyzację.

**Syrena jako dźwięk (Android).** Home Assistant nie może wskazać dźwięku, ustawia się go w telefonie: wyślij próbę P1, a potem otwórz aplikację Home Assistant → Ustawienia → Aplikacja towarzysząca → Kanały powiadomień → `alarm_stream` i wybierz dźwięk.

## Próba

Akcja **Wyślij próbne ostrzeżenie** (`alarm_gov_pl.wyslij_probne`) wysyła zdarzenie z polami `test: true` i `exercise: true` oraz nagłówkiem zaczynającym się od TEST. Lista obowiązujących ostrzeżeń się nie zmienia.

## Automatyzacja

Każda zmiana wysyła raz zdarzenie `alarm_gov_pl_alert`, także po restarcie Home Assistanta:

```yaml
triggers:
  - trigger: event
    event_type: alarm_gov_pl_alert
conditions:
  - "{{ not trigger.event.data.test }}"
  - "{{ trigger.event.data.type in ['new', 'updated'] and trigger.event.data.priority in ['P1', 'P2'] }}"
actions:
  - action: notify.notify
    data:
      title: "{{ trigger.event.data.priority }}: {{ trigger.event.data.headline }}"
      message: "{{ trigger.event.data.area }}. {{ trigger.event.data.instruction }} (alarm.gov.pl)"
```

Pola zdarzenia: `type` (`new`, `updated`, `cancelled`, `all_clear`), `priority`, `headline`, `event`, `description`, `instruction`, `short_message`, `area`, `teryt`, `sender`, `sent`, `effective`, `expires`, `exercise`, `identifier`, `original_identifier`, `original_headline`, `monitored_area`, `monitored_teryt`, `url`, `test`, `entry_id`, `reported_by`.

### Rozdzielanie według zasięgu

Pole `scope` mówi, jak duży jest obszar: `powiat`, `wojewodztwo` (więcej niż jeden powiat), `kraj` albo `nieznany`. Do tego `voivodeships` (nazwy), `voivodeship_codes` i `teryt` (wszystkie kody). Wystarczy dodać obszar „cała Polska” i jedną automatyzacją wysyłać ostrzeżenia na różne kanały:

```yaml
conditions:
  - "{{ not trigger.event.data.test }}"
  - "{{ '30' in trigger.event.data.voivodeship_codes }}"
```

Przy odwołaniu `priority` to poziom odwoływanego ostrzeżenia. Gdy obserwujesz kilka obszarów, to samo ostrzeżenie przyjdzie dla każdego z nich. Pole `reported_by` zawiera obszary, które zgłosiły je wcześniej, więc puste oznacza pierwsze zgłoszenie.

## English

Unofficial Home Assistant integration for Poland's public warning portal alarm.gov.pl (PL-CAP). Pick a commune, a county, a voivodeship or the whole country. It is not affiliated with any public authority and must not be relied on for safety.

Licencja: MIT
