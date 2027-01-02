# Ostrzeżenia dla Polski (nieoficjalne) – integracja Home Assistant

**Ostrzeżenia z [alarm.gov.pl](https://alarm.gov.pl) w Home Assistancie: na telefonie, głośnikach, światłach i mapie z dokładnością do powiatu.** Dla wybranej gminy, powiatu, województwa albo całego kraju.

Strona autora z opisami i zrzutami: [sq3i.pl/projekty](https://sq3i.pl/projekty/).

> **To projekt prywatny, niezwiązany z MSWiA, RCB ani PSP.**
> Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Działa tylko, gdy działa internet, prąd, Home Assistant i serwer alarm.gov.pl. Nie opieraj na niej bezpieczeństwa swojego ani innych.

**Wersja testowa.** Portal alarm.gov.pl działa od grudnia 2026 i jego API może się zmieniać. Uwagi i błędy: [Issues](https://github.com/agrestbobo/ha-alarm-gov-pl/issues).

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/mapa.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/mapa.png" width="800" alt="Mapa Polski z ostrzeżeniami i lista obok"></a>

*Wszystkie obrazki w tym opisie są na przykładowych danych. Powiadomienia na telefonie to podgląd, na Twoim mogą wyglądać trochę inaczej. Kliknij, żeby powiększyć.*

## Najciekawsze

- 🗺️ **Mapa Polski**, na której świecą powiaty z ostrzeżeniem.
- 📱 **P1 dzwoni jak budzik**, domyślnie 3 razy, a na Androidzie czyta też całą treść, nawet na wyciszonym telefonie. „Potwierdzam” przerywa.
- 🔊 **Syrena na głośnikach** i światła w kolorze ostrzeżenia.
- 🖥️ **Plansza na cały ekran**, np. na tablecie w kuchni.
- 🚗 **W podróży** telefon ostrzega o powiecie, w którym jesteś.
- ✅ **„Jestem bezpieczny”:** widać, kto z domowników odpowiedział.
- 🧪 **Wszystko wypróbujesz** bez czekania na alarm.

## Co potrafi

- **Ostrzeżenia dla Twojej okolicy:** gmina, powiat, województwo lub cały kraj, tyle obszarów, ile chcesz.
- **Widok „Alerty”** w menu bocznym: mapa kraju, ustawienia, historia z filtrami i [pomoc](#pomoc).
- **Powiadomienia na telefon**, osobne dla każdej osoby. Alarm P1 dzwoni jak budzik i powtarza się domyślnie 3 razy (najwyżej 6). Na Androidzie czyta też treść na głos. „Potwierdzam” przerywa od razu.
- **Alarm w domu:** syrena i komunikat głosowy na głośnikach, światła w kolorze ostrzeżenia.
- **Karta na dashboard**, dodawana z listy, bez kodu.
- **Mapa Polski na całą zakładkę**, z trwającymi ostrzeżeniami i historią z całego kraju.
- **Plansza na cały ekran** na tablecie, komputerze lub telewizorze z otwartym Home Assistantem oraz na ekranach Google Cast.
- **Odwołania:** gdy ostrzeżenie zostanie odwołane, alarm milknie i dostajesz informację. Ostrzeżenie, które kończy się o podanej godzinie, znika bez powiadomienia. Jeśli na tym terenie trwa inne pilne ostrzeżenie, mówi o tym już tytuł.
- **Próby:** każdy element sprawdzisz bez czekania na prawdziwy alarm.
- **Własne automatyzacje:** rolety, radio, komunikator, sieć LoRa i co tylko wymyślisz.

Nic poza integracją nie jest potrzebne: żadnych kart ani dodatków. Do alarm.gov.pl nie potrzeba konta ani klucza. Wszystko ustawiasz z list i suwaków.

### Poziomy

| Poziom | Znaczenie | Domyślnie |
| --- | --- | --- |
| 🔴 P1 | alarm | głośny telefon, alarm w domu, widok |
| 🟠 P2 | ostrzeżenie | zwykłe powiadomienie, widok |
| 🟡 P3 | uwaga | tylko widok |
| 🔵 P4 | informacja | tylko widok |

## Jak to działa

1. Raz na minutę integracja pobiera listę obowiązujących ostrzeżeń i wybiera te dla Twoich obszarów.
2. Nowe, zmienione lub odwołane ostrzeżenie zgłasza raz jako zdarzenie w Home Assistancie. Gdy ostrzeżenie zniknie z listy przed czasem, integracja pyta serwer o jego stan. Odwołanie zgłasza od razu, a gdy serwer nie zna już tego ostrzeżenia, dopiero po 10 minutach. Brak połączenia nigdy nie oznacza odwołania. Ostrzeżenie, które skończyło się o podanej godzinie, znika bez powiadomienia.
3. Na zdarzenie reagują automatyzacje z gotowych schematów: **telefon** (jedna na osobę) i **alarm w domu** (jedna na dom). Możesz mieć obie, jedną albo żadną.
4. „Potwierdzam” zatrzymuje alarm i zapisuje, kto i kiedy je kliknął.

Od publikacji do powiadomienia mija więc do około minuty. To uzupełnienie syren i Alertu RCB, nie ich zamiennik.

## Instalacja

### Pobranie: Home Assistant 2026.11 lub nowszy

1. **Ustawienia → Marketplace**, wyszukaj „Ostrzeżenia dla Polski” i zainstaluj. Konto GitHub nie jest potrzebne.
2. Jeśli Home Assistant poprosi o ponowne uruchomienie, zrób to.

Integracja jest w katalogu od 29 grudnia 2026. Jeśli jeszcze jej nie widzisz, wybierz **Dodaj z linku** i wklej `https://github.com/agrestbobo/ha-alarm-gov-pl`. Tylko wtedy Home Assistant poprosi o połączenie z darmowym kontem GitHub: pokaże kod, który wpisujesz na stronie GitHuba. Hasła do GitHuba nie podajesz w Home Assistancie.

### Pobranie: starszy Home Assistant (od 2025.8), przez HACS

1. W **HACS** wyszukaj „Ostrzeżenia dla Polski” i pobierz. Jeśli jeszcze jej nie ma, wybierz **⋮ → Niestandardowe repozytoria** (Custom repositories), wklej `https://github.com/agrestbobo/ha-alarm-gov-pl`, typ: integracja.
2. Uruchom ponownie Home Assistanta.

### Pierwsze ustawienia

1. **Ustawienia → Urządzenia i usługi → Dodaj integrację → Ostrzeżenia dla Polski**.
2. Wybierz województwo, powiat i ewentualnie gminę ([co obejmuje wybrany obszar](#co-obejmuje-wybrany-obszar)). Kolejny obszar dodajesz tak samo. Duże miasto to osobny powiat, więc jeśli chcesz też ostrzeżenia z okolicy, dodaj oba, np. Poznań i powiat poznański. Ostrzeżenie dla obu przyjdzie raz.
3. Zgódź się na dodanie widoku „Alerty” do menu bocznego.
4. **Dodaj telefon.** Bez tego ostrzeżenia widać tylko w widoku Alerty. Kliknij tam „Dodaj telefon”, wybierz telefon i obszar, zapisz. Najprościej wybierz swoją gminę i zostaw włączone przełączniki.
5. Kliknij **Próba P2** i sprawdź, czy telefon się odezwał. [Więcej o powiadomieniach](#powiadomienia-na-telefon)

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/dodawanie-obszaru.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/dodawanie-obszaru.png" width="420" alt="Wybór powiatu przy dodawaniu obszaru"></a>

Wymaga Home Assistanta 2025.8 lub nowszego. Do serwera trafia tylko kod TERYT wybranego obszaru (przy konfiguracji i pobieraniu historii).

**Aktualizacja:** po nowej wersji uruchom ponownie Home Assistanta. Na otwartych stronach, także na tabletach, pojawi się pasek „Jest nowa wersja” z numerami wersji i przyciskami **Odśwież** i **Później**. Nic nie odświeża się samo. Jeśli widok Alerty pokaże „Jest nowsza wersja schematów”, kliknij **Zaktualizuj schematy**. Twoje ustawienia zostają.

### Wersje próbne

Nowe funkcje wychodzą najpierw jako wersje próbne, z literą „b” w numerze, na przykład 0.30.0b1. Kto ich nie wybierze, dostaje tylko pełne wydania.

- **Zainstaluj jedną:** zrób kopię zapasową, otwórz „Ostrzeżenia dla Polski” w Marketplace i wybierz **⋮ → Zainstaluj inną wersję** (Install another version). W HACS jest to **⋮ → Pobierz ponownie** (Redownload), a potem wybór innej wersji. Uruchom ponownie Home Assistanta.
- **Dostawaj powiadomienia o następnych:** włącz przełącznik **Pre-release** na liście encji. Na początku encja jest wyłączona, więc najpierw pokaż wyłączone w filtrach, włącz ją w jej ustawieniach i po chwili włącz sam przełącznik.
- **Wróć do pełnej wersji:** wyłącz przełącznik i tą samą drogą zainstaluj ostatnie pełne wydanie. Gdy wyjdzie pełna wersja o tym samym numerze, zainstaluje się jak zwykła aktualizacja.

Błędy zgłaszaj w [Issues](https://github.com/agrestbobo/ha-alarm-gov-pl/issues): podaj numer wersji i co się stało.

### Co obejmuje wybrany obszar

Województwo, powiat i gmina to kolejne kroki jednego wyboru. Powstaje jeden obszar, nazwany tak jak ostatni wybór.

Na mapie, w historii, na kartach i w encjach:

| Wybierasz | Widzisz ostrzeżenia dla |
| --- | --- |
| gminy | tej gminy, jej powiatu, województwa i całej Polski |
| powiatu | powiatu i wszystkich jego gmin, województwa i całej Polski |
| województwa | województwa, wszystkich jego powiatów i gmin oraz całej Polski |
| całej Polski | wszystkie ostrzeżenia w kraju |

Przy samej gminie nie zobaczysz ostrzeżeń wydanych tylko dla sąsiedniej gminy.

**Telefon, alarm w domu i radio** są dokładniejsze, żeby nie budzić bez potrzeby. Obszar dostaje ostrzeżenia wydane dla niego, a te dla większych jednostek włączasz przełącznikami „Także ostrzeżenia dla”: powiatu, województwa, całej Polski. Na początku są włączone. Ostatni przełącznik, „części powiatu”, „części województwa” albo „części kraju”, dokłada ostrzeżenia dla mniejszych miejsc w środku i na początku jest wyłączony. Bez niego „cała Polska” to tylko te wydane dla całego kraju.

| Ostrzeżenie dla | Poznań | gmina Pcim | cała Polska |
| --- | --- | --- | --- |
| Poznania | tak | nie | z przełącznikiem „części kraju” |
| powiatu myślenickiego | nie | z przełącznikiem „powiatu…” | z przełącznikiem „części kraju” |
| całej Wielkopolski | z przełącznikiem „województwa…” | nie | z przełącznikiem „części kraju” |
| całego kraju | z przełącznikiem „całej Polski” | z przełącznikiem „całej Polski” | tak |

Całe województwo to jego kod albo wszystkie jego powiaty. Kto dostał ostrzeżenie, dostanie też jego zmianę i odwołanie. Automatyzacje sprzed wersji 0.26 działają po staremu, dopóki nie klikniesz w nich **Przejdź na nowe zasady**.

Masz Home Assistanta w dwóch miejscach? Jeśli oba wysyłają na ten sam telefon, to samo ostrzeżenie przyjdzie dwa razy. Włącz telefon tylko w jednym.

## Encje

| Encja | Co pokazuje |
| --- | --- |
| Aktywne ostrzeżenia | liczba obowiązujących, w atrybucie `alerts` ich treść |
| Najwyższy poziom | brak, P1, P2, P3, P4 |
| Pilne ostrzeżenie | włączone, gdy obowiązuje P1 lub P2 |
| Ostatni komunikat | nagłówek i pełna treść ostatniej zmiany |
| Zmiana ostrzeżenia | encja zdarzeń: nowe, zmienione, odwołane, koniec zagrożenia |
| Historia | liczba komunikatów, w atrybucie `history` ich lista ze stanem: trwa, odwołane, zastąpione nowszym, zakończone |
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

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/ustawienia.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/ustawienia.png" width="600" alt="Zakładka Ustawienia: telefony, alarm w domu, MeshCore, domownicy"></a>

Integracja sama dodaje go do menu bocznego. Pyta o to przy pierwszym obszarze, później zmienisz to w opcjach obszaru („Widok Alerty w menu bocznym”).

Zakładka **Mapa** otwiera się pierwsza. Na górze od razu widać, czy coś dotyczy [Twojej okolicy](#moja-okolica-i-podróże), a **Wycisz alarm w domu** pojawia się podczas alarmu lub ostrzeżenia. Gdy dzwoni Twój telefon, jest też **Potwierdzam na moim telefonie**, który ucisza tylko telefony Twojego konta. Niżej jest ta sama [mapa](#mapa-na-całą-zakładkę), którą można wstawić na dashboard.

Zakładka **Historia:** cała, z filtrami: poziom, obszar, rodzaj zagrożenia, stan, okres i szukanie. Dotknięcie wpisu pokazuje pełną treść.

Zakładka **Ustawienia** (tylko dla administratora):

Po lewej jest lista, po prawej wybrana sekcja, a na telefonie sekcja rozwija się pod nazwą. Krótki opis pod nazwą i kropka mówią, czy wszystko działa.

- **Telefony:** kto, o jakich obszarach i poziomach dostaje ostrzeżenia i jak głośno. Wszystko ustawiasz na tej stronie, a zapisuje się jako zwykła automatyzacja, z przełącznikiem przy każdej (wyłączenie pyta o potwierdzenie), dźwięk syreny do pobrania i ostatnie potwierdzenia.
- **Dom:** alarm w domu (wyłączony w trakcie dokończy się normalnie), konta z [planszą](#plansza-na-ekranach) i **Kto może wyciszyć alarm:** domyślnie każde konto ma na Mapie przycisk **Wycisz alarm w domu** (na [karcie z mapą](#mapa-na-całą-zakładkę) tylko podczas alarmu w domu), a tu możesz go komuś zabrać, np. na koncie dziecka. To tylko ukrycie przycisku, nie dotyczy „Potwierdzam” w telefonie ani własnych automatyzacji.
- **Czytanie na głos:** [co czytać, tempo i przerwa](#czytanie-na-głos), wspólne dla telefonów i głośników.
- **Radio:** [ostrzeżenia na kanały radiowe](#kanały-meshcore). Widać ją tylko z integracją MeshCore albo Meshtastic.
- **Czy jesteś bezpieczny?** [pytanie do domowników i próba raz w miesiącu](#czy-jesteś-bezpieczny).
- **Obszar, którego nie ma już w wykazie:** gminy i powiaty czasem się łączą albo zmieniają nazwę, zwykle 1 stycznia. Integracja sprawdza to raz w tygodniu. Napis widzą wszyscy, administrator dostaje też powiadomienie i wybiera nowy obszar z listy, a do tego czasu przychodzą ostrzeżenia dla szerszego obszaru, np. całego powiatu.
- **Integracja:** obszary i opcje, kolory poziomów (wspólne dla widoku, powiadomień i świateł, światła mogą mieć własne), kopia ustawień (przed każdą nową wersją integracja sama zachowuje opcje obszarów, kolory, wybrane konta, czytanie na głos, „Moją okolicę i podróże” i „Czy jesteś bezpieczny?”, dwie ostatnie przywrócisz przyciskiem) i stan integracji z przyciskiem **Kopiuj** do zgłoszeń, bez nazw i położeń.

Pod listą są zawsze **Próba P1** i **Próba P2**.

### Moja okolica i podróże

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/podroze.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/podroze.png" width="600" alt="Moja okolica, ostrzeżenia w podróży i poranne podsumowanie"></a>

Przycisk pod paskiem na Mapie. Każde konto ustawia swoje, administrator także innym domownikom.

- **Moja okolica:** które obszary są Twoje. Bez wyboru wszystkie dodane poza „cała Polska”. Od niej zależy pasek nad mapą, liczba w menu i podsumowanie. Zwykłych powiadomień na telefon nie zmienia, te ustawiasz w automatyzacji.
- **Liczba w menu:** przy nazwie „Alerty” widać, ile ostrzeżeń trwa w Twojej okolicy, w kolorze najwyższego poziomu. Wybierasz poziomy albo wyłączasz.
- **Ostrzeżenia tam, gdzie jesteś:** poza Twoją okolicą telefon dostaje ostrzeżenia dla powiatu, w którym akurat jest. W nowym powiecie czeka od 0 do 30 minut (na start 10), żeby nie zgłaszać każdego mijanego. P1 przychodzi zawsze od razu. Możesz powiadamiać też innych domowników. Po instalacji wyłączone.
- **Poranne podsumowanie:** jedno ciche powiadomienie o tym, co obowiązuje w Twojej okolicy. Godzina, dni tygodnia i poziomy do wyboru. Gdy nic nie obowiązuje, nie przychodzi, chyba że to włączysz. Po instalacji wyłączone.

Dwie ostatnie funkcje działają dla osób z Home Assistanta (Ustawienia → Osoby) z przypisanym telefonem (przy kilku telefonach wybierasz właściwy), a ostrzeżenia w podróży wymagają udostępniania lokalizacji w aplikacji. Powiat integracja ustala sama, z granic zapisanych w paczce, więc położenie nie opuszcza Home Assistanta.

### Czy jesteś bezpieczny?

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/bezpieczni.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/bezpieczni.png" width="600" alt="Czy wszyscy są bezpieczni: kto już odpowiedział"></a>

W **Ustawienia → Czy jesteś bezpieczny?**, tylko dla administratora. Po instalacji obie funkcje są wyłączone.

- **„Jestem bezpieczny”:** gdy ostrzeżenie dotyczy domu (powiatu z położenia ustawionego w Home Assistancie), każda wybrana osoba dostaje pytanie z przyciskiem, a reszta widzi, kto już odpowiedział. Osoba z włączonymi ostrzeżeniami w podróży dostaje je też, gdy ostrzeżenie dotyczy miejsca, w którym jest. Działa od P1 albo od P2. Kto nie odpowie, dostaje jedno przypomnienie, na start po 5 minutach. Odpowiedzieć można też w widoku Alerty. Gdy odpowiedzą wszyscy, okienko znika po 5 minutach, a gdy kogoś brakuje, zostaje najwyżej 12 godzin albo do odwołania. Zmienione ostrzeżenie nie pyta od nowa, chyba że wzrośnie jego poziom. Próba działa tak samo, ma tylko w tytule „TEST”. Pytanie przychodzi tylko o obszarach, które obserwujesz.
- **Które osoby pokazywać:** osoby, których tu nie potrzebujesz (np. konto tabletu albo kopie z drugiego Home Assistanta), znikają z list i nic z tych funkcji nie dostają. Ich ustawienia zostają.
- **Próba raz w miesiącu:** w wybrany dzień, na start w pierwszą sobotę o 12:00, jedna osoba dostaje pytanie, czy zacząć. Po zgodzie próba idzie na wybrane telefony i czeka na potwierdzenia, najwyżej 30 minut. W Ustawieniach widać na bieżąco, kto już potwierdził. Integracja sprawdza też, czy głośniki i światła z „Alarmu w domu” są dostępne i czy są dane z alarm.gov.pl. Syreny ani świateł nie włącza. Wynik dostaje tylko ta sama osoba.

### Pomoc

Przycisk **? Pomoc** w prawym górnym rogu widoku. Działa bez internetu i zawsze pasuje do zainstalowanej wersji. Otwiera się na dziale zakładki, w której jesteś, i ma wyszukiwarkę. W Ustawieniach **?** przy dziale pokazuje sam jego opis w okienku.

- **Każdy przycisk i ustawienie** z zakładek Mapa, Historia i Ustawienia: co robi, kto zobaczy skutek i jak to cofnąć.
- **O integracji, Pierwsze kroki, Co oznaczają poziomy, Karty na dashboard, Coś nie działa?**
- **Przykłady automatyzacji** (tylko dla administratora): wybierasz obszar z listy całego kraju z wyszukiwaniem, a kod od razu ma **właściwe encje**. Pod nim widać, co jeszcze zamienić na swoje, np. rolety. Potem **Kopiuj** i wklejasz w edytorze automatyzacji. Te same przykłady są w [docs/automatyzacje.md](docs/automatyzacje.md).

Zwykłe konto nie widzi opisów rzeczy, do których nie ma dostępu.

### Karta na dashboard

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/karta.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/karta.png" width="420" alt="Karta Alerty z dwoma ostrzeżeniami"></a>

**Edytuj dashboard → Dodaj kartę → Ostrzeżenia dla Polski.** Bez kodu, wszystko z list:

- podczas startu pokazuje „Trwa uruchamianie Home Assistant”, a gdy integracja się nie wczyta, mówi o tym wprost (przy dashboardach w plikach YAML dodaj zasób `/alarm_gov_pl_karta/karta.js`, typ `module`),
- nagłówek „Alerty” z liczbą trwających ostrzeżeń w kolorze najwyższego poziomu (da się wyłączyć),
- jeden lub kilka obszarów, razem bez powtórzeń,
- poziomy i liczba ostrzeżeń naraz, opcjonalnie z instrukcją, co robić,
- ukrywanie, gdy nie ma ostrzeżeń; przy braku danych karta i tak się pokaże,
- dotknięcie otwiera widok Alerty, na tablecie na ścianie włącz **Nie otwieraj widoku Alerty po dotknięciu**.

Kolory są te same co w widoku Alerty. Nazwy obszarów pochodzą z urządzeń integracji, więc zmienisz je w ustawieniach urządzenia, np. na „Dom”. Jeśli karty nie ma na liście, odśwież stronę.

### Mapa na całą zakładkę

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/wojewodztwo.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/wojewodztwo.png" width="600" alt="Jedno województwo w przybliżeniu, z powiatami"></a>

Dla ciekawych, co się gdzie dzieje. Karta **Ostrzeżenia dla Polski – mapa** pokazuje, które powiaty obejmują ostrzeżenia, listę trwających i historię.

1. Dodaj w integracji obszar **cała Polska**. Bez niego zobaczysz tylko swoje obszary.
2. **Edytuj dashboard → + (nowa zakładka) → Typ widoku: Panel (jedna karta).**
3. Dodaj kartę **Ostrzeżenia dla Polski – mapa**.

- **Powiat** z ostrzeżeniem ma pełny kolor, a jego województwo ten sam kolor półprzezroczysty, według najwyższego poziomu. Ostrzeżenie dla całego województwa barwi je w całości. Miasta na prawach powiatu mają też kropkę, bo na mapie kraju są bardzo małe.
- Dotknięcie województwa przybliża je i zostawia na listach tylko jego ostrzeżenia, dotknięcie ostrzeżenia rozwija pełną treść i pokazuje na mapie tylko jego obszar, w jego kolorze. **Wróć do trwających** przywraca zwykły widok. Na komputerze wystarczy najechać myszą, a najechanie na zaznaczony powiat podświetla na liście jego ostrzeżenia.
- Mapę przełączysz między „Trwa teraz” i całym okresem. Historia: 1, 7 lub 30 dni.
- Poziomy włączasz i wyłączasz przyciskami na górze.
- Ćwiczenia są podpisane i nie barwią mapy.
- Gdy w domu trwa alarm, na górze pojawia się duży przycisk **Wycisz alarm w domu**: przy działającej automatyzacji „Alarm w domu” albo niepotwierdzonej planszy. Widzą go tylko konta wybrane w Alerty → Ustawienia → **Kto może wyciszyć alarm**, a w ustawieniach karty możesz go wyłączyć.
- Poza tym karta jest tylko do oglądania, nie włącza powiadomień ani alarmu.

Historia sięga tak daleko, jak ustawisz w opcjach obszaru „cała Polska”. Granice powiatów i województw: [Państwowy Rejestr Granic](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic) (GUGiK), w wersji z [polska-geojson](https://github.com/ppatrzyk/polska-geojson) (MIT), uproszczone skryptem `tools/granice.py`.

Wolisz własny dashboard? [dashboard/alerty.yaml](dashboard/alerty.yaml) to podobna zakładka z samych wbudowanych kart, sama znajduje dodane obszary.

## Powiadomienia na telefon

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-p1.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-p1.png" width="250" alt="Powiadomienie P1 i pytanie, czy jesteś bezpieczny"></a> <a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-p2.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-p2.png" width="250" alt="Powiadomienie P2 i odwołanie"></a>

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Ftelefon.yaml)

W widoku Alerty → **Ustawienia → Telefony** kliknij **+ Dodaj telefon**. Wszystko wybierasz z list i suwaków: telefony, obszary, poziomy, głośne poziomy, liczbę powtórzeń, czytanie na głos. Dodatkowe akcje ustawisz w automatyzacji, odnośnik jest pod ustawieniami. Dla każdej osoby dodaj telefon osobno.

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-telefon.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-telefon.png" width="420" alt="Ustawienia powiadomień na telefon"></a>

Przycisk **„Potwierdzam”** przerywa dzwonienie, zmienia powiadomienie w „Potwierdzono o…” i zapisuje w widoku, kto przeczytał ostrzeżenie. Na Androidzie powiadomienie samo znika o godzinie końca ostrzeżenia. Gdy zmieni się poziom, tytuł to mówi, np. „P2 (było P1)”. Kto dostał ostrzeżenie, dostaje też wiadomość o obniżeniu i odwołaniu, nawet gdy niższego poziomu nie ma wybranego. Możesz też wywołać akcję `alarm_gov_pl.potwierdz` z własnej automatyzacji.

### Ile razy ma dzwonić

W ustawieniach telefonu, w **Więcej ustawień**: **Powtórz głośne najwyżej** (0–5 razy, domyślnie 2, czyli razem trzy razy). Bez czytania na głos o przerwie decyduje **Powtarzaj co** (10–120 s).

W telefonie z Androidem czytanie jest od razu włączone (opcja **Czytaj głośne na głos**), a w alarmie w domu włączasz je, wybierając głos. Potem jest tak samo na telefonie i na głośnikach: 12 sekund sygnału, cała treść (tytuł, obszar, instrukcja) słowo w słowo od nadawcy, krótka przerwa i od nowa. Możesz wybrać krótszą albo własną. Od nas jest tylko „Próba”, „Ćwiczenie” albo „Zmiana ostrzeżenia” na początku. Długi komunikat, ok. 600 znaków, trwa blisko minutę.

Kilka ostrzeżeń naraz telefon czyta po kolei, a potem powtarza najpilniejsze, przy równych najnowsze. Dzwonienie kończy się po kliknięciu „Potwierdzam”, po odwołaniu alertu albo po ostatnim powtórzeniu.

### Czytanie na głos

W **Alerty → Ustawienia → Czytanie na głos** wybierasz jedno dla telefonów i głośników, co mają czytać: pełną treść słowo w słowo (domyślnie), skróconą, tylko tytuł i obszar albo własny tekst, np. „Uwaga domownicy! {tytuł}. {obszar}.”. Wstawki: `{poziom}`, `{tytuł}`, `{obszar}`, `{instrukcja}`, `{do kiedy}`. Pod wyborem widać podgląd i czas. „Próba”, „Ćwiczenie” i „Zmiana ostrzeżenia” są zawsze na początku, a na ekranie zawsze jest pełna treść.

Każdy głos czyta trochę szybciej lub wolniej. Tam też kliknij **Zmierz tempo**, a gdy głos skończy, **Skończył**. Integracja sama ustawi tempo z zapasem. Jest jedno dla telefonów i głośników, liczy się najwolniejszy. Suwakami poprawisz tempo i przerwę, a **Posłuchaj 2 razy z przerwą** pokaże, czy powtórki się nie nakładają. Próba jest bez syreny i świateł, a prawdziwe ostrzeżenie ją przerywa.

### Syrena przy P1

**Android.** Home Assistant nie może wskazać dźwięku, wybiera się go raz w telefonie:

1. Na telefonie otwórz Alerty → **Mapa → Moja okolica i podróże** i kliknij **Pobierz dźwięk** (ma to każde konto, administrator także w **Ustawienia → Telefony**) albo użyj własnego pliku MP3 lub OGG. Przenieś go do folderu `Notifications`.
2. W tym samym miejscu kliknij **Próba P1 na ten telefon**, żeby telefon utworzył kanał powiadomień. Dzwoni tylko ten telefon.
3. Aplikacja Home Assistant → **Ustawienia** → **Aplikacja towarzysząca** → **Kanały powiadomień** → `alarm_stream`.
4. Dotknij **Dźwięk** i wybierz syrenę.
5. Ustaw **głośność budzika**, bo to ona decyduje o głośności alarmu, i wyślij próbę jeszcze raz.

**Wyciszony telefon.** P1 powinien zadzwonić mimo wyciszenia. Samsung może wtedy nie zadzwonić, bo blokuje dźwięk powiadomień nawet na kanale alarmowym. Czytanie na głos działa wtedy nadal, więc zostaw **Czytaj głośne na głos** włączone i zrób próbę z wyciszonym telefonem.

Kanału `alarm_stream` mogą używać też Twoje inne powiadomienia krytyczne, one również dostaną ten dźwięk. Nazwy w menu mogą się trochę różnić między wersjami.

**iPhone.** Najpierw w ustawieniach telefonu włącz **Ustawienia → Powiadomienia → Home Assistant → Alerty krytyczne**. Telefon może o nie sam nie zapytać, a bez nich wyciszony iPhone przy P1 tylko zawibruje. Potem wyślij próbę P1 z wyciszonym telefonem.

P1 dzwoni wtedy mimo wyciszenia, krótkim dźwiękiem powiadomienia. Dłuższy najpierw dodaj w aplikacji na iPhonie (Ustawienia → Aplikacja towarzysząca → Powiadomienia → Dźwięki), a potem wpisz całą nazwę pliku, np. `alarm.caf`, w ustawieniach telefonu w polu **Dźwięk na iPhonie** i zrób próbę. iPhone nie czyta ostrzeżeń na głos. **Potwierdzam** zobaczysz po dłuższym przytrzymaniu powiadomienia, a zwykłe dotknięcie otwiera widok Alerty z przyciskiem „Potwierdzam na moim telefonie”.

## Alarm w domu

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Fdom.yaml)

Syrena na głośnikach, światła i plansza. Wystarczy jeden alarm na dom. Dodasz go w widoku Alerty → **Ustawienia → Dom → + Dodaj alarm**. Wybierasz:

- obszary, poziomy (domyślnie tylko P1), liczbę powtórzeń, a bez czytania na głos najdłuższy czas (10–600 s),
- głośniki, głośność, dźwięk (syrena, gong, własny plik do 12 s) i czytanie całej treści głosem, tak jak na telefonie,
- światła, efekt, kolory (z widoku Alerty albo własne dla każdego poziomu), jasność i tempo,
- planszę na ekranach i jak długo zostaje,
- w samej automatyzacji: warunki, np. „tylko gdy ktoś jest w domu”, oraz własne akcje na początku i na końcu.

„Potwierdzam” ucisza dom i telefon, na którym je kliknięto, „Wycisz alarm w domu” w widoku Alerty ucisza tylko dom, a „Potwierdzam na moim telefonie” tylko telefony zalogowanej osoby. Własny przycisk na dashboardzie zrobisz akcją „Potwierdź ostrzeżenie” z opcją „Tylko mój telefon”. Alarm kończy się też po odwołaniu ostrzeżenia i po ustawionym czasie. Światła i głośność wracają do stanu sprzed alarmu, także kolor żarówek, które były zgaszone, radio internetowe też. Spotify trzeba wznowić ręcznie.

Gdy w trakcie alarmu przyjdzie nowe ostrzeżenie, co najmniej tak samo pilne, przejmuje alarm: nowa treść, kolor i plansza, a czas liczy się od początku. Mniej pilne trafia tylko na telefon. Z czytaniem na głos tak samo pilne czeka, aż poprzednie wybrzmi raz w całości, a zmiana treści jest czytana od początku.

Własny przycisk wyciszający, np. pilot przy łóżku, zrobisz akcją `alarm_gov_pl.potwierdz` bez podawania identyfikatora. Wycisza wtedy wszystkie ostrzeżenia z ostatniej godziny.

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-dom.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-dom.png" width="420" alt="Ustawienia alarmu w domu: głośniki i światła"></a>

### Jakie światła

| Rodzaj | Co robi podczas alarmu | Gdzie wybrać |
| --- | --- | --- |
| Kolorowe | kolor ostrzeżenia: pulsują, mrugają albo świecą ciągle | Światła |
| Białe ściemnialne | to samo, ale samą jasnością | Światła |
| Zwykłe na przekaźniku, gniazdku lub przełączniku ściennym (Zigbee, Wi-Fi, Z-Wave) | zapalają się i świecą, opcjonalnie wolno mrugają | Zwykłe światła na przełącznikach |

Po ustawieniu zrób próbę i **popatrz na żarówki**. Niektóre modele zgłaszają, że świecą, choć nie świecą, więc Home Assistant tego nie zauważy. Jeśli któraś zawodzi, wybierz efekt „Świeci ciągle” i daj znać w Issues, jaki to model.

Jeśli przełącznik odcina prąd inteligentnej żarówce, wybierz żarówkę, a nie przełącznik. Mruganie przekaźnikiem jest głośne i zużywa jego styki, dlatego domyślnie zwykłe światła tylko świecą.

### Plansza na ekranach

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-p1.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-p1.png" width="390" alt="Plansza P1 na cały ekran"></a> <a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-p2.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-p2.png" width="390" alt="Plansza P2 na cały ekran"></a> <a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-telefon.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/plansza-telefon.png" width="113" alt="Plansza na telefonie"></a>

Zasłania cały ekran treścią ostrzeżenia, z przyciskami „Potwierdzam” i „Ukryj tylko tutaj”. Znika po potwierdzeniu, odwołaniu albo ustawionym czasie (1–120 min).

- **Tablet na ścianie, komputer, telefon, telewizor z przeglądarką:** działa wszędzie, gdzie otwarty jest Home Assistant, w przeglądarce, w aplikacji i w programach typu kiosk. W widoku Alerty → **Ustawienia → Plansza na ekranach** zaznacz konto, na które zalogowane jest urządzenie. Najlepiej, żeby tablet miał własne konto bez uprawnień administratora, inaczej plansza pokaże się na wszystkich urządzeniach z tym kontem.
- **Nest Hub i inne ekrany Google Cast:** wybierz je jako głośnik w alarmie w domu. Pokażą planszę podczas syreny.
- **Wygaszony ekran** trzeba włączyć samemu: dodaj to w „Dodatkowe akcje na początku”.

„Pokaż próbną planszę” sprawdza ją bez syreny. Po instalacji i aktualizacji odśwież stronę na tablecie.

## Kanały MeshCore

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-meshcore.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/telefon-meshcore.png" width="250" alt="Pytanie przed wysłaniem na kanały i wynik"></a>

[![Importuj blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fagrestbobo%2Fha-alarm-gov-pl%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_gov_pl%2Fmeshcore.yaml)

> **Na jednym kanale publicznym powinna nadawać jedna osoba.** Najpierw zapytaj na kanale albo poobserwuj go przez jakiś czas, czy ktoś już to robi. Jeśli tak, nie uruchamiaj tego schematu.

Działa tylko, gdy sam dodasz tę automatyzację. Sprawdzona 30 grudnia 2026 na prawdziwych ostrzeżeniach P2, wysłanych na kanał prywatny. Radio nie daje pewności, że wiadomość dotrze do każdego, więc traktuj ją jako dodatek do powiadomień w telefonie.

Dla osób z węzłem radiowym i integracją MeshCore. Przy ostrzeżeniu dostajesz na telefon pytanie z gotową, krótką treścią i dopiero przycisk „Wyślij” nadaje ją w eter. Bez kliknięcia nic nie idzie, chyba że wybierzesz inaczej. Na kanał prywatny, np. rodzinny, ostrzeżenia mogą iść od razu.

1. Dodaj w integracji obszary, o których chcesz nadawać. Wiersz może mieć tylko obszar z integracji.
2. W widoku Alerty → **Ustawienia → Radio** kliknij **+ Dodaj radio**, wybierz telefon, który dostaje pytanie, i zapisz. Pomocnik, w którym schemat pamięta wysłane wiadomości, utworzy się sam.
3. W **Co na jaki kanał** kliknij **+ Dodaj** i dodaj wiersze, na przykład:

| Obszar | Kanał | Poziomy | Wysyłanie |
| --- | --- | --- | --- |
| województwo małopolskie | #malopolska | P1, P2 | zapytaj |
| Kraków | #krakow | P1 | zapytaj |
| cała Polska | #polska | P1 | zapytaj |
| Kraków | Rodzina | P1 | od razu |

Lista kanałów pochodzi z Twojego węzła. Gdy wiersze zmieniasz w edytorze automatyzacji, a listy w schemacie są stare, widok Alerty pokaże „Zmieniła się lista obszarów lub kanałów” z przyciskiem **Zaktualizuj listy**. Bez Twojej zgody schemat się nie zmienia.

<a href="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-meshcore.png"><img src="https://raw.githubusercontent.com/agrestbobo/ha-alarm-gov-pl/main/docs/obrazki/formularz-meshcore.png" width="420" alt="Ustawienia kanałów MeshCore"></a>

Istniejący wiersz otwiera **Zmień**, a telefony, limity i odstępy są pod nazwą automatyzacji. Zmiana zapisuje się w tej samej automatyzacji.

**Meshtastic (niesprawdzone na radiu).** W wierszu możesz wybrać sieć Meshtastic, bez wyboru jest to MeshCore. „Od razu” działa tam tylko na kanałach z własnym kluczem. 

**Razem z czatem.** Jeśli masz integrację [Mesh Radio Chat + Bot](https://github.com/agrestbobo/ha-mesh-radio-chat), ostrzeżenia stają w jej kolejce nadawania: P1 i P2 nad rozmowami, P3 pod nimi, P4 na końcu. Kolejność zmienisz w czacie. Bez czatu nadają się same, tak jak dotąd.

**Regiony kanałów (nieobowiązkowe).** Jeśli na Twoim kanale używa się regionu, wybierz go w wierszu, na przykład #malopolskie → `pl-ma` i #polska → `pl`. Wiadomość przekazują wtedy tylko przekaźniki, które mają ten region, i nie rozchodzi się po całej sieci. Kanał bez pary nadaje bez regionu. Nazwy na liście pochodzą z ustaleń społeczności MeshCore Polska, inne możesz wpisać ręcznie. Zły region sprawi, że wiadomość może nigdzie nie dotrzeć. Wymaga integracji MeshCore 2.7 lub nowszej.

- „Zapytaj, a bez odpowiedzi wyślij samo” przydaje się w nocy. Działa tylko dla P1, po czasie ustawionym w wierszu (1–30 min). Nie wyśle, gdy ktoś inny nadał już to samo albo ostrzeżenie w tym czasie odwołano lub zmieniono.
- „Od razu” działa tylko na kanałach prywatnych. Kanały z # i Public słyszą obcy, więc schemat zawsze najpierw zapyta.
- Ostrzeżenie dla całego kraju idzie na kanały z wierszy „cała Polska” i z tych, które mają włączony przełącznik „całej Polski”.
- Odwołanie idzie samo na te same kanały, ale tylko gdy ostrzeżenie zostało wysłane, także w jednej z wcześniejszych wersji.
- W eter idzie krótki tekst urzędowy, słowo w słowo, np. „🔴P1 lubelskie (5 powiatow). Zagrozenie z powietrza. Natychmiast schron sie w budynku, z dala od okien. alarm.gov.pl”. Gdy nadawca go nie podał (zwykle przy P3), idzie urzędowy tytuł i obszar.
- Gdy poziom spadnie, kanał, który dostał ostrzeżenie, dostaje wiadomość z nowym poziomem bez pytania.
- Jeśli po odwołaniu trwa tam inne pilne ostrzeżenie, wiadomość zaczyna się od „NADAL TRWA P1”.
- Jeśli głośny alarm zasłoni pytanie, przyjdzie ono jeszcze raz po „Potwierdzam”.
- Gdy ktoś inny nadał to samo w ostatnich 30 minutach, pytanie o tym powie. Liczy się tytuł i miejsce, więc pożar w innym powiecie to osobne ostrzeżenie.
- Kilka ostrzeżeń albo kanałów naraz idzie po kolei, co 20 sekund, żeby przekaźniki zdążyły je powtórzyć. Odstęp ustawisz pod nazwą automatyzacji, w **Więcej ustawień** (10–60 s).
- Gdy po nadaniu P1, P2 albo odwołania nie słychać żadnego przekaźnika, schemat wysyła to samo jeszcze raz. Kto usłyszał pierwszą wiadomość, zobaczy ją dwa razy. Wyłączysz to w tym samym miejscu.
- Po wysłaniu widzisz wynik: ile przekaźników powtórzyło wiadomość albo dlaczego nie wyszła.
- Prób i ćwiczeń schemat nigdy nie nadaje. Domyślny limit to 3 ostrzeżenia na godzinę na kanale.

## Co jeszcze można zrobić

Pola „Dodatkowe akcje” w schematach przyjmują dowolne akcje Home Assistanta. Przykłady:

- opuść rolety i zamknij bramę przy zagrożeniu z powietrza,
- wyłącz rekuperację lub wentylację przy zagrożeniu chemicznym albo smogu,
- włącz radio z komunikatami po syrenie,
- uruchamiaj alarm tylko, gdy ktoś jest w domu („Tylko gdy”),
- obserwuj powiat rodziców i powiadamiaj o nim tylko siebie,
- wyciszaj alarm przyciskiem przy łóżku,
- przekazuj ostrzeżenia do komunikatora lub sieci LoRa, osobno dla każdego [zasięgu](#rozdzielanie-według-zasięgu).

## Próba

Najprościej: **Próba P1** i **Próba P2** w widoku Alerty → **Ustawienia**. Reagują automatyzacje, które mają włączone próby.


Akcja **Wyślij próbne ostrzeżenie** (`alarm_gov_pl.wyslij_probne`) wysyła zdarzenie z polami `test: true` i `exercise: true` oraz nagłówkiem zaczynającym się od TEST. Lista obowiązujących ostrzeżeń się nie zmienia.

## Automatyzacja

**Gotowe przykłady do wklejenia: [docs/automatyzacje.md](docs/automatyzacje.md)**: rolety, przycisk wyciszający, brak danych, karta na dashboard, komunikat głosowy, asystent, wentylacja.

Poniżej szczegóły dla zaawansowanych.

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

Pola zdarzenia: `type` (`new`, `updated`, `cancelled`, `all_clear`), `priority`, `headline`, `event`, `description`, `instruction`, `short_message`, `area`, `teryt`, `sender`, `sent`, `effective`, `expires`, `changed` (czy zastąpiło wcześniejsze), `first_sent` (pierwsze ostrzeżenie z serii), `previous_expires` (poprzedni koniec), `previous_area` (poprzedni obszar, gdy się zmienił), `previous_priority` (poprzedni poziom, gdy się zmienił), `previous_priorities` (wszystkie wcześniejsze poziomy tego ostrzeżenia), `exercise`, `still_priority`, `still_headline`, `still_area` (tylko przy odwołaniu: pilne ostrzeżenie, które na tym terenie nadal trwa), `identifier`, `original_identifier`, `original_headline`, `monitored_area`, `monitored_teryt`, `url`, `test`, `entry_id`, `reported_by`, `color` (np. `#e53935`), `light_color` (RGB dla świateł), `image` (adres planszy PNG dla Google Cast, może być pusty).

### Rozdzielanie według zasięgu

Pole `scope` mówi, jak duży jest obszar: `powiat`, `wojewodztwo` (więcej niż jeden powiat), `kraj` albo `nieznany`. Do tego `voivodeships` (nazwy), `voivodeship_codes`, `county_codes` (powiaty), `whole_codes` (województwa objęte w całości) i `teryt` (wszystkie kody). Wystarczy dodać obszar „cała Polska” i jedną automatyzacją wysyłać ostrzeżenia na różne kanały:

```yaml
conditions:
  - "{{ not trigger.event.data.test }}"
  - "{{ '30' in trigger.event.data.voivodeship_codes }}"
```

Przy odwołaniu `priority` to poziom odwoływanego ostrzeżenia. Gdy obserwujesz kilka obszarów, to samo ostrzeżenie przyjdzie dla każdego z nich. Pole `reported_by` zawiera obszary, które zgłosiły je wcześniej, więc puste oznacza pierwsze zgłoszenie.

## Czego jeszcze nie sprawdzono

- iPhone’a przy prawdziwym P1 (próbę P1 sprawdził jeden użytkownik, dzwoni mimo wyciszenia),
- pytania „Jestem bezpieczny” przy prawdziwym alarmie,
- ostrzeżeń w podróży na prawdziwym wyjeździe (sprawdzone na udawanych),
- planszy na różnych modelach ekranów Google Cast.

Jeśli masz takie urządzenie, napisz w [Issues](https://github.com/agrestbobo/ha-alarm-gov-pl/issues), jak poszło.

## Jak powstaje

Pomysły, decyzje i próby w prawdziwym domu są moje, a kod powstaje we współpracy z AI (Claude). Każda zmiana przechodzi automatyczne testy, także w prawdziwym Home Assistancie. Kod jest otwarty, więc każdy może go sprawdzić.

**Bezpieczeństwo.** Testy pilnują między innymi, żeby jeden błędny komunikat nie zatrzymał pozostałych i żeby zwykłe konto nie zmieniło cudzych ustawień. Położenie telefonu nie opuszcza Home Assistanta. To nie jest niezależny audyt.

**Pomysły mile widziane.** Czegoś brakuje albo coś działa inaczej, niż się spodziewasz? Napisz w [Issues](https://github.com/agrestbobo/ha-alarm-gov-pl/issues), nawet jednym zdaniem.

## English

*The pictures above show sample data and the Polish interface: the map, phone alerts, the full-screen board, the household safety check, settings and the MeshCore question. The phone notifications are previews, not real screenshots.*

Unofficial Home Assistant integration for Poland's public warning portal alarm.gov.pl (PL-CAP). Pick a commune, a county, a voivodeship or the whole country. Highlights: a map of Poland with warned counties lit up, phone alerts that ring three times by default, until acknowledged, and read the warning aloud on Android, even on a silenced phone, sirens and coloured lights at home, a full-screen board, warnings for the county you are travelling through and an "I am safe" check for the household. Everything can be tried without a real alarm. It is not affiliated with any public authority and must not be relied on for safety.

**Test versions.** New features come out first as pre-releases, with a "b" in the number, e.g. 0.30.0b1. Everyone else gets full releases only. To try one, make a backup, open "Ostrzeżenia dla Polski" in Marketplace and choose ⋮ → Install another version (HACS: ⋮ → Redownload). To be told about the next ones, enable the **Pre-release** switch entity, which is disabled at first, and turn it on. To go back, turn it off and install the last full release the same way.

**Settings on one page.** Phones, the home alarm and radio channels are set on the Alerty page and saved as ordinary automations. An area gets warnings issued for it; switches add those covering its whole county, voivodeship or country. A last switch, off at first, adds warnings for smaller places inside it. Automations made before 0.26 keep the old rules until you choose the new ones.

The ideas, decisions and real-home testing are mine; the code is written together with AI (Claude) and tested automatically on every change. There has been no independent security audit. Ideas and bug reports are welcome in [Issues](https://github.com/agrestbobo/ha-alarm-gov-pl/issues).

Licencja: MIT. Czcionka planszy to wycinek DejaVu Sans Bold, a granice powiatów pochodzą z polska-geojson. Teksty ich licencji są w folderze [licencje](custom_components/alarm_gov_pl/licencje).
