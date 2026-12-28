# Pierwsze kroki

## 1. Dodaj telefon

Bez tego ostrzeżenia widać tylko w tym widoku.

1. Otwórz **Ustawienia → Telefony** i kliknij **+ Dodaj osobę**.
2. Wybierz z listy **Ostrzeżenia dla Polski – na telefon**.
3. Wskaż telefon i obszar („Zmiana ostrzeżenia”), potem zapisz.

Dla każdej osoby zrób osobną automatyzację. Wtedy każdy ma własne poziomy, obszary i głośność.

## 2. Wyślij próbę

W zakładce **Ustawienia**, pod listą, kliknij **Próba P2**. Na telefon powinno przyjść powiadomienie z dopiskiem TEST.

Potem kliknij **Próba P1**. Telefon powinien zadzwonić głośno. Sprawdź też próbę z wyciszonym telefonem: Samsung może wtedy nie zadzwonić, więc w ustawieniach powiadomienia włącz **Czytaj głośne na głos**. Czytanie działa mimo wyciszenia. Telefon czyta całą treść, domyślnie 3 razy, a „Potwierdzam” przerywa. Jeśli masz alarm w domu z włączonymi próbami, uruchomi się też syrena i światła. Uprzedź domowników.

## 3. Ustaw syrenę w telefonie (Android)

1. W **Ustawienia → Telefony** kliknij **Pobierz dźwięk** i przenieś plik do folderu `Notifications`.
2. Wyślij próbę P1, żeby telefon utworzył kanał powiadomień.
3. Aplikacja Home Assistant → **Ustawienia → Aplikacja towarzysząca → Kanały powiadomień → alarm_stream**.
4. Dotknij **Dźwięk** i wybierz syrenę.
5. Ustaw **głośność budzika**, bo to ona decyduje o głośności alarmu.

Na iPhonie P1 przychodzi jako powiadomienie krytyczne, z domyślnym dźwiękiem.

## 4. Dodaj alarm w domu

Syrena na głośnikach, światła w kolorze ostrzeżenia i plansza na ekranach. Otwórz **Ustawienia → Dom**, kliknij **+ Dodaj alarm** i wybierz **Ostrzeżenia dla Polski – alarm w domu**. Wystarczy jeden na dom.

Po zapisaniu zrób próbę P1 i **popatrz na żarówki**. Niektóre zgłaszają, że świecą, choć nie świecą.

## 5. Wybierz, co i jak czytać na głos

Otwórz **Ustawienia → Czytanie na głos**. To jedno ustawienie, wspólne dla telefonów i głośników.

- **Co czytać:** pełna treść słowo w słowo, skrócona, tytuł i obszar albo własna. Własną układasz ze słów i wstawek, np. **{tytuł}**. Pod spodem widać, jak zabrzmi i ile potrwa.
- **Zmierz tempo:** wybierz, kto czyta, a gdy głos skończy, dotknij **Skończył**. Zrób to dla telefonu i dla głośników. Wspólne tempo wyznacza najwolniejszy.
- **Posłuchaj 2 razy z przerwą:** sprawdź, czy czytania się nie nakładają.

Próba jest bez syreny i świateł. W prawdziwym alarmie przed każdym czytaniem jest 12 sekund sygnału.

## 6. Włącz planszę na tablecie

W **Ustawienia → Dom** zaznacz konto, na które zalogowany jest tablet. Potem kliknij **Pokaż próbną planszę**. Nie uruchamia syreny.

## 7. Dodaj kartę na dashboard

Na dowolnym dashboardzie wybierz **Edytuj → Dodaj kartę → Ostrzeżenia dla Polski**, zaznacz obszary i zapisz. Na tablecie na ścianie włącz **Nie otwieraj widoku Alerty po dotknięciu**.

Chcesz widzieć, co się dzieje w całym kraju? Karta **Ostrzeżenia dla Polski – mapa** to ta sama mapa co w tym widoku. Najlepiej dodać dla niej nową zakładkę typu **Panel (jedna karta)**.

Nazwę obszaru, np. na „Dom”, zmienisz w **Ustawienia → Urządzenia i usługi → Ostrzeżenia dla Polski** → urządzenie → ołówek.

# Co oznaczają poziomy

## P1, P2, P3 i P4

| Poziom | Znaczenie | Domyślnie |
| --- | --- | --- |
| **P1** | alarm | głośny telefon, alarm w domu |
| **P2** | ostrzeżenie | zwykłe powiadomienie |
| **P3** | uwaga | tylko ten widok |
| **P4** | informacja | tylko ten widok |

Poziomy zmienisz osobno dla każdego telefonu i dla domu.

## Co obejmuje wybrany obszar

Województwo, powiat i gmina to kolejne kroki jednego wyboru. Powstaje jeden obszar, nazwany tak jak ostatni wybór.

| Wybierasz | Dostajesz ostrzeżenia dla |
| --- | --- |
| gminy | tej gminy, jej powiatu, województwa i całej Polski |
| powiatu | powiatu i wszystkich jego gmin, województwa i całej Polski |
| województwa | województwa, wszystkich jego powiatów i gmin oraz całej Polski |
| całej Polski | wszystkie ostrzeżenia w kraju |

Przy samej gminie nie zobaczysz ostrzeżeń wydanych tylko dla sąsiedniej gminy. Jeśli nie masz powodu zawężać, wybierz powiat.

Masz Home Assistanta w dwóch miejscach? Jeśli oba wysyłają na ten sam telefon, to samo ostrzeżenie przyjdzie dwa razy. Włącz telefon tylko w jednym.

## Skąd są dane i jak szybko przychodzą

Z publicznego serwisu alarm.gov.pl. Integracja sprawdza go raz na minutę, więc powiadomienie przychodzi zwykle do około minuty po publikacji.

To uzupełnienie syren, Alertu RCB i aplikacji ALARM.SOIA, a nie ich zamiennik. Działa tylko, gdy działa internet, prąd, Home Assistant i serwer.

# Coś nie działa?

## Telefon milczy

- W **Ustawienia → Telefony** sprawdź, czy przy telefonie jest **włączone**.
- **Zmień ustawienia** → wybierz telefon → **Dodatkowo** → **Odbieraj próby**. Bez tego próba nie przyjdzie.
- W telefonie sprawdź, czy aplikacja Home Assistant może wysyłać powiadomienia. Integracja nie wie, że są zablokowane.

## Telefon tylko pika zamiast zadzwonić

Ustaw syrenę i głośność budzika według „Pierwsze kroki”, punkt 3. Sprawdź też, czy P1 jest wybrane w **Głośne poziomy**.

## Czytania nakładają się albo przerwa jest za długa

W **Ustawienia → Czytanie na głos** kliknij **Zmierz tempo**. Gdy głos skończy, dotknij **Skończył**. Potem sprawdź wynik przyciskiem **Posłuchaj 2 razy z przerwą**. Tempo i przerwę poprawisz też suwakami.

## Nie widać planszy

- Zaznacz konto, na które **naprawdę** zalogowane jest urządzenie. Kliknięcie jego nazwy w menu bocznym pokaże, które to konto.
- Home Assistant musi być otwarty na ekranie.
- Po instalacji i aktualizacji integracji odśwież stronę na tym urządzeniu.
- W alarmie w domu sprawdź **Ekrany → Plansza na cały ekran**.

## Nie ma karty na liście

Po instalacji lub aktualizacji odśwież stronę. W aplikacji na telefonie zamknij ją i otwórz ponownie.

## Żarówka gaśnie, nie pulsuje albo ma zły kolor

W alarmie w domu ustaw **Światła → Efekt** na **Pulsowanie**, a jeśli to nie pomoże, na **Świeci ciągle**. Lampy bez regulacji wybierz w **Zwykłe światła na przełącznikach**.

## Głośnik nie gra syreny

- Sprawdź, czy ten głośnik gra cokolwiek innego z Home Assistanta.
- Jeśli nie, głośnik zwykle nie widzi adresu Home Assistanta. Ustawisz go w **Ustawienia → System → Sieć**.

## Alarm nie milknie

Kliknij **Wycisz alarm** na zakładce Mapa albo na karcie z mapą (tam przycisk jest tylko podczas alarmu). Telefon milknie po **Potwierdzam** na tym telefonie, chyba że w jego ustawieniach pozwolisz wyciszać go z tego widoku.

## Przy obszarze jest „brak danych”

Nie wiadomo, czy jest zagrożenie. Sprawdź internet i alarm.gov.pl. Integracja próbuje dalej sama, co minutę.

## Nie widzę swojego miasta

Miasta na prawach powiatu, np. Kraków czy Gdynia, są na początku listy powiatów. Pozostałe znajdziesz jako gminy, po wybraniu powiatu.

## Zgłoś błąd

Napisz w [Issues na GitHubie](https://github.com/agrestbobo/ha-alarm-gov-pl/issues), co się stało i jaką masz wersję Home Assistanta. Nie wklejaj haseł ani tokenów.
