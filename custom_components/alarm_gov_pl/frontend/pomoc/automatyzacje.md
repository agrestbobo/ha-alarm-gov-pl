# Przykłady automatyzacji

Integracja daje Home Assistantowi **czujnik zagrożenia**, taki sam jak czujnik ruchu czy otwarcia drzwi. Możesz go użyć w każdej automatyzacji i na każdym dashboardzie.

Powiadomienia na telefon, syrenę i światła dodasz bez pisania, z [gotowych schematów](../README.md#powiadomienia-na-telefon). Ta strona jest dla tych, którzy chcą więcej.

## Której encji użyć

| Chcesz… | Użyj | Wartość |
| --- | --- | --- |
| reagować na P1 i P2 | Pilne ostrzeżenie | włączone |
| reagować tylko na P1 | Najwyższy poziom | `p1` |
| pokazać lub przeczytać treść | Aktywne ostrzeżenia | lista w atrybucie `alerts` |
| wiedzieć, że czujnik działa | Połączenie | włączone |

Każdy obszar ma własny komplet.

<!-- tylko GitHub -->
W przykładach jest Kraków (`ostrzezenia_krakow`), zamień go na swój. Najłatwiej skopiować przykłady z Home Assistanta: **Alerty → ? Pomoc**. Tam od razu są wpisane Twoje encje.
<!-- koniec -->

## Jak wkleić przykład

**Ustawienia → Automatyzacje i sceny → Utwórz automatyzację → Utwórz nową automatyzację**, potem **⋮ → Edytuj w YAML**. Usuń wszystko, wklej przykład, zamień encje na swoje i zapisz.

## 1. Zamknij rolety, gdy jest zagrożenie

**Gdy** pojawi się P1 lub P2, **zrób:** zamknij rolety.

```yaml
alias: Ostrzeżenie - zamknij rolety
triggers:
  - trigger: state
    entity_id: binary_sensor.ostrzezenia_krakow_pilne_ostrzezenie
    to: "on"
actions:
  - action: cover.close_cover
    target:
      entity_id: cover.rolety_salon
```

Rolet nie otwieraj automatycznie, gdy ostrzeżenie zniknie. Zagrożenie na zewnątrz może trwać dłużej niż komunikat.

## 2. Wycisz alarm przyciskiem przy łóżku

**Gdy** naciśniesz przycisk, **zrób:** ucisz syrenę, światła i planszę.

```yaml
alias: Ostrzeżenie - wycisz przyciskiem
triggers:
  - trigger: state
    entity_id: event.przycisk_sypialnia
actions:
  - action: alarm_gov_pl.potwierdz
    data:
      kto: przycisk w sypialni
```

Wyzwalacz zależy od przycisku, najłatwiej wybrać go z listy w edytorze. Bez podania identyfikatora akcja wycisza wszystkie ostrzeżenia z ostatniej godziny.

## 3. Daj znać, że nie ma danych

**Gdy** przez 15 minut nie ma połączenia, **zrób:** powiadom. Bez danych nie dowiesz się o zagrożeniu.

```yaml
alias: Ostrzeżenia - brak danych
triggers:
  - trigger: state
    entity_id: binary_sensor.ostrzezenia_krakow_polaczenie
    to: "off"
    for: "00:15:00"
actions:
  - action: notify.notify
    data:
      title: Ostrzeżenia nie działają
      message: Od 15 minut nie ma danych. Sprawdź internet i alarm.gov.pl.
```

## 4. Mały kafelek na dashboard

Widać go zawsze. **Zielony:** brak ostrzeżeń. **Pomarańczowy, czerwony lub niebieski:** poziom, tytuł, obszar i do kiedy. Pokazuje też, gdy nie ma danych.

Na dashboardzie wybierz **Edytuj → Dodaj kartę → Ręcznie** i wklej:

```yaml
type: markdown
content: >-
  {% set s = 'sensor.ostrzezenia_krakow_aktywne_ostrzezenia' %}
  {% set typ = {'P1': 'error', 'P2': 'warning', 'P3': 'warning', 'P4': 'info'} %}
  {% if not has_value(s) %}

  <ha-alert alert-type="warning">Brak danych o ostrzeżeniach</ha-alert>

  {% elif states(s) | int == 0 %}

  <ha-alert alert-type="success">Brak ostrzeżeń</ha-alert>

  {% else %}{% for a in state_attr(s, 'alerts')[:3] %}

  <ha-alert alert-type="{{ typ.get(a.priority, 'error') }}" title="{{ a.priority }}: {{ a.headline | e }}">{{ a.area | truncate(80) | e }}{% if a.expires %}, do {{ as_local(as_datetime(a.expires)).strftime('%d.%m %H:%M') }}{% endif %}</ha-alert>

  {% endfor %}{% endif %}
```

## 5. Karta widoczna tylko podczas zagrożenia

Na dashboardzie dodaj kartę **Ręcznie** i wklej:

```yaml
type: markdown
content: >-
  {% for a in state_attr('sensor.ostrzezenia_krakow_aktywne_ostrzezenia', 'alerts') or [] %}

  ## {{ a.priority }}: {{ a.headline }}

  {{ a.instruction }}

  {% endfor %}
visibility:
  - condition: state
    entity: binary_sensor.ostrzezenia_krakow_pilne_ostrzezenie
    state: "on"
```

Na co dzień karty nie ma. Podczas ostrzeżenia pokazuje tytuł i instrukcję.

## 6. Ostrzeżenia dla domku tylko, gdy ktoś tam jest

**Gdy** w powiecie domku pojawi się P1 lub P2 **i jesteś na miejscu**, **zrób:** powiadom.

```yaml
alias: Ostrzeżenie - domek
triggers:
  - trigger: state
    entity_id: binary_sensor.ostrzezenia_powiat_tatrzanski_pilne_ostrzezenie
    to: "on"
conditions:
  - condition: state
    entity_id: person.jan
    state: Domek
actions:
  - action: notify.notify
    data:
      title: Ostrzeżenie dla domku
      message: >-
        {{ (state_attr('sensor.ostrzezenia_powiat_tatrzanski_aktywne_ostrzezenia', 'alerts') or [{'headline': 'sprawdź alarm.gov.pl'}])[0].headline }}
```

`Domek` to nazwa strefy z **Ustawienia → Obszary, etykiety i strefy**.

## 7. Przeczytaj rano, czy coś obowiązuje

**Gdy** jest 7:00, **zrób:** głośnik mówi, jaka jest sytuacja.

```yaml
alias: Ostrzeżenia - poranny komunikat
triggers:
  - trigger: time
    at: "07:00:00"
actions:
  - action: tts.speak
    target:
      entity_id: tts.piper
    data:
      media_player_entity_id: media_player.kuchnia
      message: >-
        {% set s = 'sensor.ostrzezenia_krakow_aktywne_ostrzezenia' %}
        {% if not has_value(s) %}Nie mam danych o ostrzeżeniach.
        {% elif states(s) | int == 0 %}Nie ma ostrzeżeń.
        {% else %}Obowiązuje: {{ state_attr(s, 'alerts') | map(attribute='headline') | join('. ') }}.{% endif %}
```

## 8. Zapytaj asystenta

**Gdy** powiesz „czy są ostrzeżenia”, **zrób:** odpowiedz. Działa w Asystencie Home Assistanta.

```yaml
alias: Ostrzeżenia - pytanie do asystenta
triggers:
  - trigger: conversation
    command:
      - czy są [jakieś] ostrzeżenia
actions:
  - set_conversation_response: >-
      {% set s = 'sensor.ostrzezenia_krakow_aktywne_ostrzezenia' %}
      {% if not has_value(s) %}Nie mam danych o ostrzeżeniach.
      {% elif states(s) | int == 0 %}Nie ma ostrzeżeń.
      {% else %}Obowiązuje: {{ state_attr(s, 'alerts') | map(attribute='headline') | join('. ') }}.{% endif %}
```

## 9. Wyłącz wentylację przy skażeniu powietrza

Czujnik nie mówi, **jakie** to zagrożenie. Do tego służy zdarzenie, które integracja wysyła przy każdej zmianie.

**Gdy** pojawi się zagrożenie chemiczne, radiacyjne albo smog, **zrób:** wyłącz wentylację.

```yaml
alias: Ostrzeżenie - wyłącz wentylację
triggers:
  - trigger: event
    event_type: alarm_gov_pl_alert
    event_data:
      monitored_teryt: "1261"
conditions:
  - "{{ not trigger.event.data.test and not trigger.event.data.exercise }}"
  - "{{ trigger.event.data.type in ['new', 'updated'] }}"
  - "{{ trigger.event.data.event_code in ['CBRNE-CHEM', 'CBRNE-RAD', 'ENV-POWIETRZE'] }}"
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.rekuperacja
```

`monitored_teryt` to kod Twojego obszaru. Znajdziesz go w atrybucie `teryt` encji „Połączenie”.

Nadawca nie zawsze poda dokładny rodzaj. Ostrzeżenie pogodowe może przyjść jako `OTHER-ALARM`, dlatego do rzeczy ważnych użyj poziomu, a nie rodzaju.

Inne kody: `MET-BURZA`, `MET-WIATR`, `MET-UPAL`, `HYD-POWODZ`, `FIRE-LAS`, `FIRE-BUDYNEK`, `HEALTH-EPID`, `INFRA-ENERGIA` (prąd), `INFRA-WODA` (wodociągi), `TRANSPORT-DROGA`, `SECURITY-TERROR`, `SECURITY-MIL`, `SECURITY-AIR`, `RESCUE-EWAK`, `OTHER-ALARM`.

## Na co uważać

- **„Niedostępny” to nie „bezpiecznie”.** Czujnik jest niedostępny, gdy nie ma danych. Nie rób z tego sygnału do odwołania alarmu.
- **Próby.** Czujniki i lista ostrzeżeń na próby nie reagują. Reaguje zdarzenie i encja „Zmiana ostrzeżenia”. Dlatego przykład 9 pomija `test` i `exercise`.
- **Kilka obszarów.** To samo ostrzeżenie przyjdzie jako osobne zdarzenie dla każdego z nich, dlatego przykład 9 podaje kod obszaru.
- **Zamki i bramy.** Automatyczne otwieranie jest ryzykowne, lepiej wysłać powiadomienie z pytaniem.

Wszystkie pola zdarzenia są w [README](../README.md#automatyzacja).
