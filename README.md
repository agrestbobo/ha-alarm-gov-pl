# Ostrzeżenia alarm.gov.pl dla Home Assistanta (nieoficjalna)

Integracja pokazuje w Home Assistancie ostrzeżenia z publicznego API [alarm.gov.pl](https://alarm.gov.pl) (PL-CAP) dla wybranego powiatu, województwa albo całego kraju.

> **To projekt prywatny, niezwiązany z MSWiA, RCB ani PSP.**
> Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Działa tylko, gdy działa internet, prąd, Home Assistant i serwer alarm.gov.pl. Nie opieraj na niej bezpieczeństwa swojego ani innych.

**Wersja testowa (0.1).** Portal alarm.gov.pl działa od grudnia 2026 i jego API może się zmieniać.

## Instalacja

1. **Ustawienia → Marketplace → ⋮ → Własne repozytoria**, wklej `https://github.com/agrestbobo/ha-alarm-gov-pl`, typ: integracja.
2. Zainstaluj i uruchom ponownie Home Assistanta.
3. **Ustawienia → Urządzenia i usługi → Dodaj integrację → Ostrzeżenia alarm.gov.pl**.
4. Wybierz województwo, potem powiat. Kolejny obszar dodajesz tak samo.

Nie trzeba konta ani klucza. Do serwera trafia tylko kod TERYT wybranego obszaru.

## Encje

| Encja | Co pokazuje |
| --- | --- |
| Aktywne ostrzeżenia | liczba obowiązujących, w atrybucie `alerts` ich treść |
| Najwyższy poziom | brak, P1, P2, P3, P4 |
| Pilne ostrzeżenie | włączone, gdy obowiązuje P1 lub P2 |
| Ostatni komunikat | nagłówek i pełna treść ostatniej zmiany |
| Zmiana ostrzeżenia | encja zdarzeń: nowe, zmienione, odwołane, koniec zagrożenia |
| Połączenie | czy ostatnie sprawdzenie się udało |

Gdy przez ustawiony czas (domyślnie 5 minut) nie ma świeżych danych, encje stają się **niedostępne**. Brak danych nigdy nie jest pokazywany jako brak ostrzeżeń.

## Opcje

- **Uwzględniaj poziomy:** od samego P1 do wszystkich.
- **Uwzględniaj ćwiczenia i testy:** domyślnie wyłączone.
- **Sprawdzaj co:** suwak 30–300 s, domyślnie 60 s.
- **Uznaj brak danych po:** suwak 2–30 min, domyślnie 5 min.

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

Pola zdarzenia: `type` (`new`, `updated`, `cancelled`, `all_clear`), `priority`, `headline`, `event`, `description`, `instruction`, `short_message`, `area`, `teryt`, `sender`, `sent`, `effective`, `expires`, `exercise`, `identifier`, `original_identifier`, `original_headline`, `monitored_area`, `monitored_teryt`, `url`, `test`.

### Rozdzielanie według zasięgu

Pole `scope` mówi, jak duży jest obszar: `powiat`, `wojewodztwo` (więcej niż jeden powiat), `kraj` albo `nieznany`. Do tego `voivodeships` (nazwy), `voivodeship_codes` i `teryt` (wszystkie kody). Wystarczy dodać obszar „cała Polska” i jedną automatyzacją wysyłać ostrzeżenia na różne kanały:

```yaml
conditions:
  - "{{ not trigger.event.data.test }}"
  - "{{ '30' in trigger.event.data.voivodeship_codes }}"
```

Przy odwołaniu `priority` to poziom odwoływanego ostrzeżenia. Gdy obserwujesz kilka obszarów, to samo ostrzeżenie przyjdzie dla każdego z nich; rozpoznasz je po `identifier`.

## English

Unofficial Home Assistant integration for Poland's public warning portal alarm.gov.pl (PL-CAP). Pick a county, a voivodeship or the whole country. It is not affiliated with any public authority and must not be relied on for safety.

Licencja: MIT
