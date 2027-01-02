"""Strona „Alerty” w prawdziwej przeglądarce, z Home Assistantem na niby. Wymaga playwright."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parents[1]
PAGE = """<!doctype html><meta charset="utf-8"><body><script type="module">
const P = [{ id: "person.a", name: "Ala" }, { id: "person.b", name: "Olek" }];
const answers = {
  "blueprint/list": {}, "alarm_gov_pl/colors": {}, "alarm_gov_pl/copies": [], "alarm_gov_pl/areas": [], "alarm_gov_pl/mine": { areas: ["1261"], badge: true, level: "P2", observed: [], phones: {}, people: [], others: [] },
  "alarm_gov_pl/screens": [{ id: 1, name: "Ala", selected: true, silence: true, admin: true }],
  "alarm_gov_pl/pace": { mode: "full", own: "", speed: 10, pause: 2, measured: {}, voices: [], texts: [] },
};
const connection = {
  addEventListener() {}, removeEventListener() {},
  subscribeMessage: async (send, message) => {
    if (message.type === "alarm_gov_pl/household") send({ safety: { on: false, level: "P1", who: [], remind: 5 }, drill: { on: false, week: 1, day: 5, time: "12:00", owner: "", who: [] }, people: P, everyone: P });
    return () => {};
  },
};
const hass = {
  user: { is_admin: true, name: "Ala" }, themes: {}, config: { version: "2026.12.3" }, connection,
  services: location.search.includes("mesh") ? { meshcore: {} } : {}, devices: { d: { name: "Ostrzeżenia Kraków" } },
  entities: { "sensor.a": { platform: "alarm_gov_pl", entity_id: "sensor.a", device_id: "d" } },
  states: { "sensor.a": { state: "0", attributes: { alerts: [], teryt: "1261", history: [], acknowledgements: [] } } },
  callWS: async ({ type }) => { if (type in answers) return structuredClone(answers[type]); throw new Error(type); },
};
// Tak robi Home Assistant: element i dane są, zanim plik strony się wczyta
const panel = document.createElement("alarm-gov-pl-panel");
panel.narrow = innerWidth < 870;
panel.hass = hass;
document.body.append(panel);
await import("/custom_components/alarm_gov_pl/frontend/panel.js?v=1.2.3");
window.ready = true; window.answers = answers; window.panel = panel;
</script>"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.split("?")[0] != "/":
            super().do_GET()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(PAGE.encode())


class PanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(Handler, directory=ROOT)
        )
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.play = sync_playwright().start()
        cls.browser = cls.play.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def open(self, query="", width=1200):
        page = self.browser.new_page(viewport={"width": width, "height": 900})
        page.set_default_timeout(5000)
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        self.addCleanup(lambda: self.assertEqual(errors, []))
        page.goto(f"http://127.0.0.1:{self.server.server_port}/?{query}")
        page.wait_for_function("window.ready")
        return page

    def test_page_opens_when_the_file_loads_late(self):
        page = self.open()
        page.get_by_role("button", name="Mapa", exact=True).wait_for()
        page.locator("text=Kraków").first.wait_for()

    def test_page_opens_without_the_settings_file(self):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.route("**/sekcje.js*", lambda route: route.abort())
        page.goto(f"http://127.0.0.1:{self.server.server_port}/")
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        page.locator("text=Nie udało się wczytać ustawień").wait_for()

    def test_settings(self):
        page = self.open("mesh")
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        self.assertEqual(page.locator(".secs>button:visible").count(), 6)
        page.locator(".secs>button", has_text="Integracja").click()
        page.locator("text=wersja 1.2.3").wait_for()
        self.assertEqual(page.locator(".secs>.in:visible").count(), 1)

    def test_area_missing_from_the_register(self):
        """Napis widzi każdy, a obszar zmienia administrator. To samo mówi karta z mapą."""
        gone = {
            "brak": True,
            "zamiast": "powiat koniński",
            "obszar": "Dawna",
            "wpis": "e1",
        }
        show = """([gone, admin]) => {
          window.calls = [];
          answers["alarm_gov_pl/area_choices"] = [{ teryt: "3010", name: "powiat koniński" }, { teryt: "3010053", name: "Nowa" }];
          answers["alarm_gov_pl/replace_area"] = null;
          const old = panel._hass, call = old.callWS;
          panel.hass = { ...old, user: { is_admin: admin, name: "Ala" },
            callWS: (message) => { window.calls.push(message); return call(message); },
            states: { "sensor.a": { ...old.states["sensor.a"], attributes: { ...old.states["sensor.a"].attributes, wykaz: gone } } } };
        }"""
        for width in (1200, 390):
            page = self.open(width=width)
            self.assertEqual(page.locator(".notice", has_text="wykazie").count(), 0)
            page.evaluate(show, [gone, True])
            notice = page.locator(".notice", has_text="„Dawna” nie ma już w wykazie")
            self.assertIn("powiat koniński", notice.text_content())
            save = notice.get_by_role("button", name="Zmień obszar")
            self.assertTrue(save.is_disabled())
            notice.locator("select:enabled").select_option("3010053")
            save.click()
            page.wait_for_function("calls.some((m) => m.type.endsWith('replace_area'))")
            sent = page.evaluate("calls.find((m) => m.type.endsWith('replace_area'))")
            self.assertEqual((sent["entry_id"], sent["teryt"]), ("e1", "3010053"))
        page = self.open()
        page.evaluate(show, [gone, False])
        page.locator(".notice", has_text="Powiedz o tym administratorowi").wait_for()
        self.assertEqual(page.locator(".notice select").count(), 0)
        page = self.open()
        page.evaluate(
            show,
            [
                {
                    "brak": False,
                    "kod": "3010053",
                    "nazwa": "Nowa",
                    "obszar": "Dawna",
                    "wpis": "e1",
                },
                True,
            ],
        )
        page.get_by_role("button", name="Zmień nazwę").click()
        page.wait_for_function("calls.some((m) => m.type.endsWith('replace_area'))")

    def test_phone_sound_for_everyone(self):
        """Zwykłe konto samo pobiera dźwięk, czyta instrukcję i robi głośną próbę na swoim telefonie."""
        person = {
            "id": "person.ala",
            "name": "Ala",
            "mine": True,
            "found_phone": "Galaxy",
            "phone": "",
            "own_phones": 1,
            "travel": False,
            "travel_tell": [],
            "summary": False,
            "summary_days": [],
        }
        for width in (1200, 390):
            for people in ([person], []):
                page = self.open(width=width)
                page.on("dialog", lambda dialog: dialog.accept())
                page.evaluate(
                    """async (people) => {
                      window.calls = [];
                      answers["alarm_gov_pl/mine"].people = people;
                      answers["alarm_gov_pl/try_person"] = true;
                      const call = panel._hass.callWS;
                      panel.remove();
                      const plain = document.createElement("alarm-gov-pl-panel");
                      plain.narrow = innerWidth < 870;
                      plain.hass = { ...panel._hass, user: { is_admin: false, name: "Ala" },
                        callWS: (message) => { window.calls.push(message); return call(message); } };
                      document.body.append(plain);
                    }""",
                    people,
                )
                page.get_by_role("button", name="Moja okolica i podróże").click()
                box = page.locator(".st-box", has_text="Dźwięk alarmu w telefonie").last
                link = box.get_by_role("link", name="Pobierz dźwięk")
                self.assertEqual(link.get_attribute("href"), "/alarm_gov_pl/syrena.mp3")
                box.get_by_role("button", name="Instrukcja").click()
                page.locator("dialog.asked", has_text="alarm_stream").wait_for()
                page.locator("dialog.asked").get_by_role(
                    "button", name="Zamknij"
                ).click()
                test = box.get_by_role("button", name="Próba P1 na ten telefon")
                self.assertEqual(test.count(), len(people))
                if people:
                    test.click()
                    page.wait_for_function(
                        "calls.some((m) => m.type.endsWith('try_person'))"
                    )
                    sent = page.evaluate(
                        "calls.find((m) => m.type.endsWith('try_person'))"
                    )
                    self.assertEqual(
                        (sent["person"], sent["what"]), ("person.ala", "alarm")
                    )
                wide = "document.documentElement.scrollWidth - innerWidth"
                self.assertLessEqual(page.evaluate(wide), 0)
                box.scroll_into_view_if_needed()
                page.close()

    def test_changed_lists_ask_first(self):
        """Nowe kanały: schemat zapisuje się dopiero po zgodzie, a odmowa jest pamiętana."""
        page = self.open("mesh")
        page.evaluate("""async () => {
          const file = await (await fetch("/custom_components/alarm_gov_pl/frontend/schematy/meshcore.yaml")).text();
          window.saved = [];
          const channels = (names) => { panel._hass.states["select.meshcore_kanal"] = { state: "", attributes: { options: names.map((n, i) => `${n} (${i})`) } }; };
          window.setLists = (names) => { channels(names); return panel._checkSetup(); };
          const real = window.fetch;
          window.fetch = (url, ...rest) => (String(url).includes("/schematy/meshcore") ? Promise.resolve(new Response(file)) : real(url, ...rest));
          const call = panel._hass.callWS;
          panel._hass.callWS = async (message) => {
            if (message.type === "blueprint/save") { window.saved.push(message); return {}; }
            if (message.type === "search/related") return {};
            return call(message);
          };
          const select = (options) => ({ selector: { select: { options } } });
          answers["blueprint/list"] = { "agrestbobo/meshcore.yaml": { metadata: {
            description: /Wersja schematu: \\d+/.exec(file)[0],
            input: { pary: { selector: { object: { fields: { obszar: select([]), kanal: select(["Rodzina"]) } } } } } } } };
          await setLists(["Rodzina"]);
        }""")
        notice = page.locator(".notice", has_text="Zmieniła się lista")
        self.assertEqual(notice.count(), 0)
        page.evaluate("setLists(['Rodzina', '#nowy'])")
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        notice.wait_for()
        self.assertEqual(page.evaluate("saved.length"), 0)
        page.once("dialog", lambda dialog: dialog.dismiss())
        notice.get_by_role("button", name="Zaktualizuj listy").click()
        self.assertEqual(page.evaluate("saved.length"), 0)
        notice.get_by_role("button", name="Zostaw bez zmian").click()
        notice.wait_for(state="detached")
        page.evaluate("setLists(['Rodzina', '#nowy'])")
        self.assertEqual(notice.count(), 0)
        page.evaluate("setLists(['Rodzina', '#nowy', '#inny'])")
        notice.wait_for()
        page.once("dialog", lambda dialog: dialog.accept())
        notice.get_by_role("button", name="Zaktualizuj listy").click()
        page.wait_for_function("saved.length === 1")
        self.assertIn("#inny", page.evaluate("saved[0].yaml"))

    def test_hidden_notice_comes_back(self):
        """„To celowe” zapisuje się na koncie, przechodzi z przeglądarki i ma cofnięcie."""
        page = self.open()
        page.evaluate("""async () => {
          localStorage.setItem("alarm-gov-pl-celowo-wylaczone", JSON.stringify(["automation.stara"]));
          window.saved = [];
          const call = panel._hass.callWS;
          panel._hass.states["automation.ala"] = { state: "off", attributes: { friendly_name: "Powiadomienia: Ala", id: "1" } };
          panel._hass.callWS = async (message) => {
            if (message.type === "frontend/get_user_data") return { value: null };
            if (message.type === "frontend/set_user_data") { window.saved.push(structuredClone(message)); return null; }
            if (message.type === "search/related") return { automation: ["automation.ala"] };
            return call(message);
          };
          answers["blueprint/list"] = { "agrestbobo/telefon.yaml": { metadata: { description: "Wersja schematu: 999" } } };
          panel._hushed = null;
          panel._bundled = async () => "Wersja schematu: 1";
          await panel._checkSetup();
        }""")
        self.assertIsNone(
            page.evaluate("localStorage.getItem('alarm-gov-pl-celowo-wylaczone')")
        )
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        notice = page.locator(".notice", has_text="Nie zadziała: Powiadomienia: Ala.")
        notice.get_by_role("button", name="To celowe").click()
        notice.wait_for(state="detached")
        last = page.evaluate("saved.at(-1)")
        self.assertEqual(last["key"], "alarm_gov_pl")
        self.assertEqual(
            last["value"]["alarm-gov-pl-celowo-wylaczone"], ["automation.ala"]
        )
        row = page.locator(".hushed", has_text="wyłączona celowo")
        row.get_by_role("button", name="przypominaj znowu").click()
        notice.wait_for()

    def test_my_phone_button(self):
        page = self.open()
        self.assertEqual(page.locator(".own").count(), 0)
        page.evaluate("""() => {
          window.called = [];
          panel._hass.callService = async (...args) => { window.called.push(args); };
          panel._map.dispatchEvent(new CustomEvent("alarm-gov-pl-telefon", { detail: true }));
        }""")
        page.get_by_role("button", name="Potwierdzam na moim telefonie").click()
        page.locator("text=Ucisza tylko telefony tego konta: Ala").wait_for()
        self.assertEqual(
            page.evaluate("called"),
            [["alarm_gov_pl", "potwierdz", {"kto": "Ala", "moje": True}]],
        )

    def test_question_marks(self):
        """„?” i „Instrukcja” pokazują hasło z Pomocy w okienku, a „Więcej” otwiera Pomoc w tym miejscu."""
        page = self.open()
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        ask = page.locator("button[aria-label^='Pomoc: ']")
        ask.first.wait_for(state="attached")
        names = page.locator(".secs>button>span").evaluate_all(
            "l => l.map(e => e.firstChild.textContent)"
        )
        asks = ask.evaluate_all("l => l.map(e => e.title)")
        self.assertEqual(asks, [f"Pomoc: {name}" for name in names])
        page.get_by_role("button", name="Instrukcja").click()
        box = page.locator("dialog.asked")
        box.locator("text=Ustaw dźwięk alarmu w telefonie").wait_for()
        box.get_by_role("button", name="Zamknij").click()
        box.wait_for(state="detached")
        page.locator("button[aria-label^='Pomoc: ']:visible").click()
        page.locator("dialog.asked").get_by_role(
            "button", name="Więcej w Pomocy"
        ).click()
        page.locator(".man h3", has_text="Telefony").wait_for()
        self.assertTrue(page.locator(".man").is_visible())

    def test_side_menu_returns_to_the_map(self):
        """Kliknięcie „Alerty” w menu bocznym, gdy strona jest otwarta na innej zakładce."""
        page = self.open()
        page.get_by_role("button", name="Historia", exact=True).click()
        page.evaluate("dispatchEvent(new CustomEvent('location-changed'))")
        page.locator("nav button[aria-selected=true]", has_text="Mapa").wait_for()

    def test_monthly_drill(self):
        """W czasie próby widać, kto już potwierdził, a kto jeszcze nie."""
        page = self.open("mesh", 390)
        page.evaluate("""() => {
          const drill = { on: true, week: 1, day: 5, time: "12:00", owner: "person.a", who: ["person.a", "person.b"] };
          panel._house = { ...panel._house, drill, running: "running", answers: [
            { name: "Ala", at: 1798896900, failed: false }, { name: "Olek", at: null, failed: false }, { name: "Jan", at: null, failed: true }] };
          panel._renderHousehold();
        }""")
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        page.locator(".secs>button", has_text="Czy jesteś bezpieczny?").click()
        text = page.locator(".set.tall", has_text="Trwa próba").text_content()
        for part in ("✅ Ala: potwierdzone", "⏳ Olek: czeka na „Dotarło”", "⚠️ Jan: nie wysłano"):
            self.assertIn(part, text)
        if os.environ.get("SHOTS"):
            page.locator("text=Trwa próba").scroll_into_view_if_needed()
            page.screenshot(path=f"{os.environ['SHOTS']}/alerty_proba.png")

    def test_edit_radio_rows(self):
        """Zmiana, dodanie i usunięcie wiersza zmienia w automatyzacji tylko wiersze i regiony."""
        for width in (1280, 390):
            page = self.open("mesh", width)
            page.evaluate("""() => {
              window.auto = { id: "7", alias: "Radio", mode: "parallel", use_blueprint: { path: "x/meshcore.yaml", input: {
                telefony: ["a"], regiony: [{ kanal: "#poznan", region: "wlkp" }],
                pary: [{ obszar: "Poznań (3064)", kanal: "#poznan", poziomy: ["P1"], wysylanie: "samo", minuty: 5 },
                  { obszar: "powiat poznański (3021)", kanal: "#Poznan", poziomy: ["P1"], wysylanie: "pytaj", cos: 1 }] } } };
              window.posts = [];
              panel._hass.callApi = async (method, path, data) => {
                if (method === "GET") return structuredClone(window.auto);
                window.posts.push([path, data]); window.auto = structuredClone(data); return {};
              };
              const rows = () => window.auto.use_blueprint.input.pary.map((row, at) => ({ id: "7", at, area: row.obszar, net: row.siec || "meshcore", channel: row.kanal, levels: row.poziomy, how: row.wysylanie }));
              Object.defineProperty(answers, "alarm_gov_pl/radio_rows", { get: () => ({ queue: { state: "ok", since: null }, rows: rows() }), configurable: true });
              panel._checkSetup = async () => {};
              panel._old = [];
              panel._hass.states["automation.radio"] = { state: "on", attributes: { id: "7", friendly_name: "Radio" } };
              panel._hass.states["select.meshcore_channel"] = { state: "x", attributes: { options: ["Public (0)", "#poznan (1)", "Rodzina (2)", "(unused) (3)"] } };
              panel._mesh = [{ name: "Dom", open: false }];
              panel._lists = [["cała Polska (PL)", "województwo wielkopolskie (30)", "Poznań (3064)", "powiat poznański (3021)"], []];
              panel._regions = [{ value: "wlkp", label: "wlkp (wielkopolskie)" }, { value: "pl", label: "pl (cała Polska)" }];
              panel._used = { telefon: [], dom: [], meshcore: ["automation.radio"] };
              return panel._loadRadio();
            }""")
            page.get_by_role("button", name="Ustawienia", exact=True).click()
            page.locator(".secs>button", has_text="Radio").click()
            self.assertFalse(page.get_by_role("button", name="+ Dodaj kanały").is_visible())
            page.locator(".line:visible").first.click()
            form = page.locator(".kedit")
            form.wait_for()
            self.assertTrue(form.get_by_role("radio", name="Od razu").is_disabled())
            self.assertEqual(form.get_by_label("Region", exact=True).input_value(), "wlkp")
            self.assertIn("Wspólny dla wszystkich", form.text_content())
            form.scroll_into_view_if_needed()
            if os.environ.get("SHOTS"):
                page.add_style_tag(content=":root{--primary-color:#e8c268;--text-primary-color:#1b1b1b;--divider-color:#3f6450;--secondary-background-color:#234532;--card-background-color:#173024;--primary-background-color:#0f1f18;--primary-text-color:#e8f0eb;--secondary-text-color:#b3c6ba;color-scheme:dark}body{background:#0f1f18;color:#e8f0eb}")
                page.evaluate("document.querySelector('.kedit') || panel._edit.node.scrollIntoView({ block: 'center' })")
                page.screenshot(path=f"{os.environ['SHOTS']}/alerty_edycja_{width}.png")
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
            form.get_by_role("button", name="P2").click()
            form.get_by_label("Region", exact=True).select_option("pl")
            form.get_by_label("Po ilu minutach").fill("9")
            form.get_by_role("button", name="Zapisz").click()
            form.wait_for(state="detached")
            path, saved = page.evaluate("window.posts[0]")
            data = saved["use_blueprint"]["input"]
            self.assertEqual((path, saved["alias"], saved["mode"], data["telefony"]), ("config/automation/config/7", "Radio", "parallel", ["a"]))
            self.assertEqual(data["pary"][0]["poziomy"] + [data["pary"][0]["minuty"]], ["P1", "P2", 9])
            self.assertEqual(data["pary"][1], {"obszar": "powiat poznański (3021)", "kanal": "#Poznan", "poziomy": ["P1"], "wysylanie": "pytaj", "cos": 1})
            self.assertEqual(data["regiony"], [{"kanal": "#poznan", "region": "pl"}])

            # Nowy wiersz: braki, prywatny kanał innej sieci, powtórka
            page.get_by_role("button", name="Dodaj wiersz").click()
            form.get_by_role("button", name="Zapisz").click()
            self.assertEqual(form.get_by_role("alert").text_content(), "Wybierz obszar.")
            form.get_by_label("Obszar", exact=True).select_option("Poznań (3064)")
            form.get_by_label("Kanał").select_option(label="#poznan · MeshCore")
            form.get_by_role("button", name="Zapisz").click()
            self.assertIn("ma już wiersz", form.get_by_role("alert").text_content())
            form.get_by_label("Kanał").select_option(label="Dom · Meshtastic")
            self.assertFalse(form.get_by_label("Region", exact=True).is_visible())
            form.get_by_role("radio", name="Od razu").check()
            form.get_by_role("button", name="Zapisz").click()
            form.wait_for(state="detached")
            row = page.evaluate("window.auto.use_blueprint.input.pary[2]")
            self.assertEqual((row["siec"], row["kanal"], row["wysylanie"]), ("meshtastic", "Dom", "od razu"))

            # Cudza zmiana w tym czasie: nic nie nadpisujemy
            page.locator(".line:visible").first.click()
            form.wait_for()
            page.evaluate("window.auto.use_blueprint.input.pary[1].poziomy = ['P1', 'P2', 'P3']")
            form.get_by_role("button", name="P3").click()
            form.get_by_role("button", name="Zapisz").click()
            page.locator(".kedit .why", has_text="Ktoś w tym czasie zmienił").wait_for()
            self.assertEqual(page.evaluate("window.posts.length"), 2)
            form.get_by_role("button", name="Anuluj").click()

            # Usunięcie pyta drugi raz
            page.locator(".line:visible", has_text="Dom").click()
            form.get_by_role("button", name="Usuń wiersz").click()
            self.assertEqual(page.evaluate("window.posts.length"), 2)
            form.get_by_role("button", name="Na pewno usunąć?").click()
            form.wait_for(state="detached")
            self.assertEqual(page.evaluate("window.auto.use_blueprint.input.pary.map((row) => row.kanal)"), ["#poznan", "#Poznan"])

    def test_radio_rows(self):
        """Podgląd wierszy radiowych z oznaczeniem sieci."""
        for width in (1280, 390):
            page = self.open("mesh", width)
            page.evaluate("""() => {
              answers["alarm_gov_pl/radio_rows"] = { queue: { state: "ok", since: null }, rows: [
                { id: "7", area: "powiat słupecki (3023)", net: "meshcore", channel: "#slupca", levels: ["P1", "P2"], how: "pytaj" },
                { id: "7", area: "Poznań (3064)", net: "meshtastic", channel: "Dom", levels: ["P1"], how: "od razu" }] };
              panel._checkSetup = async () => {};
              panel._used = { telefon: [], dom: [], meshcore: ["automation.radio"] };
              return panel._loadRadio();
            }""")
            page.get_by_role("button", name="Ustawienia", exact=True).click()
            page.locator(".secs>button", has_text="Radio").click()
            link = page.locator(".link")
            self.assertIn("Kolejka czatu połączona", link.text_content())
            link.get_by_role("button", name="Otwórz kolejkę").click()
            self.assertEqual(page.evaluate("location.pathname + location.hash"), "/mesh-radio-chat#settings.queue")
            for state, text in (("silent", "Czat nie odpowiada"), ("old", "Czat bez kolejki"), ("none", "Bez czatu")):
                page.evaluate(
                    "(state) => { answers['alarm_gov_pl/radio_rows'].queue = { state, since: state === 'silent' ? 1 : null }; return panel._loadRadio(); }",
                    state,
                )
                self.assertIn(text, link.text_content())
                self.assertEqual(link.locator("button").count(), 0)
            # Podgląd wierszy to nie lista obszarów, których nie ma już w wykazie
            page.evaluate("panel._registerKey = ''; panel._renderRegister()")
            self.assertEqual(page.locator("text=nie ma już w wykazie").count(), 0)
            lines = page.locator(".line:visible")
            self.assertEqual(lines.locator(".net").all_text_contents(), ["MeshCore", "Meshtastic"])
            self.assertIn("Poznań", lines.nth(1).text_content())
            self.assertIn("Dom · P1 · od razu", lines.nth(1).text_content())
            self.assertNotIn("3064", lines.nth(1).text_content())
            if os.environ.get("SHOTS"):
                page.screenshot(path=f"{os.environ['SHOTS']}/alerty_radio_{width}.png")

    def test_settings_on_phone(self):
        page = self.open(width=390)
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        page.locator(".secs.tight").wait_for()
        self.assertEqual(
            page.locator(".secs>button:visible").count(), 5
        )  # bez MeshCore
        self.assertEqual(page.locator(".secs>.in:visible").count(), 0)
        self.assertEqual(page.locator(".secs>button[aria-expanded=true]").count(), 0)
        page.locator(".secs>button", has_text="Dom").first.click()
        self.assertEqual(page.locator(".secs>.in:visible").count(), 1)


if __name__ == "__main__":
    unittest.main()
