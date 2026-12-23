# Ostrzeżenia dla Polski (nieoficjalne) – integracja Home Assistant

Integracja pokazuje w Home Assistancie ostrzeżenia z publicznego API [alarm.gov.pl](https://alarm.gov.pl) (PL-CAP) dla wybranej gminy, powiatu, województwa albo całego kraju.

> **To projekt prywatny, niezwiązany z MSWiA, RCB ani PSP.**
> Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Działa tylko, gdy działa internet, prąd, Home Assistant i serwer alarm.gov.pl. Nie opieraj na niej bezpieczeństwa swojego ani innych.

**Wersja testowa (0.4).** Portal alarm.gov.pl działa od grudnia 2026 i jego API może się zmieniać.

## Instalacja

1. **Ustawienia → Marketplace → ⋮ → Własne repozytoria**, wklej `https://github.com/agrestbobo/ha-alarm-gov-pl`, typ: integracja.
2. Zainstaluj i uruchom ponownie Home Assistanta.
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → Ostrzeżenia dla Polski**.
4. Wybierz województwo, powiat i ewentualnie gminę. Kolejny obszar dodajesz tak samo.
5. Zgódź się na dodanie widoku „Alerty” do menu bocznego i dodaj [powiadomienia na telefon](#powiadomienia-na-telefon).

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

Wszystkie obszary korzystają z **jednego wspólnego zapytania**, więc liczba obszarów nie zwiększa ruchu. Przy różnych wartościach „Sprawdzaj co” obowiązuje najkrótsza. Osobno pobierana jest pełna treść nowego komunikatu (raz) i historia (co godzinę oraz po zmianie).

Historia uzupełnia się z serwera (do 200 ostatnich komunikatów), więc od razu widać też te sprzed instalacji.

## Widok „Alerty”

Integracja sama dodaje go do menu bocznego. Pyta o to przy pierwszym obszarze, później zmienisz to w opcjach obszaru („Widok Alerty w menu bocznym”).

- **Teraz:** stan każdego obszaru i treść obowiązujących ostrzeżeń.
- **Historia:** cała, z filtrami: poziom, obszar, rodzaj zagrożenia, stan, okres i szukanie. Dotknięcie wpisu pokazuje pełną treść.
- **Powiadomienia:** Twoje automatyzacje z gotowych schematów (telefon i dom), dodawanie nowych, wyciszenie alarmu, próby i ostatnie potwierdzenia.
- **Plansza na ekranach:** wybierasz konta (np. tablet na ścianie), na których alarm w domu zasłoni cały ekran treścią ostrzeżenia i przyciskiem „Potwierdzam”. Nie wymaga dodatków. Głośniki Google Cast z ekranem (np. Nest Hub) pokazują planszę razem z syreną. Po instalacji i aktualizacji odśwież stronę na tablecie.
- **Kolory poziomów:** wspólne dla widoku, powiadomień na telefon i świateł. Światła mogą też mieć własne, ustawiane w alarmie w domu.

Wolisz własny dashboard? [dashboard/alerty.yaml](dashboard/alerty.yaml) to podobna zakładka z samych wbudowanych kart, sama znajduje dodane obszary.

## Powiadomienia na telefon

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Ftelefon.yaml)

Wszystko wybierasz z list i suwaków: telefony, obszary, poziomy, głośne poziomy, powtarzanie do potwierdzenia, czytanie na głos i dodatkowe akcje. Dla każdej osoby zrób osobną automatyzację.

Przycisk **„Potwierdzam”** przerywa dzwonienie, zmienia powiadomienie w „Potwierdzono o…” i zapisuje w widoku, kto przeczytał ostrzeżenie. Możesz też wywołać akcję `alarm_gov_pl.potwierdz` z własnej automatyzacji.

### Ile razy ma dzwonić

W powiadomieniu, w części „Dźwięk”: **Powtórz głośne najwyżej** (0–30 razy) i **Powtarzaj co** (10–120 s). Dzwonienie kończy się po kliknięciu „Potwierdzam”, po odwołaniu alertu albo po ostatnim powtórzeniu.

### Syrena przy P1

**Android.** Home Assistant nie może wskazać dźwięku, wybiera się go raz w telefonie:

1. Pobierz na telefon dźwięk z widoku Alerty („Pobierz dźwięk syreny”) albo użyj własnego pliku MP3 lub OGG. Przenieś go do folderu `Notifications`.
2. Wyślij próbę P1, żeby telefon utworzył kanał powiadomień.
3. Aplikacja Home Assistant → **Ustawienia** → **Aplikacja towarzysząca** → **Kanały powiadomień** → `alarm_stream`.
4. Dotknij **Dźwięk** i wybierz syrenę.
5. Ustaw **głośność budzika**, bo to ona decyduje o głośności alarmu, i wyślij próbę jeszcze raz.

Kanału `alarm_stream` mogą używać też Twoje inne powiadomienia krytyczne, one również dostaną ten dźwięk. Nazwy w menu mogą się trochę różnić między wersjami.

**iPhone.** P1 przychodzi jako powiadomienie krytyczne, z domyślnym dźwiękiem. Przy pierwszym telefon zapyta o zgodę.

## Alarm w domu

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Fdom.yaml)

Syrena na głośnikach i mrugające światła. Wystarczy jedna automatyzacja na dom. Wybierasz:

- obszary, poziomy (domyślnie tylko P1) i najdłuższy czas (10–600 s),
- głośniki, głośność, dźwięk (syrena, gong, własny plik) i czytanie treści głosem,
- światła, efekt (pulsowanie, mruganie, świeci ciągle), kolory (z widoku Alerty albo własne dla każdego poziomu), jasność i tempo,
- warunki, np. „tylko gdy ktoś jest w domu”, oraz własne akcje na początku i na końcu.

„Potwierdzam” ucisza dom i telefon, na którym je kliknięto, a „Wycisz alarm” w widoku Alerty ucisza dom oraz te telefony, które mają włączone „Pozwól wyciszyć ten telefon z widoku Alerty” (domyślnie wyłączone). Alarm kończy się też po odwołaniu ostrzeżenia i po ustawionym czasie. Światła i głośność wracają do stanu sprzed alarmu, radio internetowe też. Spotify trzeba wznowić ręcznie.

Własny przycisk wyciszający, np. pilot przy łóżku, zrobisz akcją `alarm_gov_pl.potwierdz` bez podawania identyfikatora. Wycisza wtedy wszystkie ostrzeżenia z ostatniej godziny.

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

Pola zdarzenia: `type` (`new`, `updated`, `cancelled`, `all_clear`), `priority`, `headline`, `event`, `description`, `instruction`, `short_message`, `area`, `teryt`, `sender`, `sent`, `effective`, `expires`, `exercise`, `identifier`, `original_identifier`, `original_headline`, `monitored_area`, `monitored_teryt`, `url`, `test`, `entry_id`, `reported_by`, `color` (np. `#e53935`), `light_color` (RGB dla świateł), `image` (adres planszy PNG dla Google Cast, może być pusty).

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
