# O integracji {#about}
> co to jest, instalacja, aktualizacja

Ostrzeżenia z alarm.gov.pl w Home Assistancie: na telefonie, głośnikach, światłach, ekranach i mapie.

**To projekt prywatny i nieoficjalny.** Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Powstaje we współpracy z AI.

[Co nowego](https://github.com/agrestbobo/ha-alarm-gov-pl/releases) · [GitHub](https://github.com/agrestbobo/ha-alarm-gov-pl) · [Zgłoś błąd](https://github.com/agrestbobo/ha-alarm-gov-pl/issues)

## Instalacja na innym Home Assistancie {admin}

1. **Ustawienia → Marketplace**, wyszukaj „Ostrzeżenia dla Polski” i zainstaluj. W Home Assistancie starszym niż 2026.11 zrób to samo w HACS.
2. Uruchom ponownie Home Assistanta.
3. **Ustawienia → Urządzenia oraz usługi → Dodaj integrację → Ostrzeżenia dla Polski** i wybierz obszar.
4. Dalej prowadzą „Pierwsze kroki”.

Najstarszy obsługiwany Home Assistant to 2025.8. Jeśli oba domy wysyłają na ten sam telefon, to samo ostrzeżenie przyjdzie dwa razy.

## Aktualizacja {admin}

Zainstaluj nową wersję i uruchom ponownie Home Assistanta. Ustawienia zostają, a przed każdą nową wersją powstaje ich kopia. Na otwartych stronach, także na tabletach, pojawi się pasek „Jest nowa wersja” z numerami wersji. Kliknij na nim **Odśwież**. **Później** chowa go do następnego otwarcia strony.

Gdy w Ustawieniach pojawi się „Jest nowsza wersja schematów”, kliknij **Zaktualizuj schematy**. Wybrane przez Ciebie ustawienia zostaną. Przepadną tylko zmiany, które ktoś wpisał ręcznie w plik schematu.

Gdy pojawi się „Zmieniła się lista obszarów lub kanałów”, kliknij **Zaktualizuj listy**, żeby nowe kanały i obszary były do wyboru w schemacie radiowym. **Pomiń** chowa tę informację na Twoim koncie do następnej zmiany.

## Obszaru nie ma już w wykazie

Gminy i powiaty czasem się łączą, zwykle 1 stycznia. Integracja raz w tygodniu porównuje Twoje obszary i wiersze radiowe z wykazem alarm.gov.pl. Gdy któregoś zabraknie w dwóch sprawdzeniach z rzędu, napis zobaczą wszyscy, a administrator dostanie też jedno powiadomienie na telefon.

Do czasu zmiany przychodzą ostrzeżenia dla szerszego obszaru, np. całego powiatu zamiast gminy, więc nic nie przepada. W automatyzacji radiowej wiersz trzeba poprawić, bo tam szerszy obszar nie działa sam.

- **Zmień obszar:** wybierasz nowy z listy. Encje, historia i automatyzacje zostają te same.
- **Popraw wiersz:** otwiera automatyzację radiową, w której trzeba wybrać obszar od nowa.
- **Zmień nazwę:** gdy zmieniła się tylko nazwa albo rodzaj gminy. Ostrzeżenia przychodzą cały czas.

## Dodanie kolejnego obszaru {admin}

**Ustawienia → Integracja → Otwórz**, a tam dodaj następny wpis. Duże miasto to osobny powiat, więc razem z Poznaniem warto dodać też powiat poznański. Ostrzeżenie dla obu przyjdzie raz.

## Kto co widzi

- **Administrator** widzi wszystko, także zakładkę Ustawienia.
- **Zwykłe konto** widzi Mapę i Historię oraz ustawia swoją „Moją okolicę i podróże”.

## Co łączy się z internetem

Tylko alarm.gov.pl, raz na minutę. Serwer dostaje kod wybranego obszaru. Położenie telefonu zostaje w Home Assistancie.

# Pierwsze kroki {#start} {admin}
> telefon, próba, syrena, dom, tablet

## 1. Dodaj telefon

Bez tego ostrzeżenia widać tylko w tym widoku.

1. Otwórz **Ustawienia → Telefony** i kliknij **+ Dodaj telefon**.
2. Wpisz imię, wybierz telefon i dodaj obszar. Najprościej wybierz swoją gminę i zostaw włączone przełączniki.
3. Kliknij **Zapisz**.

Dla każdej osoby dodaj telefon osobno. Wtedy każdy ma własne poziomy, obszary i głośność.

## 2. Wyślij próbę

W zakładce **Ustawienia**, pod listą, kliknij **Próba P2**. Na telefon powinno przyjść powiadomienie z dopiskiem TEST.

Potem kliknij **Próba P1**. Telefon powinien zadzwonić głośno. Sprawdź też próbę z wyciszonym telefonem: Samsung może wtedy nie zadzwonić, ale na Androidzie czytanie działa mimo wyciszenia. Dlatego **Czytaj głośne na głos** (w **Więcej ustawień** przy telefonie) jest od razu włączone. Telefon czyta całą treść, domyślnie 3 razy, a „Potwierdzam” przerywa. Jeśli masz alarm w domu z włączonymi próbami, uruchomi się też syrena i światła. Uprzedź domowników.

## 3. Ustaw dźwięk alarmu w telefonie

Każda osoba robi to raz, na swoim telefonie. Opis jest w dziale **Powiadomienie i plansza**, w haśle „Ustaw dźwięk alarmu w telefonie”, a dźwięk i próba na zakładce [Mapa](#map), w **Moja okolica i podróże**. Ty masz je też w **Ustawienia → Telefony**.

## 4. Dodaj alarm w domu

Syrena na głośnikach, światła w kolorze ostrzeżenia i plansza na ekranach. Otwórz **Ustawienia → Dom**, kliknij **+ Dodaj alarm**, dodaj obszar i wybierz głośniki albo światła. Wystarczy jeden na dom.

Po zapisaniu zrób próbę P1 i **popatrz na żarówki**. Niektóre zgłaszają, że świecą, choć nie świecą.

## 5. Wybierz, co i jak czytać na głos

Otwórz **Ustawienia → Czytanie na głos**. To jedno ustawienie, wspólne dla telefonów i głośników.

- **Co czytać:** pełna treść słowo w słowo, skrócona, tytuł i obszar albo własna. Własną układasz ze słów i wstawek, np. **{tytuł}**. Pod spodem widać, jak zabrzmi i ile potrwa.
- **Zmierz tempo:** wybierz, kto czyta, a gdy głos skończy, dotknij **Skończył**. Zrób to dla telefonu i dla głośników. Wspólne tempo wyznacza najwolniejszy.
- **Posłuchaj 2 razy z przerwą:** sprawdź, czy czytania się nie nakładają.

Próba jest bez syreny i świateł. W prawdziwym alarmie przed każdym czytaniem jest 12 sekund sygnału.

## 6. Włącz planszę na tablecie

W [Ustawienia → Dom](#settings) zaznacz konto, na które zalogowany jest tablet. Potem kliknij **Pokaż próbną planszę**. Nie uruchamia syreny.

## 7. Dodaj kartę na dashboard

Na dowolnym dashboardzie wybierz **Edytuj → Dodaj kartę → Ostrzeżenia dla Polski**, zaznacz obszary i zapisz. Na tablecie na ścianie włącz **Nie otwieraj widoku Alerty po dotknięciu**.

Chcesz widzieć, co się dzieje w całym kraju? Karta **Ostrzeżenia dla Polski – mapa** to ta sama mapa co w tym widoku. Najlepiej dodać dla niej nową zakładkę typu **Panel (jedna karta)**.

Nazwę obszaru, np. na „Dom”, zmienisz w **Ustawienia → Urządzenia i usługi → Ostrzeżenia dla Polski** → urządzenie → ołówek.

# Co oznaczają poziomy {#levels}
> P1–P4, obszary, skąd są dane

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

# Mapa {#map}
> pasek, okolica, mapa, „Jestem bezpieczny”

## Pasek na górze

Mówi, czy coś obowiązuje w Twojej okolicy. „Brak aktualnych danych” nie znaczy, że jest spokojnie: nie wiadomo.

## Potwierdzam na moim telefonie

Pojawia się, gdy dzwoni Twój telefon. Ucisza wszystkie telefony zalogowane na Twoje konto. Dom i telefony innych osób dzwonią dalej.

:: Kto może: każde konto, tylko dla swoich telefonów
:: Kto zobaczy: wszyscy, w „Ostatnich potwierdzeniach”

## Wycisz alarm w domu

Ucisza głośniki i światła i zapisuje, kto potwierdził. Telefony dzwonią dalej, każdy potwierdza swój. Ostrzeżenie dalej widać na liście.

:: Kto może: konta wybrane przez administratora
:: Kto zobaczy: wszyscy, w „Ostatnich potwierdzeniach”
:: Cofnięcie: nie da się, ale nowe ostrzeżenie zadzwoni normalnie

## Inne obszary

Rozwija ostrzeżenia z obszarów, które dodano, ale nie należą do Twojej okolicy.

## Moja okolica i podróże

Przycisk pod paskiem. Każde konto ustawia swoje.

### Moja okolica

Które obszary są Twoje. Zależy od nich pasek nad mapą, liczba w menu i poranne podsumowanie. Zwykłych powiadomień na telefon to nie zmienia.

:: Kto zobaczy: tylko Ty

### Liczba przy nazwie „Alerty” w menu

Pokazuje, ile ostrzeżeń trwa w Twojej okolicy, w kolorze najwyższego. „Licz poziomy” wybiera, które się liczą.

:: Kto zobaczy: tylko Ty

### Ostrzeżenia tam, gdzie jesteś

Poza Twoją okolicą telefon dostaje ostrzeżenia dla powiatu, w którym akurat jesteś. **Czekaj w nowym powiecie** chroni przed powiadomieniami z każdego mijanego. P1 przychodzi zawsze od razu. **Powiadom też** wysyła je również wybranym domownikom.

Aplikacja na telefonie musi udostępniać lokalizację.

### Poranne podsumowanie

Jedno ciche powiadomienie o tym, co obowiązuje w Twojej okolicy. Gdy nic nie obowiązuje, nie przychodzi, chyba że włączysz **Wysyłaj także, gdy nic nie obowiązuje**.

### Dźwięk alarmu w telefonie

- **Pobierz dźwięk:** plik syreny na telefon z Androidem.
- **Instrukcja:** jak go ustawić i co włączyć na iPhonie.
- **Próba P1 na ten telefon:** dzwoni głośno, także na wyciszonym telefonie. Najpierw pyta o zgodę. Dom i telefony innych osób milczą.

Próba sprawdza dźwięk. Nie sprawdza czytania na głos ani tego, czy prawdziwe ostrzeżenia są dla tego telefonu włączone, to ustawia administrator.

:: Kto zobaczy: tylko ten telefon

### Wyślij próbę

Wysyła przykładowe powiadomienie na wybrany telefon, od razu.

:: Kto zobaczy: tylko ten telefon

## Na mapie

### Dotknięcie województwa i „Pokaż cały kraj”

Przybliża województwo i zostawia na listach tylko jego ostrzeżenia. „Pokaż cały kraj” wraca.

### Trwa teraz i okres

Przełącza mapę między tym, co obowiązuje, a wszystkim z ostatniego dnia, tygodnia lub miesiąca.

### Przyciski P1, P2, P3, P4

Włączają i wyłączają poziomy na mapie i listach. Powiadomień to nie zmienia.

### Dotknięcie ostrzeżenia i „Pokaż na mapie”

Rozwija pełną treść. Na mapie widać wtedy tylko obszar tego ostrzeżenia, w jego kolorze, a reszta kraju jest szara. **Wróć do trwających** nad mapą przywraca zwykły widok, a nowe ostrzeżenie robi to samo. Na komputerze wystarczy najechać na wpis myszą.

Obszar bywa podany z liczby, np. „33 powiaty w 5 województwach”. Tak jest, gdy opis nadawcy nie zgadza się z kodami ostrzeżenia, bo to kody decydują, kto je dostanie. Po rozwinięciu jest pełna lista i to, co wpisał nadawca.

### Kolory

Pełny kolor to powiat z ostrzeżeniem, a półprzezroczysty to jego województwo. Ćwiczenia nie barwią mapy.

## Pytanie „Czy wszyscy są bezpieczni?”

### Jestem bezpieczny i Jest bezpieczny

Zapisuje odpowiedź. „Jest bezpieczny” widzi ten, kto może odpowiedzieć także za kogoś innego.

:: Kto zobaczy: wszyscy, którzy biorą udział
:: Cofnięcie: nie da się

### Zakończ pytanie {admin}

Zamyka pytanie u wszystkich, nawet gdy ktoś nie odpowiedział. Ostrzeżenie trwa dalej.

# Historia {#history}
> filtry i pełna treść

## Filtry

Poziom, „Mój obszar”, zagrożenie, stan i okres. Wybór zostaje na tym urządzeniu.

## Szukaj

Szuka w tytułach i treści, np. „powódź”.

## Wyczyść filtry

Przywraca pełną listę. Niczego nie kasuje.

## Dotknięcie wpisu

Pokazuje pełną treść, czas obowiązywania i nadawcę. Bardzo starą treść serwer mógł już usunąć.

## Pokaż więcej

Dokłada następną porcję starszych wpisów.

## Jak daleko sięga

Domyślnie 30 dni i 50 wpisów na obszar. Administrator zmieni to w opcjach obszaru.

# Powiadomienie i plansza {#notice}
> co robią przyciski podczas alarmu

## Ustaw dźwięk alarmu w telefonie {#syrena}

**Android.** Dźwięk wybiera się raz, w telefonie:

1. Otwórz Alerty na tym telefonie: **Mapa → Moja okolica i podróże**. Kliknij **Pobierz dźwięk** i przenieś plik do folderu `Notifications`.
2. Kliknij **Próba P1 na ten telefon**, żeby telefon utworzył kanał powiadomień.
3. Aplikacja Home Assistant → **Ustawienia → Aplikacja towarzysząca → Kanały powiadomień → alarm_stream**.
4. Dotknij **Dźwięk** i wybierz syrenę.
5. Ustaw **głośność budzika**, bo to ona decyduje o głośności alarmu, i zrób próbę jeszcze raz.

Gdy administrator wybrał w ustawieniach Twojego telefonu głośność **Na maksimum**, kanał nazywa się **alarm_stream_max** i pojawia się po zwykłej próbie P1 z Ustawień.

**iPhone.** Najpierw w ustawieniach telefonu włącz **Ustawienia → Powiadomienia → Home Assistant → Alerty krytyczne**. Telefon może o nie sam nie zapytać, a bez nich wyciszony iPhone przy P1 tylko zawibruje. P1 dzwoni krótkim dźwiękiem, bez czytania na głos. Dłuższy dodasz w aplikacji na iPhonie, a administrator wpisze jego nazwę w ustawieniach powiadomienia, w polu **Dźwięk na iPhonie**. **Potwierdzam** zobaczysz po dłuższym przytrzymaniu powiadomienia, przypomina o tym napis pod tytułem.

## Potwierdzam na telefonie

Przerywa dzwonienie i czytanie na tym telefonie i ucisza alarm w domu. Pozostałe telefony dzwonią dalej, bo każda osoba potwierdza sama. W widoku zapisze się, kto i kiedy potwierdził.

:: Kto zobaczy: wszyscy, w „Ostatnich potwierdzeniach”

## Potwierdzam na planszy

Zamyka planszę na wszystkich ekranach i ucisza alarm w domu, tak samo jak „Wycisz alarm w domu”.

## Ukryj tylko tutaj

Zamyka planszę na tym jednym ekranie. Alarm i pozostałe ekrany działają dalej.

## Nie potwierdzam. Co się stanie?

Telefon zadzwoni ustawioną liczbę razy, domyślnie 3, i przestanie. Powiadomienie zostaje do końca ostrzeżenia.

# Ustawienia {#settings} {admin}
> telefony, dom, czytanie, bezpieczeństwo

## Próba P1 i Próba P2

Pod listą po lewej. Wysyłają próbne ostrzeżenie do wszystkich telefonów i alarmów w domu, które mają włączone próby.

**P1 włącza prawdziwe dzwonienie, a w domu syrenę i światła.** Najpierw pyta o zgodę. Uprzedź domowników.

:: Kto zobaczy: wszyscy z włączonymi próbami. Na radio próby nie idą
:: Cofnięcie: „Wycisz alarm w domu” i „Potwierdzam na moim telefonie” na Mapie

## Telefony {#settings.telefony}

### + Dodaj telefon

Imię, telefon, obszary, poziomy i głośność. Reszta jest w **Więcej ustawień**: odwołania, powtórzenia, czytanie na głos, ćwiczenia i próby. Zapisuje się jako zwykła automatyzacja Home Assistanta. „Potwierdzam” na jednym telefonie ucisza wszystkie telefony wybrane razem.

Listę telefonów otwiera **+ Wybierz**, a zamyka **Zwiń listę**. **✕** przy nazwie usuwa z wyboru.

### Przełącznik przy osobie

Wyłącza powiadomienia tej osoby. **Nie przyjdzie wtedy nawet P1**, dlatego pyta o potwierdzenie.

:: Cofnięcie: włącz ten sam przełącznik

### Zmiana i usunięcie

Kliknij nazwę, żeby rozwinąć ustawienia. Nic się nie zmienia, dopóki nie klikniesz **Zapisz**, a **Anuluj** zamyka bez zapisu. **Usuń** pyta drugi raz.

Dodatkowe akcje ustawisz w automatyzacji, odnośnik jest pod ustawieniami. Zapis na tej stronie ich nie rusza. Gdy ktoś zmienił automatyzację, zanim kliknąłeś Zapisz, strona niczego nie nadpisze.

„Zmieniona ręcznie, tej strona nie ustawia” stoi przy automatyzacji odłączonej od schematu. Działa dalej, a zmienisz ją przez **Otwórz automatyzację**. Podobnie ta ustawiona w pliku.

### Obszary i przełączniki {#areas}

Wybierasz tylko spośród obszarów dodanych w integracji. Innego najpierw tam dodaj: **inny, dodam go w integracji…** otwiera ją w nowej karcie. Kliknięcie obszaru rozwija jego przełączniki i **Usuń obszar**, który usuwa go tylko z tego ustawienia.

Ostrzeżenie jest wydawane dla gmin, powiatów, całego województwa albo całego kraju. Obszar dostaje te wydane dla niego, a przełączniki dokładają te wydane dla większych jednostek, w których leży. Można je włączać niezależnie, a na początku są włączone.

Ostatni przełącznik dokłada ostrzeżenia dla mniejszych miejsc w środku obszaru i na początku jest wyłączony: **części powiatu** to dowolna gmina, **części województwa** dowolny powiat lub gmina, a **części kraju** dowolne miejsce w Polsce. Włącz go np. na kanale radiowym całego województwa. Telefon i dom zareagują wtedy na odległe miejsca tak samo głośno jak na własne.

Całe województwo to jego kod albo wszystkie jego powiaty, a cały kraj to wszystkie 16 województw.

| Ostrzeżenie dla | Poznań | gmina Pcim | cała Polska |
| --- | --- | --- | --- |
| Poznania | tak | nie | z przełącznikiem „części kraju” |
| powiatu myślenickiego | nie | z przełącznikiem „powiatu…” | z przełącznikiem „części kraju” |
| całej Wielkopolski | z przełącznikiem „województwa…” | nie | z przełącznikiem „części kraju” |
| całego kraju | z przełącznikiem „całej Polski” | z przełącznikiem „całej Polski” | tak |

Kto dostał ostrzeżenie, dostanie też jego zmianę i odwołanie, nawet gdy po zmianie już go nie dotyczy.

### Przejdź na nowe zasady

Automatyzacje sprzed wersji 0.26 działają po staremu: obszar dostaje też ostrzeżenia dla mniejszych miejsc, które w nim leżą. Zostaną takie, dopóki nie klikniesz **Przejdź na nowe zasady** i nie zapiszesz. W radiu przechodzi od razu cała automatyzacja, a wszystkie jej obszary muszą być wcześniej w integracji. Gdy któregoś brakuje, **+ Dodaj obszar w integracji** otwiera ją w nowej karcie.

### Pobierz dźwięk, Instrukcja i Próba na moim telefonie

Plik syreny na telefon z Androidem i opis, jak go ustawić. „Próba na moim telefonie” wysyła głośną próbę tylko do Ciebie. To samo ma każde konto w **Mapa → Moja okolica i podróże**.

### Ostatnie potwierdzenia

Kto i kiedy kliknął „Potwierdzam” albo „Wycisz alarm w domu”, także przy próbach.

### Dodaj telefon, Mam własną automatyzację

Pojawiają się, gdy nikt nie dostaje powiadomień. „Mam własną automatyzację” tylko chowa przypomnienie na Twoim koncie. Wróci po „przypominaj znowu” w tym miejscu.

### Włącz i To celowe

Pojawiają się, gdy jakaś automatyzacja jest wyłączona. „Włącz” włącza wszystkie wymienione, a „To celowe” przestaje o nich przypominać na Twoim koncie. Wtedy przy automatyzacji jest „wyłączona celowo” i **przypominaj znowu**.

## Dom {#settings.dom}

### + Dodaj alarm

Syrena na głośnikach, światła, czytanie i plansza. Wystarczy jeden na dom. Głośniki, światła i ekrany są zwinięte, a pod nazwą widać, co wybrane. Obszary działają tak samo jak przy [telefonach](#settings.telefony).

„Tylko gdy” i dodatkowe akcje na początku i na końcu alarmu ustawisz w automatyzacji, odnośnik jest pod ustawieniami.

### Plansza na ekranach

Zaznaczone konto dostanie podczas alarmu planszę na cały ekran, wszędzie, gdzie jest zalogowane. Tablet na ścianie powinien mieć własne konto.

### Pokaż próbną planszę

Pokazuje ją na minutę na ekranach zaznaczonych kont. Bez syreny i świateł.

### Kto może wyciszyć alarm

Odznaczone konto nie ma przycisku „Wycisz alarm w domu”, np. konto dziecka. „Potwierdzam” w telefonie działa dalej. To ukrycie przycisku, a nie zabezpieczenie.

## Czytanie na głos {#settings.czytanie}

### Co czytać

Pełna treść, skrócona, tytuł i obszar albo własna. Dotyczy naraz telefonów i głośników. W telefonie z Androidem czytanie jest od razu włączone, wyłączysz je w ustawieniach powiadomienia. Na głośnikach działa po wybraniu głosu w „Alarm w domu”. Na ekranie zawsze jest pełna treść.

### Zmierz tempo i Skończył

Wybierz, kto czyta, i kliknij „Zmierz tempo”. Gdy głos skończy, od razu dotknij „Skończył”. Z tego integracja wie, po ilu sekundach zacząć powtórkę. Liczy się najwolniejszy głos.

:: Kto usłyszy: wybrany telefon lub głośnik, bez syreny

### Posłuchaj 2 razy z przerwą i Przerwij

Czyta dwa razy, żeby sprawdzić, czy powtórki się nie nakładają. „Przerwij” zatrzymuje.

### Tempo czytania i Przerwa po czytaniu

Ręczna poprawka. Większe tempo oznacza, że powtórka zacznie się wcześniej.

## Radio {#settings.meshcore}

### + Dodaj radio

Wysyła ostrzeżenia przez radio na wybrane kanały. Na publiczne zawsze po pytaniu na telefonie, na prywatne może od razu. Widać to tylko z integracją MeshCore albo Meshtastic.

Najpierw wybierasz telefony, które dostają pytanie, i potwierdzasz, że nikt inny nie nadaje na Twoich kanałach. Potem dodajesz wiersze w **Co na jaki kanał**. Pomocnik na pamięć wysłanych i lista kanałów węzła ustawiają się same. Przy kilku węzłach MeshCore strona zapyta, który nadaje. Kanał Meshtastic jest prywatny, gdy ma własny klucz, a na każdy inny schemat najpierw pyta.

Na jednym kanale publicznym powinna nadawać jedna osoba. Najpierw zapytaj na nim, czy ktoś już tego nie robi.

Kliknij nazwę automatyzacji, a w **Więcej ustawień** są między innymi dwa ustawienia radia. **Odstęp między wiadomościami** (zwykle 20 s) daje przekaźnikom czas na powtórzenie poprzedniej, inaczej obie się zagłuszą. **Powtórz raz, gdy nikt nie powtórzył** wysyła P1, P2 i odwołania drugi raz, gdy nie słychać żadnego przekaźnika. Wynik jest w powiadomieniu.

Z czatem „Mesh Radio Chat + Bot” ostrzeżenia czekają w jego kolejce. P1 i P2 stają nad rozmowami, P3 pod nimi, P4 na końcu, a kolejność zmienisz w czacie: **Ustawienia → Kolejka nadawania**. Odstępu pilnuje wtedy czat. Gdy czatu nie ma albo nie odpowiada, ostrzeżenia idą prosto przez integrację sieci.

:: Kto zobaczy: wszyscy na kanale
:: Cofnięcie: nadanej wiadomości nie da się odwołać

### Otwórz kolejkę i stan kolejki czatu

Wiersz na górze działu mówi, którędy idą ostrzeżenia. Zielona kropka: kolejka czatu połączona, a **Otwórz kolejkę** prowadzi do kolejności w czacie. Pomarańczowa: czat jest zainstalowany, ale nie odpowiada, więc ostrzeżenia nadają się same. Szara: nie ma czatu albo jego wersja nie ma jeszcze kolejki (sprzed 0.29). To nie jest błąd. Którędy poszło konkretne ostrzeżenie, widać w powiadomieniu o wyniku.

### Co na jaki kanał

Jeden wiersz to jedna reguła: ostrzeżenia dla obszaru, o wybranych poziomach, idą na podany kanał. Istniejący otwiera **Zmień**, nowy **+ Dodaj**.

- **Obszar:** z listy dodanych w integracji. Pod nim są przełączniki większych jednostek i części obszaru, takie same jak przy [telefonach](#settings.telefony). Dopóki radio działa po staremu, przełączników nie ma. Gdy wiersz ma obszar spoza integracji, wybierz w nim inny albo dodaj tamten przez **inny, dodam go w integracji…**.
- **Kanał:** lista kanałów z Twoich węzłów. Sieć wynika z kanału.
- **Wysyłanie:** „Zapytaj na telefonie” czeka na Twój przycisk. Druga możliwość wysyła P1 samo, gdy nie odpowiesz w ustawionym czasie. „Od razu” działa tylko na kanałach prywatnych.
- **Region:** jak daleko niesie się wiadomość w MeshCore. Jest jeden dla kanału, więc zmiana dotyczy wszystkich wierszy z tym kanałem. Ustaw taki, jakiego używają inni na tym kanale.
- **Usuń wiersz:** pyta drugi raz. Automatyzacja zostaje.

**Zapisz** zmienia tylko wiersze i regiony w automatyzacji. Do końca zapisu widać „Zapisuję w automatyzacji…”, a pozostałe wiersze czekają. Gdy ktoś zmienił automatyzację, zanim kliknąłeś Zapisz, strona niczego nie nadpisze i poprosi o ponowne otwarcie wiersza.

:: Kto zobaczy: tylko administrator
:: Cofnięcie: zmień wiersz jeszcze raz

## Czy jesteś bezpieczny? {#settings.domownicy}

### „Jestem bezpieczny”

Gdy ostrzeżenie dotyczy domu, każdy wybrany dostaje pytanie, a reszta widzi, kto odpowiedział. Wybierasz poziom, osoby i po ilu minutach przypomnieć. **Wyślij próbę** wysyła takie samo pytanie z dopiskiem TEST do wszystkich wybranych.

### Które osoby pokazywać

Odznaczona osoba znika z list i nic z tych funkcji nie dostaje. Jej ustawienia zostają. Zwykłych powiadomień z części Telefony to nie zmienia.

### Próba raz w miesiącu

W wybrany dzień jedna osoba dostaje pytanie, czy zacząć. Po zgodzie próba idzie na wybrane telefony, gdzie każdy klika „Dotarło”. Powiadomienie zmienia się wtedy na „Potwierdzone”, a w Ustawieniach widać, na kogo jeszcze czekamy. Wynik przychodzi, gdy potwierdzą wszyscy, najpóźniej po 30 minutach. Próba sprawdza też, czy głośniki i światła są dostępne, ale ich nie włącza.

**Zrób próbę teraz** robi to samo od razu.

## Integracja {#settings.integracja}

### Obszary i opcje: Otwórz

Przenosi do wpisów integracji. Pod kołem zębatym obszaru są: poziomy, rodzaje zagrożeń, ćwiczenia, długość historii, jak często sprawdzać i po ilu minutach uznać brak danych.

### Kolory poziomów i Przywróć domyślne

Zmieniają kolory w tym widoku, na kartach, w powiadomieniach i na światłach. „Przywróć domyślne” cofa wszystkie cztery.

:: Kto zobaczy: wszyscy

### Kopia ustawień: Przywróć

Wraca do ustawień sprzed aktualizacji. Obecne stają się kopią, więc można do nich wrócić. Automatyzacji telefonów i domu to nie zmienia.

### Stan integracji i Kopiuj

Kiedy ostatnio odpowiedział serwer, ile prób się nie udało i ile zajmuje integracja. „Kopiuj” przygotuje dane do zgłoszenia, bez nazw i położeń.

# Karty na dashboard {#cards}
> dwie karty i ich opcje

**Edytuj dashboard → Dodaj kartę** i wpisz „Ostrzeżenia”.

## Ostrzeżenia dla Polski

Lista obowiązujących ostrzeżeń dla wybranych obszarów.

- **Najwięcej ostrzeżeń naraz:** o pozostałych karta napisze, ile ich jest.
- **Pokaż instrukcję, co robić:** dokłada zalecenia nadawcy.
- **Ukryj, gdy nie ma ostrzeżeń:** przy braku danych karta i tak się pokaże.
- **Nie otwieraj widoku Alerty po dotknięciu:** na tablet na ścianie.

## Ostrzeżenia dla Polski – mapa

Ta sama mapa co w tym widoku. Najlepiej na osobnej zakładce typu **Panel (jedna karta)**. Cały kraj zobaczysz po dodaniu w integracji obszaru „cała Polska”.

**Pokazuj przyciski uciszania alarmu** dotyczy „Wycisz alarm w domu” (tylko konta, które mogą) i „Potwierdzam na moim telefonie”. Widać je tylko podczas alarmu.

## Zmiana nazwy obszaru

Np. na „Dom”: **Ustawienia → Urządzenia oraz usługi → Ostrzeżenia dla Polski** → urządzenie → ołówek.

# Coś nie działa? {#trouble}
> najczęstsze kłopoty

## Telefon milczy

- W telefonie sprawdź, czy aplikacja Home Assistant może wysyłać powiadomienia. Integracja nie wie, że są zablokowane.
- Zrób próbę: **Mapa → Moja okolica i podróże → Próba P1 na ten telefon**. Gdy nie przychodzi, poproś administratora o sprawdzenie telefonu.
- Gdy próba przychodzi, a prawdziwe ostrzeżenia nie, administrator sprawdzi w **Ustawienia → Telefony**, czy Twój telefon jest **włączony**, i po kliknięciu jego nazwy, jakie ma poziomy i obszary.
- Zwykłe **Próba P1** i **Próba P2** przychodzą tylko na telefony, które mają w tych ustawieniach włączone **Odbieraj próby**.

## Telefon tylko pika zamiast zadzwonić

Ustaw syrenę i głośność budzika według hasła „Ustaw dźwięk alarmu w telefonie” w dziale **Powiadomienie i plansza**. Gdy to nie pomoże, administrator sprawdzi, czy P1 jest wybrane w **Głośne poziomy**.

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

Dom: kliknij **Wycisz alarm w domu** na zakładce Mapa albo na karcie z mapą (tam przycisk jest tylko podczas alarmu). Telefon: **Potwierdzam** w powiadomieniu albo **Potwierdzam na moim telefonie** w widoku Alerty.

## Przy obszarze jest „brak danych”

Nie wiadomo, czy jest zagrożenie. Sprawdź internet i alarm.gov.pl. Integracja próbuje dalej sama, co minutę.

## Nie widzę swojego miasta

Miasta na prawach powiatu, np. Kraków czy Gdynia, są na początku listy powiatów. Pozostałe znajdziesz jako gminy, po wybraniu powiatu.

## Jak zgłosić błąd

Napisz w [Issues na GitHubie](https://github.com/agrestbobo/ha-alarm-gov-pl/issues), co się stało i jaką masz wersję Home Assistanta. Administrator może dołączyć dane z **Ustawienia → Integracja → Kopiuj**, są bez nazw i położeń. Nie wklejaj haseł ani tokenów.
