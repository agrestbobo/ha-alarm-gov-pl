"""Strona „Alerty” w prawdziwej przeglądarce, z Home Assistantem na niby. Wymaga playwright."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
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
  callApi: async () => ({}),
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
        page.wait_for_function("window.ready && panel._used")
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
        notice.get_by_role("button", name="Pomiń").click()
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
            page.evaluate("""async () => {
              window.auto = { id: "7", alias: "Radio", mode: "parallel", use_blueprint: { path: "x/meshcore.yaml", input: {
                telefony: ["a"], zrodlo: "event.a", regiony: [{ kanal: "#poznan", region: "wlkp" }],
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
              panel._places = () => [["Poznań", "3064"], ["powiat poznański", "3021"], ["cała Polska", "PL"]].map(([name, teryt]) => ({ entity: `event.a${teryt}`, name, teryt }));
              panel._regions = [{ value: "wlkp", label: "wlkp (wielkopolskie)" }, { value: "pl", label: "pl (cała Polska)" }];
              panel._old = [];
              panel._tools = await import("/custom_components/alarm_gov_pl/frontend/formularz.js?v=1.2.3");
              panel._used = { telefon: [], dom: [], meshcore: ["automation.radio"] };
              return panel._loadRadio();
            }""")
            page.get_by_role("button", name="Ustawienia", exact=True).click()
            page.locator(".secs>button", has_text="Radio").click()
            self.assertFalse(page.get_by_role("button", name="+ Dodaj radio").is_visible())
            page.locator(".entry:visible .b").first.click()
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
            page.locator(".entry:visible .b").first.click()
            form.wait_for()
            page.evaluate("window.auto.use_blueprint.input.pary[1].poziomy = ['P1', 'P2', 'P3']")
            form.get_by_role("button", name="P3").click()
            form.get_by_role("button", name="Zapisz").click()
            page.locator(".kedit .why", has_text="Ktoś w tym czasie zmienił").wait_for()
            self.assertEqual(page.evaluate("window.posts.length"), 2)
            form.get_by_role("button", name="Anuluj").click()

            # Usunięcie pyta drugi raz
            page.locator(".entry:visible", has_text="Dom").locator(".b").click()
            form.get_by_role("button", name="Usuń wiersz").click()
            self.assertEqual(page.evaluate("window.posts.length"), 2)
            form.get_by_role("button", name="Na pewno usunąć?").click()
            form.wait_for(state="detached")
            self.assertEqual(page.evaluate("window.auto.use_blueprint.input.pary.map((row) => row.kanal)"), ["#poznan", "#Poznan"])

    def test_radio_rows(self):
        """Podgląd wierszy radiowych z oznaczeniem sieci."""
        for width in (1280, 390):
            page = self.open("mesh", width)
            page.evaluate("""async () => {
              answers["alarm_gov_pl/radio_rows"] = { queue: { state: "ok", since: null }, rows: [
                { id: "7", area: "powiat słupecki (3023)", net: "meshcore", channel: "#slupca", levels: ["P1", "P2"], how: "pytaj" },
                { id: "7", area: "Poznań (3064)", net: "meshtastic", channel: "Dom", levels: ["P1"], how: "od razu" }] };
              panel._checkSetup = async () => {};
              panel._old = [];
              panel._tools = await import("/custom_components/alarm_gov_pl/frontend/formularz.js?v=1.2.3");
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
            lines = page.locator(".entry:visible")
            self.assertEqual(lines.locator(".net").all_text_contents(), ["MeshCore", "Meshtastic"])
            self.assertIn("Poznań", lines.nth(1).text_content())
            self.assertIn("Dom · P1 · od razu", lines.nth(1).text_content())
            self.assertNotIn("3064", lines.nth(1).text_content())
            if os.environ.get("SHOTS"):
                page.screenshot(path=f"{os.environ['SHOTS']}/alerty_radio_{width}.png")

    # Home Assistant na niby: zapisane automatyzacje, obszary z integracji i telefony
    HOME = """async (autos) => {
      window.autos = autos; window.posts = [];
      const hass = panel._hass, entity = (id) => `automation.a${id}`;
      const place = (key, name, teryt) => {
        hass.devices[key] = { id: key, name: `Ostrzeżenia ${name}` };
        for (const id of [`event.${key}`, `sensor.${key}`]) hass.entities[id] = { platform: "alarm_gov_pl", entity_id: id, device_id: key };
        hass.states[`event.${key}`] = { state: "", attributes: {} };
        hass.states[`sensor.${key}`] = { state: "0", attributes: { alerts: [], teryt, history: [], acknowledgements: [] } };
      };
      window.place = place;
      delete hass.entities["sensor.a"]; delete hass.states["sensor.a"];
      place("poznan", "Poznań", "3064"); place("pcim", "Pcim", "1209042"); place("polska", "cała Polska", "PL");
      for (const [id, name] of [["tel1", "S26 Robert"], ["tel2", "S22 Agnieszka"]]) hass.devices[id] = { id, name, identifiers: [["mobile_app", id]] };
      for (const [id, name] of [["light.salon", "Salon"], ["light.kuchnia", "Kuchnia"], ["media_player.salon", "Głośnik w salonie"], ["switch.lampka", "Lampka"], ["tts.glos", "Głos"]]) hass.states[id] = { state: "off", attributes: { friendly_name: name } };
      const refresh = () => {
        for (const id of Object.keys(hass.states).filter((item) => item.startsWith("automation."))) delete hass.states[id];
        for (const [id, config] of Object.entries(window.autos)) hass.states[entity(id)] = { state: "on", attributes: { id, friendly_name: config.alias } };
      };
      refresh();
      hass.callApi = async (method, path, data) => {
        const id = path.split("/").at(-1);
        if (method === "GET") { if (!window.autos[id] || window.autos[id].yaml) throw { status_code: 404, body: { message: "brak" } }; return structuredClone(window.autos[id]); }
        await new Promise((done) => setTimeout(done, window.slow || 0));
        window.posts.push([method, id, structuredClone(data)]);
        if (method === "DELETE") delete window.autos[id]; else window.autos[id] = structuredClone(data);
        refresh(); return {};
      };
      const plain = hass.callWS, kinds = ["telefon", "dom", "meshcore"];
      const files = Object.fromEntries(await Promise.all(kinds.map(async (kind) => [kind, await (await fetch(`/custom_components/alarm_gov_pl/frontend/schematy/${kind}.yaml`)).text()])));
      const real = window.fetch;
      window.fetch = (url, ...rest) => { const kind = kinds.find((name) => String(url).includes(`/schematy/${name}`)); return kind ? Promise.resolve(new Response(files[kind])) : real(url, ...rest); };
      answers["alarm_gov_pl/areas"] = ["cała Polska (PL)", "województwo wielkopolskie (30)", "województwo małopolskie (12)", "Poznań (3064)", "powiat myślenicki (1209)"];
      answers["blueprint/list"] = Object.fromEntries(kinds.map((kind) => [`agrestbobo/${kind}.yaml`, { metadata: { description: /Wersja schematu: \\d+/.exec(files[kind])[0], input: {} } }]));
      window.helpers = [];
      hass.callWS = async (message) => {
        const own = (kind) => Object.entries(window.autos).filter(([, config]) => config.use_blueprint?.path === `agrestbobo/${kind}.yaml`);
        if (message.type === "search/related") return { automation: own(kinds.find((kind) => message.item_id.includes(kind))).map(([id]) => entity(id)) };
        if (message.type === "alarm_gov_pl/changed_by_hand") return Object.entries(window.autos).filter(([, config]) => config.hand).map(([id, config]) => ({ entity_id: entity(id), kind: config.hand }));
        if (message.type === "alarm_gov_pl/radio_rows") return { queue: { state: "ok", since: null }, rows: own("meshcore").flatMap(([id, config]) => (config.use_blueprint.input.pary || []).map((row, at) => ({ id, at, area: row.obszar, net: row.siec || "meshcore", channel: row.kanal, levels: row.poziomy, how: row.wysylanie, switches: config.use_blueprint.input.zrodlo ? null : Object.fromEntries(["powiat", "wojewodztwo", "kraj"].filter((name) => name in row).map((name) => [name, row[name]])) }))) };
        if (message.type === "input_text/create") { window.helpers.push(message); return { id: "pamiec" }; }
        if (message.type === "config/entity_registry/list") return [{ platform: "input_text", unique_id: "pamiec", entity_id: "input_text.pamiec_radia" }];
        return plain(message);
      };
      hass.states["select.meshcore_channel"] = { state: "x", attributes: { options: ["Public (0)", "#poznan (1)", "Rodzina (2)"] } };
      await panel._checkSetup();
    }"""
    THEME = ":root{--primary-color:#e8c268;--text-primary-color:#1b1b1b;--divider-color:#3f6450;--secondary-background-color:#234532;--card-background-color:#173024;--primary-background-color:#0f1f18;--primary-text-color:#e8f0eb;--secondary-text-color:#b3c6ba;color-scheme:dark}body{background:#0f1f18;color:#e8f0eb}"

    def home(self, autos, section, width=1280):
        page = self.open("mesh", width)
        page.evaluate(self.HOME, autos)
        page.get_by_role("button", name="Ustawienia", exact=True).click()
        page.locator(".secs>button", has_text=re.compile(f"^{section}")).click()
        return page

    def shot(self, page, name):
        if os.environ.get("SHOTS"):
            page.add_style_tag(content=self.THEME)
            page.screenshot(path=f"{os.environ['SHOTS']}/{name}.png", full_page=True)

    def test_new_phone(self):
        """Nowy telefon bez wychodzenia ze strony: imię, telefon, obszary z przełącznikami."""
        for width in (1280, 390):
            page = self.home({}, "Telefony", width)
            page.get_by_role("button", name="+ Dodaj telefon").click()
            form = page.locator(".fm")
            save = form.get_by_role("button", name="Zapisz")
            self.assertTrue(save.is_disabled())
            form.get_by_label("Imię").fill("Ala")
            form.get_by_role("button", name="+ Wybierz").first.click()
            form.get_by_role("checkbox", name="S26 Robert").check()
            self.assertTrue(save.is_disabled())  # brakuje obszaru
            form.get_by_label("Dodaj obszar").select_option(label="Pcim")
            text = form.text_content()
            for part in ("także dla powiatu, województwa i całej Polski", "Także ostrzeżenia dla:", "powiatu myślenickiego", "województwa małopolskiego", "całej Polski"):
                self.assertIn(part, text)
            self.assertNotIn("części", text)
            self.assertNotIn("Chodzi o Twoją okolicę", text)
            form.get_by_role("switch", name="województwa małopolskiego").uncheck()
            self.assertIn("także dla powiatu i całej Polski", form.text_content())
            self.shot(page, f"telefon_nowy_{width}")
            self.assertEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
            page.evaluate("window.slow = 400")
            save.click()
            form.get_by_role("status").get_by_text("Zapisuję w automatyzacji…").wait_for()
            form.wait_for(state="detached")
            method, _, saved = page.evaluate("window.posts[0]")
            self.assertEqual(saved, {"alias": "Ostrzeżenia na telefon: Ala", "description": "", "use_blueprint": {"path": "agrestbobo/telefon.yaml", "input": {
                "kto": "Ala", "telefony": ["tel1"], "obszary": [], "zasady": [{"obszar": "event.pcim", "powiat": True, "wojewodztwo": False, "kraj": True}]}}})
            self.assertIn("S26 Robert · Pcim · P1, P2", page.locator(".status").text_content())

    def test_old_phone(self):
        """Stare ustawienia zostają, dopóki ktoś nie przejdzie na nowe zasady. Cudze pola też."""
        old = {"1": {"alias": "telefon Robert", "mode": "parallel", "use_blueprint": {"path": "agrestbobo/telefon.yaml", "input": {
            "kto": "Robert", "telefony": ["tel1"], "obszary": ["event.poznan", "event.polska"], "poziomy": ["P1", "P2", "P3"], "akcje": [{"delay": 1}]}}},
            "2": {"alias": "Ręczna", "hand": "telefon"}, "3": {"alias": "Z pliku", "yaml": True, "use_blueprint": {"path": "agrestbobo/telefon.yaml"}}}
        page = self.home(old, "Telefony")
        self.assertIn("działa po staremu", page.locator(".status").first.text_content())
        self.assertIn("Zmieniona ręcznie", page.locator(".auto", has_text="Ręczna").text_content())
        self.assertIn("ustawiona w pliku", page.locator(".status", has_text="Z pliku").text_content())
        page.locator(".status", has_text="telefon Robert").click()
        form = page.locator(".fm")
        self.assertIn("Działa po staremu", form.text_content())
        self.assertIn("Masz tam już własne", form.text_content())
        form.get_by_role("button", name="P4").first.click()
        form.get_by_role("button", name="Zapisz").click()
        form.wait_for(state="detached")
        saved = page.evaluate("window.autos['1']")
        self.assertEqual(saved["mode"], "parallel")
        self.assertEqual(saved["use_blueprint"]["input"], {**old["1"]["use_blueprint"]["input"], "poziomy": ["P1", "P2", "P3", "P4"]})

        page.locator(".status", has_text="telefon Robert").click()
        form.get_by_role("button", name="Przejdź na nowe zasady").click()
        self.assertIn("tylko ostrzeżenia dla całej Polski", form.text_content())
        # Miasto nie ma mniejszych miejsc, kraj ma. Na początku wyłączone, a po włączeniu trafia do automatyzacji
        form.get_by_role("button", name="Poznań").click()
        self.assertEqual(form.get_by_role("switch", name="części").count(), 0)
        form.get_by_role("button", name="cała Polska").click()
        part = form.get_by_role("switch", name="części kraju")
        self.assertFalse(part.is_checked())
        part.check()
        self.assertIn("także dla części kraju", form.text_content())
        self.assertIn("bardzo dużo ostrzeżeń", form.text_content())
        self.shot(page, "telefon_czesc")
        # Ktoś zmienił ją w edytorze: nic nie nadpisujemy
        page.evaluate("window.autos['1'].use_blueprint.input.kto = 'Inny'")
        form.get_by_role("button", name="Zapisz").click()
        form.locator(".why", has_text="zmienił tę automatyzację").wait_for()
        form.get_by_role("button", name="Anuluj").click()
        page.locator(".status", has_text="telefon Robert").click()
        form.get_by_role("button", name="Przejdź na nowe zasady").click()
        form.get_by_role("button", name="cała Polska").click()
        form.get_by_role("switch", name="części kraju").check()
        self.shot(page, "telefon_zmiana")
        form.get_by_role("button", name="Zapisz").click()
        form.wait_for(state="detached")
        data = page.evaluate("window.autos['1'].use_blueprint.input")
        self.assertEqual((data["obszary"], data["zasady"]), ([], [{"obszar": "event.poznan", "wojewodztwo": True, "kraj": True}, {"obszar": "event.polska", "czesc": True}]))
        self.assertNotIn("działa po staremu", page.locator(".status").first.text_content())

        page.locator(".status", has_text="telefon Robert").click()
        form.get_by_role("button", name="Usuń", exact=True).click()
        self.assertIn("nie przyjdzie już żadne", form.text_content())
        form.get_by_role("button", name="Usuń", exact=True).click()
        form.wait_for(state="detached")
        self.assertEqual(page.evaluate("'1' in window.autos"), False)

    def test_home_alarm(self):
        """Alarm w domu: widać najważniejsze, głośniki i światła są zwinięte."""
        for width in (1280, 390):
            page = self.home({}, "Dom", width)
            page.get_by_role("button", name="+ Dodaj alarm").click()
            form = page.locator(".fm")
            form.get_by_label("Dodaj obszar").select_option(label="Poznań")
            for name in ("Głośniki", "Światła", "Ekrany", "Więcej ustawień"):
                self.assertEqual(form.locator(".fold>button", has_text=name).count(), 1)
            form.locator(".fold>button", has_text="Światła").click()
            form.get_by_role("button", name="+ Wybierz").first.click()
            form.get_by_role("checkbox", name="Salon", exact=True).check()
            self.assertEqual(form.get_by_label("Kolor P1").count(), 0)
            form.get_by_label("Kolory").select_option("wlasne")
            form.get_by_label("Kolor P1").fill("#112233")
            form.get_by_label("Kolor P1").dispatch_event("change")
            self.shot(page, f"dom_{width}")
            form.locator(".fold>button", has_text="Głośniki").click()
            form.get_by_label("Głośność").fill("80")
            form.get_by_role("button", name="Zapisz").click()
            form.wait_for(state="detached")
            data = page.evaluate("window.posts[0][2]")
            self.assertEqual(data["alias"], "Alarm w domu")
            self.assertEqual(data["use_blueprint"]["input"], {"zasady": [{"obszar": "event.poznan", "wojewodztwo": True, "kraj": True}], "obszary": [],
                "swiatla": ["light.salon"], "kolory": "wlasne", "kolor_p1": [17, 34, 51], "glosnosc": 80})

    def test_new_radio(self):
        """Pierwsze radio: telefony i potwierdzenie, pamięć tworzy się sama, potem wiersz z przełącznikami."""
        for width in (1280, 390):
            page = self.home({}, "Radio", width)
            page.get_by_role("button", name="+ Dodaj radio").click()
            form = page.locator(".fm")
            self.assertEqual(form.get_by_label("Nadaje węzeł MeshCore").count(), 0)
            form.get_by_role("button", name="+ Wybierz").click()
            form.get_by_role("checkbox", name="S26 Robert").check()
            form.get_by_role("switch", name="Sprawdziłem, nikt inny").check()
            form.get_by_role("button", name="Zapisz").click()
            row = page.locator(".kedit")
            row.wait_for()
            data = page.evaluate("window.posts[0][2].use_blueprint.input")
            self.assertEqual(data, {"telefony": ["tel1"], "gotowe": True, "pary": [], "lista_kanalow": ["select.meshcore_channel"], "pamiec": "input_text.pamiec_radia"})
            self.assertEqual(page.evaluate("window.helpers.length"), 1)
            self.assertEqual(row.get_by_label("Obszar", exact=True).locator("option").all_text_contents(), ["wybierz", "Pcim", "Poznań", "cała Polska", "inny, dodam go w integracji…"])
            row.get_by_label("Obszar", exact=True).select_option(label="cała Polska")
            row.get_by_role("switch", name="części kraju").check()
            self.shot(page, f"radio_czesc_{width}")
            # Przełącznik nie zostaje po zmianie obszaru
            row.get_by_label("Obszar", exact=True).select_option(label="Poznań")
            row.get_by_role("switch", name="całej Polski").uncheck()
            row.get_by_label("Kanał").select_option(label="Rodzina")
            self.shot(page, f"radio_wiersz_{width}")
            page.evaluate("window.slow = 400")
            row.get_by_role("button", name="Zapisz").click()
            page.get_by_role("status").get_by_text("Zapisuję w automatyzacji…").wait_for()
            self.assertTrue(page.get_by_role("button", name="Dodaj wiersz").is_disabled())
            entry = page.locator(".entry .b")
            entry.wait_for()
            self.assertEqual(page.evaluate("Object.values(window.autos)[0].use_blueprint.input.pary"), [{"obszar": "Poznań (3064)", "siec": "meshcore", "kanal": "Rodzina", "poziomy": ["P1"], "wysylanie": "pytaj", "minuty": 2, "wojewodztwo": True, "kraj": False}])
            self.assertIn("także dla województwa", page.locator(".entry").text_content())
            self.shot(page, f"radio_{width}")

    def test_radio_new_rules(self):
        """Przejście na nowe zasady dopiero, gdy wszystkie obszary są w integracji."""
        page = self.home({"7": {"alias": "Radio", "use_blueprint": {"path": "agrestbobo/meshcore.yaml", "input": {"telefony": ["tel1"], "zrodlo": "event.polska", "pamiec": "input_text.x", "pary": [
            {"obszar": "województwo wielkopolskie (30)", "kanal": "#wlkp", "poziomy": ["P1"], "wysylanie": "pytaj"},
            {"obszar": "Poznań (3064)", "kanal": "#poznan", "poziomy": ["P1"], "wysylanie": "pytaj"}]}}}}, "Radio")
        box = page.locator(".st-box", has_text="Działa po staremu")
        self.assertIn("Nie ma w integracji: województwo wielkopolskie.", box.text_content())
        button = box.get_by_role("button", name="Przejdź na nowe zasady")
        self.assertTrue(button.is_disabled())
        self.shot(page, "radio_stare")
        page.evaluate("place('wlkp', 'województwo wielkopolskie', '30'); panel._renderSetup()")
        button.click()
        box.wait_for(state="detached")
        data = page.evaluate("window.autos['7'].use_blueprint.input")
        self.assertEqual(data["zrodlo"], "")
        self.assertEqual(data["pary"][0], {"obszar": "województwo wielkopolskie (30)", "kanal": "#wlkp", "poziomy": ["P1"], "wysylanie": "pytaj", "kraj": True})
        self.assertEqual(data["lista_kanalow"], ["select.meshcore_channel"])
        # Obszar usunięty z integracji
        page.evaluate("for (const id of ['event.wlkp', 'sensor.wlkp']) { delete panel._hass.entities[id]; } panel._renderSetup()")
        self.assertIn("nie ma w integracji", page.locator(".entry").first.text_content())

    def test_radio_swaps_missing_area(self):
        """Przy starych zasadach też widać tylko obszary z integracji, a zamiana w wierszu odblokowuje przejście."""
        page = self.home({"7": {"alias": "Radio", "use_blueprint": {"path": "agrestbobo/meshcore.yaml", "input": {"telefony": ["tel1"], "zrodlo": "event.polska", "pamiec": "input_text.x", "pary": [
            {"obszar": "województwo wielkopolskie (30)", "kanal": "#wlkp", "poziomy": ["P1"], "wysylanie": "pytaj"}]}}}}, "Radio")
        box = page.locator(".st-box", has_text="Działa po staremu")
        button = box.get_by_role("button", name="Przejdź na nowe zasady")
        # Zamiana na obszar z integracji, bez wpisywania kodu i jeszcze bez przełączników
        page.locator(".entry .b").first.click()
        row = page.locator(".kedit")
        row.wait_for()
        area = row.get_by_label("Obszar", exact=True)
        self.assertEqual(area.locator("option").all_text_contents(), ["wybierz", "Pcim", "Poznań", "cała Polska", "województwo wielkopolskie (30), nie ma go w integracji", "inny, dodam go w integracji…"])
        area.select_option(label="Pcim")
        self.assertEqual(row.get_by_role("switch").count(), 0)
        row.get_by_role("button", name="Zapisz").click()
        page.locator(".entry", has_text="Pcim").wait_for()
        data = page.evaluate("window.autos['7'].use_blueprint.input")
        self.assertEqual((data["zrodlo"], data["pary"][0]["obszar"], "powiat" in data["pary"][0]), ("event.polska", "Pcim (1209042)", False))
        button.click()
        box.wait_for(state="detached")
        data = page.evaluate("window.autos['7'].use_blueprint.input")
        self.assertEqual((data["zrodlo"], data["pary"][0]["powiat"], data["pary"][0]["kraj"]), ("", True, True))

    def test_map_shows_one_warning(self):
        """Pod myszą albo po rozwinięciu palcem na mapie jest tylko jeden wpis. Nowe ostrzeżenie przywraca trwające."""
        for width in (1280, 390):
            page = self.open("", width)
            page.evaluate("""() => {
              const sent = (days) => new Date(Date.now() - days * 864e5).toISOString();
              const hass = panel._hass, alert = (identifier, priority, headline, area, county_codes, days) => ({ identifier, priority, headline, area, county_codes, whole_codes: [], voivodeship_codes: [...new Set(county_codes.map((c) => c.slice(0, 2)))], sent: sent(days), status: "expired" });
              const put = (id, key, attributes) => { hass.entities[id] = { platform: "alarm_gov_pl", entity_id: id, device_id: "d", translation_key: key }; hass.states[id] = { state: "1", attributes }; };
              window.live = [{ ...alert("trwa", "P2", "Oblodzenie", "Poznań, powiat poznański", ["3064", "3021"], 0), status: "active" }];
              window.put = () => { put("sensor.a", "active", { alerts: window.live }); put("sensor.h", "history", { history: [alert("wiatr", "P3", "Silny wiatr", "powiat (miasto) Jelenia Góra, powiat kamiennogórski", ["0261", "0207", "1801", "1821", "2417"], 1)] }); put("sensor.c", "connection", { teryt: "PL" }); panel._map.hass = { ...hass }; };
              window.put();
            }""")
            card = page.locator("alarm-gov-pl-kraj")
            entry = card.locator("details", has_text="Silny wiatr")
            entry.wait_for()
            card.locator("svg path.county.on").first.wait_for(state="attached")
            self.assertNotIn("0", [text.strip() for text in card.locator("ha-card").evaluate("(card) => [...card.childNodes].filter((node) => node.nodeType === 3).map((node) => node.data)")])
            self.assertIn("5 powiatów w 3 województwach", entry.text_content())
            self.assertEqual(card.locator(".mark").count(), 0)
            if width == 1280:
                entry.hover()
                self.assertEqual(card.locator(".mark path.here").count(), 5)
                self.assertEqual(card.locator(".only button").count(), 0)
                self.shot(page, "mapa_wpis")
                page.mouse.move(5, 5)
                self.assertEqual(card.locator(".mark").count(), 0)
                continue
            entry.locator("summary").dispatch_event("click", {"pointerType": "touch"})
            self.assertEqual(card.locator(".mark path.here").count(), 5)
            self.assertIn("Na mapie: Silny wiatr", card.locator(".only").text_content())
            self.shot(page, "mapa_telefon")
            card.get_by_role("button", name="Wróć do trwających").click()
            self.assertEqual((card.locator(".mark").count(), card.locator(".only").text_content()), (0, ""))
            card.get_by_role("button", name="Pokaż na mapie").last.click()
            page.mouse.move(1, 1)
            self.assertEqual(card.locator(".mark").count(), 1)
            page.evaluate("window.live = [...window.live, { ...window.live[0], identifier: 'nowe' }]; window.put()")
            self.assertEqual(card.locator(".mark").count(), 0)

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
