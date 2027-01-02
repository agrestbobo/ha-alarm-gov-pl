// Widok „Alerty” nieoficjalnej integracji alarm.gov.pl. Bez zewnętrznych bibliotek.
const BLUEPRINTS = {
  telefon: "agrestbobo/telefon.yaml",
  dom: "agrestbobo/dom.yaml",
  meshcore: "agrestbobo/meshcore.yaml",
};
const OFF_WARNINGS = {
  telefon: "Na ten telefon nie przyjdzie nawet P1.",
  dom: "Syrena i światła nie włączą się nawet przy P1.",
  meshcore: "Ostrzeżenia nie pójdą na żaden kanał.",
};
const BLUEPRINT_NAMES = {
  telefon: "Ostrzeżenia dla Polski – na telefon",
  dom: "Ostrzeżenia dla Polski – alarm w domu",
  meshcore: "Ostrzeżenia dla Polski – na kanały radiowe",
};
// Bez tego pliku zakładka Mapa i alarmy muszą działać dalej
const { sections, SECTIONS_CSS = "" } = await import(new URL(`sekcje.js${new URL(import.meta.url).search}`, import.meta.url).href).catch(() => ({}));
const { onAgain } = await import(new URL(`adres.js${new URL(import.meta.url).search}`, import.meta.url).href).catch(() => ({}));
const { STYLE_CSS = "", paint } = await import(new URL(`styl.js${new URL(import.meta.url).search}`, import.meta.url).href).catch(() => ({}));
const load = (name) => import(new URL(`${name}.js${new URL(import.meta.url).search}`, import.meta.url).href);
const OWN_STORE = "alarm-gov-pl-wlasna-automatyzacja";
const OFF_STORE = "alarm-gov-pl-celowo-wylaczone";
const LISTS_STORE = "alarm-gov-pl-listy-bez-zmian";
const ACCOUNT = "alarm_gov_pl"; // schowane komunikaty, pamiętane na koncie, więc wspólne dla telefonu i komputera
const schemaVersion = (text) => Number(/Wersja schematu: (\d+)/.exec(text || "")?.[1] || 0);
// Listy w schemacie MeshCore: linia po takim komentarzu dostaje aktualne obszary i kanały
const fillList = (yaml, name, options) =>
  yaml.replace(new RegExp(`(# lista: ${name}\\n\\s*options: ).*`, "g"), (_, start) => start + JSON.stringify(options));
const nodeChannels = (states) => [...new Set(Object.entries(states)
  .filter(([id, state]) => id.startsWith("select.") && id.includes("meshcore") && Array.isArray(state.attributes.options))
  .flatMap(([, state]) => state.attributes.options)
  .map((option) => /^(.+) \(\d{1,3}\)$/.exec(option)?.[1])
  .filter((name) => name && name !== "(unused)"))];
const listsOf = (metadata) => {
  const fields = metadata?.input?.pary?.selector?.object?.fields || {};
  return JSON.stringify([fields.obszar?.selector?.select?.options, fields.kanal?.selector?.select?.options]);
};
const BASE = import.meta.url;
const areaSize = (teryt) => (teryt === "PL" ? 9 : 8 - (teryt || "").length);
const BLUEPRINT_URL = "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/blueprints/automation/alarm_gov_pl/";
const DOCS_URL = "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/docs/";
const TAB_OF = { map: "Mapa", history: "Historia", settings: "Ustawienia" };
const LEVELS = {
  P1: ["alarm", "#e53935"],
  P2: ["ostrzeżenie", "#fb8c00"],
  P3: ["uwaga", "#fbc02d"],
  P4: ["informacja", "#1e88e5"],
};
const STATUS = { active: "trwa", cancelled: "odwołane", updated: "zastąpione nowszym", expired: "zakończone" };
const HAZARDS = {
  "MET-BURZA": "burza", "MET-WIATR": "silny wiatr", "MET-UPAL": "upał", "HYD-POWODZ": "powódź",
  "FIRE-LAS": "pożar lasu", "FIRE-BUDYNEK": "pożar obiektu", "CBRNE-CHEM": "zagrożenie chemiczne",
  "CBRNE-RAD": "zagrożenie radiacyjne", "HEALTH-EPID": "zagrożenie epidemiczne",
  "ENV-POWIETRZE": "zanieczyszczenie powietrza", "INFRA-ENERGIA": "awaria energetyczna",
  "INFRA-WODA": "awaria wodociągów", "TRANSPORT-DROGA": "utrudnienia na drogach",
  "SECURITY-TERROR": "zagrożenie terrorystyczne", "SECURITY-MIL": "zagrożenie militarne",
  "SECURITY-AIR": "zagrożenie z powietrza", "RESCUE-EWAK": "ewakuacja", "OTHER-ALARM": "inne",
};
const STORE = "alarm-gov-pl-filtry";
const DEFAULTS = { text: "", levels: ["P1", "P2", "P3", "P4"], status: "", area: "", hazard: "", days: "", exercises: true };

const CSS = `
:host{display:block;min-height:100vh;scroll-margin-top:var(--safe-area-inset-top,0px);background:var(--primary-background-color);color:var(--primary-text-color);font-family:var(--ha-font-family-body,Roboto,sans-serif)}
header{display:flex;flex-wrap:wrap;align-items:center;gap:0 12px;min-height:56px;padding:0 12px;background:var(--app-header-background-color,var(--primary-color));color:var(--app-header-text-color,#fff);position:sticky;top:var(--safe-area-inset-top,0px);z-index:2}
/* Pod paskiem telefonu z godziną: przewijana treść nie może tam przeświecać */
header::before{content:"";position:absolute;left:0;right:0;bottom:100%;height:var(--safe-area-inset-top,0px);background:inherit}
header h1{font-size:20px;font-weight:400;margin:0 8px 0 4px}
nav{display:flex;flex:1;gap:4px;align-self:stretch}
nav button{font:inherit;font-size:14px;font-weight:500;color:inherit;opacity:.75;background:none;border:0;border-bottom:3px solid transparent;border-top:3px solid transparent;padding:0 16px;min-height:48px;cursor:pointer}
nav button[aria-selected=true]{opacity:1;border-bottom-color:currentColor;background:var(--st-tab);border-radius:10px 10px 0 0;color:var(--st-mark,inherit)}
.narrow header h1{flex:1}.narrow nav{order:9;flex:0 0 100%}.narrow nav button{flex:1;padding:0 4px}
.menu{display:none;align-items:center;justify-content:center;background:none;border:0;color:inherit;padding:8px;min-width:44px;min-height:44px;cursor:pointer}.menu svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.narrow .menu{display:flex}
[hidden]{display:none!important}
main{max-width:1400px;margin:0 auto;padding:16px;display:grid;gap:16px}
.narrow main{padding:8px;gap:8px}
.tab{display:grid;gap:16px;grid-template-columns:minmax(0,1fr);align-items:start}.narrow .tab{gap:8px}
.mine{padding:14px 16px;border-width:1px}.mine.on{border-width:2px}
.lead{display:flex;flex-wrap:wrap;align-items:center;gap:12px}.lead+.lead{margin-top:14px}
.sign{flex:none;width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center}.sign svg{width:26px;height:26px;fill:currentColor}
.what{flex:1;min-width:200px}.what b{font-size:18px;font-weight:500;line-height:1.35;display:block}.what .do{margin-top:4px;white-space:pre-line;overflow-wrap:anywhere}
.lead .b{min-height:44px;padding:10px 18px}.lead .b.quiet{background:#c62828;color:#fff;border:0;font-weight:600}
.own{display:grid;gap:4px;margin-top:14px;text-align:center}.own button.b{min-height:56px;font-size:18px;font-weight:600;border:0;background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff))}
.hushed{margin:-4px 0 8px 18px;font-size:13px;color:var(--secondary-text-color)}.hushed button{font:inherit;color:var(--primary-color);background:none;border:0;padding:6px 4px;text-decoration:underline;cursor:pointer}
.foot{display:flex;flex-wrap:wrap;align-items:center;gap:8px 20px;border-top:1px solid var(--divider-color);margin-top:14px;padding-top:10px;font-size:14px}
.foot button{font:inherit;color:inherit;background:none;border:0;padding:6px 0;cursor:pointer;min-height:36px}.foot button.cog{margin-left:auto;color:var(--primary-color)}
.number{display:inline-flex;align-items:center;justify-content:center;min-width:24px;height:24px;border-radius:12px;padding:0 7px;box-sizing:border-box;font-size:13px;font-weight:600;margin-left:6px}
.rest{padding-top:6px}
.set{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:44px}.set span{min-width:0}.set select,.set input[type=time]{width:auto;max-width:60%}
.set.tall{display:grid;align-content:start;justify-content:stretch;gap:6px;padding:8px 0}.set.tall select{width:100%;max-width:none}
input[type=time]{font:inherit;font-size:14px;padding:8px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color)}
input[type=range]{width:100%;height:28px;margin:0;accent-color:var(--primary-color)}
.sw{appearance:none;flex:none;margin:0;width:46px;height:26px;border-radius:13px;cursor:pointer;background:radial-gradient(circle at 13px 13px,#fff 9px,transparent 10px),var(--disabled-text-color,#888)}
.sw:checked{background:radial-gradient(circle at 33px 13px,#fff 9px,transparent 10px),var(--primary-color)}
.forms{display:grid;gap:16px;align-items:start;margin-top:12px;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr))}.forms .colors{margin:8px 0}
.col{display:grid;gap:16px;min-width:0}.narrow .col{gap:8px}
.card{background:var(--ha-card-background,var(--card-background-color));border-radius:var(--ha-card-border-radius,12px);border:1px solid var(--ha-card-border-color,var(--divider-color));padding:16px;min-width:0}
h2{font-size:20px;font-weight:700;line-height:1.3;margin:0 0 12px}
.row{display:flex;align-items:baseline;gap:10px;padding:6px 0;line-height:1.35}
.dot{flex:none;width:12px;height:12px;border-radius:50%;align-self:flex-start;margin-top:4px}
.muted{color:var(--secondary-text-color);font-size:14px}
.item b{font-weight:500}
.entry{display:flex;align-items:center;gap:12px;border:1px solid var(--divider-color);border-radius:12px;padding:10px 14px}.entry.new{border:2px solid var(--primary-color)}.entry .what2{flex:1;min-width:0;overflow-wrap:anywhere}.entry .b{min-height:44px;padding:8px 16px}.bad{color:var(--st-bad,#e53935);font-size:14px}.bad:empty{display:none}button.b:disabled{opacity:.5;cursor:default}.in .st-box+.st-box{margin-top:16px}.hand{flex:1;min-width:0;opacity:.75}.status>span:nth-child(2){flex:1;min-width:0}
.btns{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.link{display:flex;align-items:center;gap:10px;margin:12px 0;padding:10px 14px;border:1px solid var(--divider-color);border-radius:12px}.link>.dot{align-self:center;margin:0}.link>.dot+span{flex:1;min-width:0}.link b,.link .muted{display:block}
.lines{display:grid;margin-bottom:10px}.line{display:flex;align-items:center;gap:10px;min-height:52px;padding:8px 0;font:inherit;text-align:left;color:inherit;background:none;border:0;border-bottom:1px solid var(--divider-color);cursor:pointer}.line>:first-child{flex:1;min-width:0;overflow-wrap:anywhere}.line .muted{display:block}
.net{display:inline-block;margin-left:6px;border:1px solid;border-radius:7px;padding:0 6px;font-size:11.5px;line-height:17px;font-weight:600;white-space:nowrap}.net.meshcore{color:color-mix(in srgb,#2196f3 55%,var(--primary-text-color))}.net.meshtastic{color:color-mix(in srgb,#2eaf57 55%,var(--primary-text-color))}
button.b,a.b{font:inherit;font-size:14px;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:10px;padding:10px;cursor:pointer;text-align:center;text-decoration:none;box-sizing:border-box}
button.b:hover,a.b:hover{border-color:var(--primary-color)}
.wide{grid-column:1/-1}
.group{padding:12px 0;border-top:1px solid var(--divider-color)}.group:first-of-type{border-top:0;padding-top:0}.group b{font-weight:500}.group .btns{margin-top:8px}.card>.btns+.group{border-top:0}.status{display:flex;align-items:flex-start;gap:8px;width:100%;padding:6px 0;font:inherit;font-size:14px;text-align:left;color:var(--primary-text-color);background:none;border:0;cursor:pointer}.status b{font-weight:600}.status .dot{margin-top:4px;flex:none}.auto{display:flex;align-items:center;gap:12px;min-height:44px}.auto .status{flex:1;min-width:0;overflow-wrap:anywhere}.ask{padding:2px 0 12px 20px}.setup:not([hidden]){display:grid;gap:16px}.notice{border:2px solid var(--warning-color,#ffa600)}.colors{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}.colors label{display:flex;align-items:center;gap:8px;font-size:14px;cursor:pointer}.colors input[type=checkbox]{width:20px;height:20px;margin:0;flex:none;accent-color:var(--primary-color)}.colors input[type=color]{width:40px;height:32px;padding:2px;border:1px solid var(--divider-color);border-radius:8px;background:none;cursor:pointer;flex:none}
.filters{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-bottom:12px}
.filters label{display:grid;gap:4px;font-size:12px;color:var(--secondary-text-color);min-width:0}
select,input[type=search]{font:inherit;font-size:14px;width:100%;box-sizing:border-box;padding:9px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color)}
select:disabled{opacity:.6;cursor:default}
option{background:var(--card-background-color);color:var(--primary-text-color)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;align-items:center}
.chip{font:inherit;font-size:14px;border:1px solid var(--divider-color);background:none;color:var(--secondary-text-color);border-radius:16px;padding:6px 12px;cursor:pointer}
.chip[aria-pressed=true]{color:var(--st-on-primary,var(--text-primary-color,#fff));background:var(--primary-color);border-color:var(--primary-color);font-weight:500}
details.item{border-top:1px solid var(--divider-color);padding:10px 0}
summary{cursor:pointer;list-style:none;display:flex;gap:10px;line-height:1.4}
summary::-webkit-details-marker{display:none}
.full{white-space:pre-line;padding:10px 0 4px 22px;line-height:1.45}
:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}`;

const el = (tag, props = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "style" || key.startsWith("aria-")) node.setAttribute(key, value);
    else node[key] = value;
  }
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
};
// Część ustawień w ramce, tytuł na pasku
const box = (title, ...nodes) => el("section", { className: "st-box" }, el("h3", { className: "st-bar" }, title), ...nodes);
const color = (level) => (LEVELS[level] || [0, "#e53935"])[1];
const when = (iso) => {
  const date = new Date(iso);
  const days = Math.round((new Date(date).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
  const name = { "-1": "wczoraj, ", 0: "dziś, ", 1: "jutro, " }[days] || "";
  return `${name}${date.toLocaleDateString("pl", { day: "2-digit", month: "2-digit" })}, ${date.toLocaleTimeString("pl", { hour: "2-digit", minute: "2-digit" })}`;
};
const ICONS = {
  calm: "M12 1 3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4m-2 16-4-4 1.41-1.41L10 14.17l6.59-6.59L18 9l-8 8",
  alert: "M13 14h-2V9h2m0 9h-2v-2h2M1 21h22L12 2 1 21",
  unknown: "M11 18h2v-2h-2m1-14A10 10 0 1 0 22 12 10 10 0 0 0 12 2m0 18a8 8 0 1 1 8-8 8 8 0 0 1-8 8m0-14a4 4 0 0 0-4 4h2a2 2 0 1 1 4 0c0 2-3 1.75-3 5h2c0-2.25 3-2.5 3-5a4 4 0 0 0-4-4",
};
const inkOn = (tint) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(tint.slice(i, i + 2), 16));
  return r * 299 + g * 587 + b * 114 > 150000 ? "#000" : "#fff";
};
// „do dziś, 26.12, 22:45 (jeszcze 3 godz.)”
const lasts = ({ expires }) => {
  if (!expires) return "do odwołania";
  const left = Math.round((Date.parse(expires) - Date.now()) / 6e4);
  const time = left <= 0 ? "" : left < 60 ? ` (jeszcze ${left} min)` : left < 1440 ? ` (jeszcze ${Math.round(left / 60)} godz.)` : "";
  return `do ${when(expires).replace("jutro", "jutra")}${time}`;
};
const shortArea = (text) => {
  const area = text || "";
  const cut = area.indexOf(" (");
  if (area.length <= 60 || cut < 0) return area;
  return `${area.slice(0, cut)} (obszary: ${area.split(",").length})`;
};

class AlarmGovPlPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._limit = 30;
    this._details = {};
    this._open = new Set();
    try {
      this._filter = { ...DEFAULTS, ...JSON.parse(localStorage.getItem(STORE) || "{}") };
    } catch (err) {
      this._filter = { ...DEFAULTS };
    }
  }

  // Home Assistant tworzy widok, zanim ten plik się wczyta do końca. Dane czekają wtedy obok setterów i bez tego strona byłaby pusta
  connectedCallback() {
    for (const key of ["narrow", "hass"]) if (Object.hasOwn(this, key)) { const value = this[key]; delete this[key]; this[key] = value; }
    this._quiet ??= onAgain?.(() => this._tabs && this._show("Mapa"));
  }

  disconnectedCallback() {
    this._quiet?.();
    this._quiet = null;
  }

  set narrow(value) {
    this._narrow = value;
    this._root?.classList.toggle("narrow", !!value);
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (hass.themes !== this._themes) { this._themes = hass.themes; requestAnimationFrame(() => paint?.(this)); }
    if (this._used && this._setupState() !== this._shownState) this._renderSetup();
    this._showMeshcore();
    if (this._mapReady) this._map.hass = hass;
    const states = this._ids().map((id) => hass.states[id]);
    if (!first && states.length === this._last?.length && states.every((s, i) => s === this._last[i])) return;
    this._last = states;
    if (first) { this._build(); this._loadColors(); this._loadScreens(); this._loadSilence(); this._loadMine(); this._loadHousehold(); this._loadRows(); if (this._hass.user?.is_admin) { this._loadCopies(); this._loadUsage(); this._loadPace(); } this._checkSetup(); }
    this._renderNow();
    this._renderAreas();
    this._renderRegister();
    this._renderHistory();
  }

  _ids() {
    return Object.values(this._hass.entities)
      .filter((entity) => entity.platform === "alarm_gov_pl")
      .map((entity) => entity.entity_id);
  }

  // Każde urządzenie to jeden obszar; encje rozpoznajemy po atrybutach, nie po nazwach
  _areas() {
    const areas = {};
    for (const id of this._ids()) {
      const device = this._hass.entities[id].device_id;
      if (!device) continue;
      const info = this._hass.devices[device] || {};
      areas[device] ??= {
        name: (info.name_by_user || info.name || "").replace(/^Ostrzeżenia /, ""), teryt: "",
        alerts: null, history: [], acks: [],
      };
      const attrs = this._hass.states[id]?.attributes || {};
      if (attrs.alerts) areas[device].alerts = attrs.alerts;
      if (attrs.teryt) areas[device].teryt = attrs.teryt;
      if (attrs.history) areas[device].history = attrs.history;
      if (attrs.acknowledgements) areas[device].acks = attrs.acknowledgements;
    }
    return Object.values(areas).sort((a, b) => a.name.localeCompare(b.name, "pl"));
  }

  _build() {
    this._now = el("section", { className: "card mine" });
    this._mineBox = el("section", { className: "card", hidden: true });
    this._round = el("section", { className: "card mine on", hidden: true });
    this._safety = el("div");
    this._drill = el("div");
    this._persons = el("div");
    this._setup = el("div", { className: "setup", hidden: true });
    this._register = el("div", { className: "setup", hidden: true });
    this._status = { telefon: el("div"), dom: el("div"), meshcore: el("div") };
    this._acks = el("div");
    this._list = el("div");
    this._count = el("span", { className: "muted" });
    this._filters = el("div", { className: "filters" });
    this._chips = el("div", { className: "chips" });
    this._colors = el("div", { className: "colors" });
    this._screens = el("div", { className: "colors" });
    this._copies = el("div", { className: "btns" });
    this._silencers = el("div", { className: "colors" });
    const admin = this._hass.user?.is_admin;
    const test = (level) => {
      const button = el("button", { className: "b", onclick: () => this._during(button, "Wysyłam próbę…", () => this._test(level)) }, `Próba ${level}`);
      return button;
    };
    const add = (kind, name) => (this._adders[kind] = el("button", { className: "b wide", type: "button", onclick: () => this._editAuto(kind, null) }, name));
    this._adders = {};
    const group = (title, text, status, ...buttons) =>
      box(title, el("div", { className: "muted" }, text), status,
        el("div", { className: "btns" }, ...buttons));
    this._root = el("div", { className: this._narrow ? "narrow" : "" },
      el("header", {},
        el("button", { className: "menu", title: "Menu", "aria-label": "Menu", onclick: () =>
          this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })) }),
        this._title = el("h1", {}, "Alerty"),
        this._nav = el("nav", { "aria-label": "Zakładki" }),
        this._helpButton = el("button", { className: "help-button", onclick: () => this._toggleHelp() }, "? Pomoc")),
      this._main = el("main", {}, this._register, this._setup));
    this._root.querySelector(".menu").innerHTML = '<svg viewBox="0 0 24 24"><path d="M4 6h16M4 12h16M4 18h16"/></svg>';
    this._map = document.createElement("alarm-gov-pl-kraj");
    this._tabs = { Mapa: el("div", { className: "tab" }, this._round, this._now, this._mineBox, this._map) };
    this._map.addEventListener("alarm-gov-pl-dzwoni", (ev) => { this._rings = ev.detail; this._renderNow(); });
    this._map.addEventListener("alarm-gov-pl-telefon", (ev) => { this._phoneRings = ev.detail; this._renderNow(); });
    if (admin) {
      const part = (name, text, ...nodes) => box(name, text && el("div", { className: "muted" }, text), ...nodes);
      const wide = (name, onclick) => el("div", { className: "btns" }, el("button", { className: "b wide", onclick }, name));
      const items = [
        { id: "telefony", name: "Telefony", body: [
          group("Telefony", "Kto dostaje ostrzeżenia, o jakich poziomach i jak głośno. Jedna automatyzacja na osobę.", this._status.telefon,
            add("telefon", "+ Dodaj telefon")),
          group("Dźwięk syreny w telefonie", "Android wybiera dźwięk sam, ustawia się go raz.", null,
            el("a", { className: "b", href: "/alarm_gov_pl/syrena.mp3", download: "syrena.mp3" }, "Pobierz dźwięk"),
            el("button", { className: "b", type: "button", onclick: () => this._explain("syrena") }, "Instrukcja"),
            this._ownTry = el("button", { className: "b", type: "button", onclick: () => this._during(this._ownTry, "Wysyłam próbę…", () => this._tryOwn()) }, "Próba na moim telefonie")),
          this._acks] },
        { id: "dom", name: "Dom", body: [
          group("Alarm w domu", "Syrena na głośnikach, kolorowe światła i czytanie na głos. Jedna automatyzacja na dom.", this._status.dom,
            add("dom", "+ Dodaj alarm")),
          part("Plansza na ekranach", "Przy alarmie w domu zasłoni cały ekran wszędzie, gdzie wybrane konto ma otwartego Home Assistanta, np. na tablecie na ścianie.",
            this._screens, wide("Pokaż próbną planszę (bez syreny)", () => this._sampleBoard())),
          part("Kto może wyciszyć alarm", "Zaznaczone konta mają przycisk „Wycisz alarm w domu” na zakładce Mapa, a podczas alarmu także na karcie z mapą. Nowe konta mają go od razu, administrator zawsze. „Potwierdzam” na własnym telefonie działa zawsze.",
            this._silencers)] },
        { id: "czytanie", name: "Czytanie na głos", body: [this._pace = el("div")] },
        { id: "meshcore", name: "Radio", body: [
          group("Radio", "Ostrzeżenia na kanały MeshCore i Meshtastic. Na publiczne po pytaniu na telefonie, na prywatne także od razu. Na jednym kanale publicznym powinna nadawać jedna osoba, więc najpierw zapytaj na nim albo poobserwuj, czy ktoś już to robi.", el("div", {}, this._link = el("div", { className: "link", hidden: true }), this._status.meshcore),
            add("meshcore", "+ Dodaj radio")),
          this._radio = el("div")] },
        { id: "domownicy", name: "Czy jesteś bezpieczny?", body: [this._safety, this._drill, this._persons] },
        { id: "integracja", name: "Integracja", body: [
          part("Obszary i opcje", "Które powiaty i województwa obserwować, jak często sprawdzać, ćwiczenia i historia.",
            wide("Otwórz", () => this._go("/config/integrations/integration/alarm_gov_pl"))),
          part("Kolory poziomów", "Dla tego widoku, karty na dashboardzie i powiadomień na telefon. Światła też je przejmują, chyba że w ustawieniach alarmu w domu wybierzesz własne.",
            this._colors, wide("Przywróć domyślne", () => this._saveColors({}))),
          part("Kopia ustawień", "Przed każdą nową wersją integracja sama zachowuje opcje obszarów, kolory, wybrane konta, czytanie na głos, „Moją okolicę i podróże” i „Czy jesteś bezpieczny?”. Trzyma dwie ostatnie kopie. Ustawienia telefonów, alarmu w domu i radia są w automatyzacjach, aktualizacja ich nie zmienia.",
            this._copies),
          this._usage = el("div"),
          el("div", { className: "group muted" },
            "Integracja nieoficjalna. Nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA. Źródło: ",
            el("a", { href: "https://alarm.gov.pl", target: "_blank", rel: "noopener", style: "color:var(--primary-color)" }, "alarm.gov.pl"))] },
      ];
      this._sections = sections?.(items, { ask: { help: this._askable(), key: "settings", name: "Pomoc" }, foot: [
        el("div", { className: "muted", style: "margin-bottom:8px" }, "Sprawdź działanie. Próbę dostaną telefony i dom, które mają włączone próby."),
        el("div", { className: "btns" }, test("P1"), test("P2"))] });
      this._tabs.Ustawienia = el("div", { className: "tab", style: "--secs-top:112px" }, this._sections?.root || el("section", { className: "card" }, "Nie udało się wczytać ustawień. Odśwież stronę."));
    }
    this._tabs.Historia = el("div", { className: "tab" },
      el("section", { className: "card" }, this._chips, this._filters, this._count, this._list));
    // Ustawienia zawsze na końcu, tak jak w pozostałych integracjach
    const { Ustawienia, ...rest } = this._tabs;
    this._tabs = Ustawienia ? { ...rest, Ustawienia } : rest;
    this._main.append(...Object.values(this._tabs));
    this._nav.append(...Object.keys(this._tabs).map((name) => el("button", { onclick: () => this._show(name) }, name)));
    this._show("Mapa");
    this._loadMap();
    this.shadowRoot.append(el("style", {}, CSS + SECTIONS_CSS + STYLE_CSS), this._root);
    this._renderFilters();
    this._showMeshcore();
  }

  _show(name) {
    if (this._help) this._toggleHelp();
    for (const [key, tab] of Object.entries(this._tabs)) tab.hidden = key !== name;
    if (name === "Ustawienia" && this._used) this._checkSetup(); // mogła wyjść nowa wersja schematów
    for (const button of this._nav.children) button.setAttribute("aria-selected", String(button.textContent === name));
    requestAnimationFrame(() => paint?.(this));
    this.scrollIntoView();
  }

  // Ta sama karta, którą można wstawić na dowolny dashboard
  async _loadMap() {
    try {
      await import(new URL(`mapa.js${new URL(BASE).search}`, BASE).href);
      this._map.setConfig({ silence: "widok" }); // przycisk jest w pasku nad mapą
      this._map.hass = this._hass;
      this._mapReady = true;
    } catch (err) {
      this._map.replaceWith(el("section", { className: "card" }, `Nie udało się wczytać mapy: ${err.message}`));
    }
  }

  // Po restarcie MeshCore może wstać później niż ten widok
  _showMeshcore() {
    this._sections?.hide("meshcore", !this._hass.services?.meshcore && !this._hass.services?.meshtastic);
  }

  // Krótki stan pod nazwą sekcji, żeby większość rzeczy sprawdzić bez otwierania
  _sectionStates() {
    if (!this._sections) return;
    const count = (n, one, few, many) => `${n} ${n === 1 ? one : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? few : many}`;
    const say = (id, text, kind) => this._sections.status(id, text, kind);
    const used = this._used;
    if (used) {
      const state = (id) => this._hass.states[id]?.state;
      const sum = (kind) => {
        const ids = used[kind], on = ids.filter((id) => state(id) === "on").length, off = ids.filter((id) => state(id) === "off").length;
        return { all: ids.length, on, off, broken: ids.length - on - off, old: this._old.some(([name]) => name === kind) };
      };
      const kind = ({ all, on, broken, old }) => (broken ? "bad" : !all ? "" : old || !on ? "warn" : "ok");
      const tail = ({ off, broken, old }) => `${off ? `, ${count(off, "wyłączony", "wyłączone", "wyłączonych")}` : ""}${broken ? ", coś nie działa" : ""}${old ? ", jest nowszy schemat" : ""}`;
      const phones = sum("telefon"), home = sum("dom"), radio = sum("meshcore");
      say("telefony", phones.all ? `${count(phones.on, "włączony", "włączone", "włączonych")}${tail(phones)}` : "nikt nie dostaje jeszcze powiadomień", kind(phones));
      const boards = this._screens.querySelectorAll("input:checked").length;
      const alarm = !home.all ? "bez alarmu" : home.broken ? "alarm nie działa" : home.on ? "alarm włączony" : "alarm wyłączony";
      say("dom", `${alarm}${home.old ? ", jest nowszy schemat" : ""}${boards ? `, plansza na ${boards} ${boards === 1 ? "koncie" : "kontach"}` : ""}`, kind(home));
      say("meshcore", radio.all ? `${radio.broken ? "nie działa" : radio.on ? "włączone" : "wyłączone"}${radio.old ? ", jest nowszy schemat" : ""}${{ ok: ", kolejka czatu połączona", silent: ", czat nie odpowiada" }[this._queue?.state] || ""}` : "nieustawione", kind(radio) === "ok" && this._queue?.state === "silent" ? "warn" : kind(radio));
    }
    const { safety, drill, people = [] } = this._house || {};
    if (safety) say("domownicy", [count(people.length, "osoba", "osoby", "osób"), safety.on && "pytanie o bezpieczeństwo", drill.on && "próba co miesiąc"].filter(Boolean).join(", "), safety.on || drill.on ? "ok" : "");
    const areas = this._areas().length, version = new URL(import.meta.url).searchParams.get("v");
    say("integracja", `${count(areas, "obszar", "obszary", "obszarów")}${version ? `, wersja ${version}` : ""}`, areas ? "" : "warn");
  }

  _renderFilters() {
    const f = this._filter;
    const change = (key, value) => {
      f[key] = value;
      this._limit = 30;
      try { localStorage.setItem(STORE, JSON.stringify(f)); } catch (err) { /* tryb prywatny */ }
      this._renderHistory();
    };
    const select = (key, label, options) => {
      const node = el("select", { onchange: (ev) => change(key, ev.target.value) },
        ...options.map(([value, text]) => el("option", { value }, text)));
      node.value = f[key];
      if (node.value !== f[key]) node.value = "";
      return [el("label", {}, label, node), node];
    };
    this._chips.replaceChildren(
      ...Object.entries(LEVELS).map(([level, [name, tint]]) => {
        const chip = el("button", { className: "chip", "aria-pressed": String(f.levels.includes(level)), onclick: () => {
          const next = f.levels.includes(level) ? f.levels.filter((l) => l !== level) : [...f.levels, level];
          chip.setAttribute("aria-pressed", String(next.includes(level)));
          change("levels", next);
        } }, el("span", { className: "dot", style: `display:inline-block;background:${tint};margin:0 6px -1px 0` }), `${level} ${name}`);
        return chip;
      }),
      el("button", { className: "chip", onclick: () => {
        this._filter = { ...DEFAULTS };
        try { localStorage.removeItem(STORE); } catch (err) { /* tryb prywatny */ }
        this._renderFilters(); this._renderAreas(); this._renderHistory();
      } }, "Wyczyść filtry"));
    const search = el("input", { type: "search", value: f.text, placeholder: "np. powódź", oninput: (ev) => change("text", ev.target.value) });
    const [area, areaSelect] = select("area", "Mój obszar", [["", "wszystkie"]]);
    this._areaSelect = areaSelect;
    this._filters.replaceChildren(
      el("label", {}, "Szukaj", search), area,
      select("hazard", "Zagrożenie", [["", "wszystkie"], ...Object.entries(HAZARDS)])[0],
      select("status", "Stan", [["", "wszystkie"], ...Object.entries(STATUS)])[0],
      select("days", "Okres", [["", "cała historia"], ["1", "ostatnia doba"], ["7", "7 dni"], ["30", "30 dni"]])[0]);
  }

  async _loadScreens() {
    if (!this._hass.user?.is_admin) return;
    try {
      const users = await this._hass.callWS({ type: "alarm_gov_pl/screens" });
      this._screens.replaceChildren(...users.map((user) =>
        el("label", {}, el("input", { type: "checkbox", value: user.id, checked: user.selected, onchange: () => this._saveScreens() }), user.name)));
      this._silencers.replaceChildren(...users.map((user) =>
        el("label", {}, el("input", { type: "checkbox", value: user.id, checked: user.silence, disabled: user.admin, onchange: () => this._saveSilencers() }), user.name)));
      this._sectionStates();
    } catch (err) {
      this._screens.textContent = "Nie udało się wczytać kont.";
      this._silencers.textContent = "Nie udało się wczytać kont.";
    }
  }

  async _sampleBoard() {
    if (!this._screens.querySelector("input:checked")) { this._toast("Najpierw zaznacz konto"); return; }
    try {
      await this._hass.callService("alarm_gov_pl", "pokaz_plansze", { minuty: 1 });
      this._toast("Plansza pokaże się na minutę");
    } catch (err) {
      this._toast(`Nie udało się: ${err.message}`);
    }
  }

  async _saveSilencers() {
    try {
      await this._hass.callWS({ type: "alarm_gov_pl/set_silence", blocked: [...this._silencers.querySelectorAll("input:not(:checked)")].map((node) => node.value) });
      this._toast("Zapisane");
    } catch (err) {
      this._toast(`Nie udało się zapisać: ${err.message}`);
      this._loadScreens();
    }
  }

  // W razie wątpliwości przycisk zostaje, bo syrenę musi się dać uciszyć
  async _loadSilence() {
    try {
      this._noSilence = await this._hass.callWS({ type: "alarm_gov_pl/silence" }) === false;
      this._renderNow();
    } catch (err) { /* przycisk zostaje */ }
  }

  async _saveScreens() {
    try {
      await this._hass.callWS({ type: "alarm_gov_pl/set_screens", users: [...this._screens.querySelectorAll("input:checked")].map((node) => node.value) });
      this._toast("Ekrany zapisane");
      this._sectionStates();
    } catch (err) {
      this._toast(`Nie udało się zapisać: ${err.message}`);
      this._loadScreens();
    }
  }

  async _loadColors() {
    try {
      this._useColors(await this._hass.callWS({ type: "alarm_gov_pl/colors" }));
    } catch (err) { this._renderColors(); }
  }

  async _saveColors(colors) {
    try {
      this._useColors(await this._hass.callWS({ type: "alarm_gov_pl/set_colors", colors }));
      window.dispatchEvent(new CustomEvent("alarm-gov-pl-kolory"));
      this._toast("Kolory zapisane");
    } catch (err) {
      this._renderColors();
      this._toast(`Nie udało się zapisać kolorów: ${err.message}`);
    }
  }

  async _loadPace() {
    if (!this._pace) return;
    const { card } = await import(new URL(`czytanie.js${new URL(BASE).search}`, BASE).href);
    this._pace.replaceChildren(card({ call: (data) => this._hass.callWS({ type: "alarm_gov_pl/pace", ...data }), toast: (text) => this._toast(text), onstate: (text, kind) => this._sections?.status("czytanie", text, kind) }));
  }

  async _loadUsage() {
    if (!this._usage) return;
    const { card, tools } = await import(new URL(`stan.js${new URL(BASE).search}`, BASE).href);
    const { number, at, span } = tools(true);
    this._usage.replaceChildren(card({ pl: true, ha: this._hass.config?.version || "?", load: () => this._hass.callWS({ type: "alarm_gov_pl/usage" }), extra: (state) => [
      ["Ostatnia odpowiedź alarm.gov.pl", at(state.good)],
      ["Nieudane próby", `${number(state.failed)} ${state.uptime < 86400 ? `od startu, czyli od ${span(state.uptime)}` : "w ostatniej dobie"}`],
      ["Obszary", number(state.areas)],
      ["Wpisy w historii", number(state.history)],
    ] }));
  }

  async _loadCopies() {
    try { this._renderCopies(await this._hass.callWS({ type: "alarm_gov_pl/copies" })); } catch (err) {
      this._copies.textContent = "Nie udało się wczytać kopii.";
    }
  }

  _renderCopies(copies) {
    this._copies.replaceChildren(...(copies.length ? copies.map(({ version, at }) => {
      const name = `${version ? `wersja ${version}` : "poprzednia wersja"}, ${when(at * 1000)}`;
      return el("button", { className: "b wide", onclick: () => this._restore(at, name) }, `Przywróć: ${name}`);
    }) : [el("div", { className: "muted" }, "Pierwsza kopia powstanie przy następnej aktualizacji.")]));
  }

  async _restore(at, name) {
    if (!confirm(`Przywrócić ustawienia (${name})? Obecne zostaną zachowane jako kopia, więc można do nich wrócić.`)) return;
    try {
      this._renderCopies(await this._hass.callWS({ type: "alarm_gov_pl/restore", at }));
      this._toast("Przywrócono ustawienia");
      await this._loadColors();
      await this._loadScreens();
    } catch (err) { this._toast(`Nie udało się przywrócić: ${err.message}`); }
  }

  _useColors(colors) {
    for (const level of Object.keys(LEVELS)) if (colors[level]) LEVELS[level][1] = colors[level];
    this._renderColors(); this._renderFilters(); this._renderNow(); this._renderAreas(); this._renderHistory();
  }

  _renderColors() {
    this._colors.replaceChildren(...Object.entries(LEVELS).map(([level, [name, tint]]) =>
      el("label", {}, el("input", { type: "color", value: tint, onchange: () => this._saveColors(Object.fromEntries(
        [...this._colors.querySelectorAll("input")].map((node, i) => [Object.keys(LEVELS)[i], node.value]))) }), `${level} ${name}`)));
  }

  _renderAreas() {
    const names = this._areas().map((area) => area.name);
    this._areaSelect.replaceChildren(
      el("option", { value: "" }, "wszystkie"),
      ...names.map((name) => el("option", { value: name }, name)));
    this._areaSelect.value = names.includes(this._filter.area) ? this._filter.area : "";
  }

  // Czy coś dotyczy mojej okolicy. Reszta jest w stopce, zwinięta
  _renderBar(areas) {
    const country = areas.find((area) => area.teryt === "PL");
    const chosen = areas.filter((area) => (this._me ? this._me.areas.includes(area.teryt) : area !== country));
    const near = chosen.length ? chosen : areas, rest = areas.filter((area) => !near.includes(area) && area !== country);
    const rank = (alert) => Object.keys(LEVELS).indexOf(alert.priority) + 1 || 1;
    const real = (area) => (area.alerts || []).filter((alert) => !alert.exercise);
    const found = new Map();
    for (const area of near) for (const alert of real(area)) found.set(alert.identifier, { alert, where: [...(found.get(alert.identifier)?.where || []), area.name] });
    const alerts = [...found.values()].sort((a, b) => rank(a.alert) - rank(b.alert));
    const blind = near.some((area) => !area.alerts), names = near.map((area) => area.name).join(", ");
    const sign = (icon, tint, ink) => {
      const node = el("div", { className: "sign", style: `background:${tint};color:${ink}` });
      node.innerHTML = `<svg viewBox="0 0 24 24"><path d="${ICONS[icon]}"/></svg>`; // stałe rysunki z tego pliku
      return node;
    };
    const lead = (mark, ...lines) => el("div", { className: "lead" }, mark, el("div", { className: "what" }, ...lines.filter(Boolean)));
    const rows = alerts.slice(0, 3).map(({ alert, where }) => {
      const tint = color(alert.priority);
      return lead(sign("alert", tint, inkOn(tint)), el("b", {}, `${alert.priority}: ${alert.headline}`),
        el("div", { className: "muted" }, `${where.join(", ")} · ${lasts(alert)}`), alert.instruction && el("div", { className: "do" }, alert.instruction));
    });
    if (alerts.length > 3) rows.push(el("div", { className: "muted", style: "margin-top:10px" }, `i jeszcze ${alerts.length - 3}, lista jest obok mapy`));
    if (blind) rows.push(lead(sign("unknown", "#757575", "#fff"), el("b", {}, "Brak aktualnych danych"), el("div", { className: "muted" }, "Sprawdź na alarm.gov.pl. Brak danych nie oznacza, że jest spokojnie.")));
    if (!rows.length) rows.push(lead(sign("calm", "#2e7d32", "#fff"), el("b", {}, chosen.length ? "W Twojej okolicy spokojnie" : "Spokojnie"), el("div", { className: "muted" }, names)));
    if (alerts.length) {
      this._now.classList.add("on");
      this._now.style.borderColor = color(alerts[0].alert.priority);
    }
    // Gdy nie wiadomo, czy coś dzwoni, przycisk zostaje: syrenę musi się dać uciszyć
    if (!this._noSilence && (this._rings !== false || alerts.length)) {
      rows[0].append(el("button", { className: `b${this._rings ? " quiet" : ""}`, title: "Ucisza głośniki i światła i zapisuje, kto potwierdził. Telefony dzwonią dalej.", onclick: () => this._silence() }, "Wycisz alarm w domu"));
    }
    if (this._phoneRings) {
      rows.push(el("div", { className: "own" }, el("button", { className: "b", onclick: () => this._silence(true) }, "Potwierdzam na moim telefonie"),
        el("span", { className: "muted" }, `Ucisza tylko telefony tego konta: ${this._hass.user?.name || "Twoje"}`)));
    }
    const number = (area) => {
      const list = real(area).sort((a, b) => rank(a) - rank(b));
      if (!area.alerts) return el("span", { className: "muted" }, " brak danych");
      if (!list.length) return el("span", { className: "muted" }, " brak ostrzeżeń");
      const tint = color(list[0].priority);
      return el("span", { className: "number", style: `background:${tint};color:${inkOn(tint)}` }, String(list.length));
    };
    const foot = el("div", { className: "foot" });
    if (country && !near.includes(country)) foot.append(el("span", {}, "Cała Polska", number(country)));
    const more = el("div", { className: "rest", hidden: !this._restOpen }, ...rest.map((area) => el("div", { className: "row" }, el("span", {}, area.name, number(area)))));
    if (rest.length) {
      const busy = rest.filter((area) => real(area).length).length;
      foot.append(el("button", { "aria-expanded": String(!!this._restOpen), onclick: () => { this._restOpen = !this._restOpen; this._renderNow(); } },
        `Inne obszary: ${busy ? `${busy} z ostrzeżeniem` : `${rest.length} bez ostrzeżeń`} ${this._restOpen ? "▴" : "▾"}`));
    }
    if (this._me) foot.append(el("button", { className: "cog", "aria-expanded": String(!this._mineBox.hidden), onclick: () => { this._mineBox.hidden = !this._mineBox.hidden; this._renderMine(); this._renderNow(); } }, this._mineBox.hidden ? "Moja okolica i podróże" : "Zamknij ustawienia"));
    this._now.replaceChildren(...rows, foot, more);
  }

  // Odpowiedzi domowników przychodzą na bieżąco
  async _loadHousehold() {
    try {
      await this._hass.connection.subscribeMessage((data) => { this._house = data; this._renderRound(); this._renderHousehold(); }, { type: "alarm_gov_pl/household" });
    } catch (err) { /* karta się nie pokaże */ }
  }

  _renderRound() {
    const round = this._house?.round;
    this._round.hidden = !round;
    if (!round) return;
    this._round.style.borderColor = color(round.priority);
    const done = round.people.every((person) => person.at);
    const answer = (person) => el("button", { className: "b", onclick: async (ev) => {
      ev.currentTarget.disabled = true;
      try { await this._hass.callWS({ type: "alarm_gov_pl/safe", person: person.id }); } catch (err) { this._toast(`Nie udało się: ${err.message}`); this._renderRound(); }
    } }, round.people.filter((item) => item.can).length > 1 ? "Jest bezpieczny" : "Jestem bezpieczny");
    this._round.replaceChildren(...[
      el("div", { className: "what" }, el("b", {}, `${round.test ? "TEST: " : ""}${done ? "Wszyscy bezpieczni" : "Czy wszyscy są bezpieczni?"}`),
        el("div", { className: "muted" }, `${round.priority}: ${round.headline}, ${when(round.at * 1000)}`)),
      ...round.people.map((person) => el("div", { className: "set" }, el("span", {}, `${person.at ? "✅" : "⏳"} ${person.name}: ${person.at ? new Date(person.at * 1000).toLocaleTimeString("pl", { hour: "2-digit", minute: "2-digit" }) : "jeszcze bez odpowiedzi"}`), person.can && !person.at ? answer(person) : null)),
      this._hass.user?.is_admin ? el("div", { className: "foot" }, el("button", { className: "cog", onclick: () => this._tryHouse("end") }, "Zakończ pytanie")) : null,
    ].filter(Boolean));
  }

  async _tryHouse(what, done) {
    try {
      await this._hass.callWS({ type: "alarm_gov_pl/try_household", what });
      if (done) this._toast(done);
    } catch (err) { this._toast(`Nie udało się: ${err.message}`); }
  }

  _renderHousehold() {
    const { safety, drill, people = [], everyone = [], last, running, answers = [] } = this._house || {};
    if (!safety) return;
    this._sectionStates();
    const set = async (part, change) => {
      try { await this._hass.callWS({ type: "alarm_gov_pl/set_household", [part]: change }); } catch (err) { this._toast(`Nie udało się zapisać: ${err.message}`); this._renderHousehold(); }
    };
    const row = (name, control) => el("label", { className: "set" }, el("span", {}, name), control);
    const note = (text) => el("div", { className: "muted" }, text);
    const toggle = (value, change) => el("input", { type: "checkbox", className: "sw", checked: value, onchange: (ev) => change(ev.target.checked) });
    const pick = (value, options, change) => el("select", { onchange: (ev) => change(ev.target.value) }, ...options.map(([id, name]) => el("option", { value: String(id), selected: id === value }, name)));
    const who = (chosen, change) => {
      const box = el("div", { className: "colors" }, ...people.map((person) => el("label", {}, el("input", { type: "checkbox", value: person.id, checked: chosen.includes(person.id), onchange: () => change([...box.querySelectorAll("input:checked")].map((node) => node.value)) }), person.name)));
      return people.length ? box : note("Nie widzę żadnej osoby z telefonem. Dodaj osobę w Ustawienia → Osoby i przypisz jej telefon z aplikacją.");
    };
    const remind = (value) => (value ? `Przypomnij po ${value} min` : "Bez przypomnienia"), title = el("span", {}, remind(safety.remind));
    this._safety.replaceChildren(box("„Jestem bezpieczny”",
      note("Gdy ostrzeżenie dotyczy domu, każdy wybrany dostaje pytanie, a reszta widzi, kto już odpowiedział. Osoba w podróży dostaje je też wtedy, gdy ostrzeżenie dotyczy miejsca, w którym jest."),
      row("Włączone", toggle(safety.on, (on) => set("safety", { on }))),
      ...(safety.on ? [row("Od poziomu", pick(safety.level, [["P1", "tylko P1"], ["P2", "P1 i P2"]], (level) => set("safety", { level }))),
        safety.level === "P2" ? note("P2 to też np. silny wiatr. Przy częstych pytaniach domownicy przestają odpowiadać.") : "",
        el("div", { className: "set tall" }, el("span", {}, "Kto bierze udział"), who(safety.who, (list) => set("safety", { who: list }))),
        el("label", { className: "set tall" }, title, el("input", { type: "range", min: 0, max: 30, step: 1, value: safety.remind, oninput: (ev) => { title.textContent = remind(Number(ev.target.value)); }, onchange: (ev) => set("safety", { remind: Number(ev.target.value) }) })),
        el("button", { className: "b", disabled: !safety.who.length, onclick: () => this._tryHouse("safety", "Wysłane na wybrane telefony") }, "Wyślij próbę")] : [])));
    const all = el("div", { className: "colors" }, ...everyone.map((person) => el("label", {}, el("input", { type: "checkbox", value: person.id, checked: !person.hidden, onchange: () => this._hide([...all.querySelectorAll("input:not(:checked)")].map((node) => node.value)) }), person.name)));
    this._persons.replaceChildren(box("Które osoby pokazywać",
      note("Odznaczona osoba znika z list w Alertach i nie dostaje „Jestem bezpieczny”, ostrzeżeń w podróży, podsumowania ani prób. Jej ustawienia zostają na później. Automatyzacje z sekcji „Telefony” działają bez zmian."), all));
    this._drill.replaceChildren(box("Próba raz w miesiącu",
      note("Pyta, czy zacząć, potem wysyła próbę na telefony i sprawdza, czy ją potwierdzono. Syreny ani świateł nie włącza, tylko sprawdza, czy są dostępne."),
      row("Włączona", toggle(drill.on, (on) => set("drill", { on }))),
      ...(drill.on ? [row("Który w miesiącu", pick(drill.week, [[1, "pierwszy"], [2, "drugi"], [3, "trzeci"], [4, "czwarty"]], (week) => set("drill", { week: Number(week) }))),
        row("Dzień", pick(drill.day, ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"].map((name, day) => [day, name]), (day) => set("drill", { day: Number(day) }))),
        row("Godzina", el("input", { type: "time", value: drill.time, onchange: (ev) => ev.target.value && set("drill", { time: ev.target.value }) })),
        row("Kto dostaje pytanie i wynik", pick(drill.owner, [["", "wybierz"], ...people.map((person) => [person.id, person.name])], (owner) => set("drill", { owner }))),
        !drill.owner ? note("Bez wybranej osoby próba nie ruszy.") : "",
        el("div", { className: "set tall" }, el("span", {}, "Czyje telefony sprawdzać"), who(drill.who, (list) => set("drill", { who: list }))),
        el("button", { className: "b", disabled: !drill.who.length || !drill.owner || running === "running", onclick: () => this._tryHouse("drill", "Próba wysłana") }, running === "running" ? "Czekam na potwierdzenia…" : "Zrób próbę teraz")] : []),
      answers.length ? el("div", { className: "set tall" }, el("span", {}, "Trwa próba"), el("div", { className: "muted" }, ...answers.map(({ name, at, failed }) => el("div", {}, failed ? `⚠️ ${name}: nie wysłano` : at ? `✅ ${name}: potwierdzone ${new Date(at * 1000).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" })}` : `⏳ ${name}: czeka na „Dotarło”`)))) : "",
      ...(last ? [el("div", { className: "set tall" }, el("span", {}, `Ostatnia próba: ${when(last.at * 1000)}`), el("div", { className: "muted" }, ...[...last.problems.map((line) => `⚠️ ${line}`), ...last.good.map((line) => `✅ ${line}`)].map((line) => el("div", {}, line))))] : [])));
  }

  // Po zmianie odświeża też „Dla kogo” i „Powiadom też”
  async _hide(hidden) {
    try { await this._hass.callWS({ type: "alarm_gov_pl/set_household", hidden }); } catch (err) { this._toast(`Nie udało się zapisać: ${err.message}`); this._renderHousehold(); }
    await this._loadMine();
    this._renderMine();
  }

  async _loadMine() {
    try {
      this._me = await this._hass.callWS({ type: "alarm_gov_pl/mine" });
      this._renderNow();
    } catch (err) { /* zostaje domyślna okolica */ }
  }

  async _saveMine(message) {
    try {
      this._me = await this._hass.callWS(message);
      window.dispatchEvent(new CustomEvent("alarm-gov-pl-moje"));
      this._toast("Zapisane");
    } catch (err) {
      this._toast(`Nie udało się zapisać: ${err.message}`);
    }
    this._renderMine();
    this._renderNow();
  }

  // Ustawienia konta i osoby. Administrator może ustawić także innym domownikom
  _renderMine() {
    const me = this._me;
    if (!me || this._mineBox.hidden) return;
    const person = me.people.find((item) => item.id === this._who) || me.people.find((item) => item.mine) || me.people[0];
    const own = !person || person.mine || !person.account, account = own ? me : person.account;
    const levels = (value, change) => el("select", { onchange: (ev) => change(ev.target.value) }, ...[["P1", "tylko P1"], ["P2", "P1 i P2"], ["P3", "P1–P3"], ["P4", "wszystkie"]].map(([id, name]) => el("option", { value: id, selected: id === value }, name)));
    const toggle = (value, change) => el("input", { type: "checkbox", className: "sw", checked: value, onchange: (ev) => change(ev.target.checked) });
    const row = (name, control) => el("label", { className: "set" }, el("span", {}, name), control);
    const note = (text) => el("div", { className: "muted" }, text);
    const setAccount = (change) => this._saveMine({ type: "alarm_gov_pl/set_mine", change, ...(own ? {} : { person: person.id }) });
    const area = [...me.observed].sort((a, b) => a.name.localeCompare(b.name, "pl")).map(({ teryt, name }) => el("label", {}, el("input", { type: "checkbox", value: teryt, checked: account.areas.includes(teryt),
      onchange: () => setAccount({ areas: [...boxes.querySelectorAll("input:checked")].map((node) => node.value) }) }), name));
    const boxes = el("div", { className: "colors" }, ...area);
    const parts = [box("Moja okolica",
      note("Te obszary pokazuje pasek nad mapą, liczba w menu i poranne podsumowanie. Zwykłe powiadomienia na telefon ustawia się osobno."), boxes,
      row("Liczba przy nazwie „Alerty” w menu", toggle(account.badge, (badge) => setAccount({ badge }))),
      row("Licz poziomy", levels(account.level, (level) => setAccount({ level }))))];
    // Dźwięk wybiera się w telefonie, więc każdy robi to u siebie
    const siren = (...more) => box("Dźwięk alarmu w telefonie",
      note("Na Androidzie pobierz syrenę i wybierz ją raz w telefonie. Na iPhonie włącz alerty krytyczne. Pokaże to instrukcja."),
      el("div", { className: "btns" }, el("a", { className: "b", href: "/alarm_gov_pl/syrena.mp3", download: "syrena.mp3" }, "Pobierz dźwięk"),
        el("button", { className: "b", type: "button", onclick: () => this._explain("syrena") }, "Instrukcja"), ...more));
    if (person) {
      const set = (change) => this._saveMine({ type: "alarm_gov_pl/set_person", person: person.id, change });
      const test = (what) => el("button", { className: "b", onclick: async () => {
        try {
          const sent = await this._hass.callWS({ type: "alarm_gov_pl/try_person", person: person.id, what });
          this._toast(sent ? "Wysłane na telefon" : "Nie wysłano. Sprawdź telefon tej osoby");
        } catch (err) { this._toast(`Nie udało się: ${err.message}`); }
      } }, "Wyślij próbę");
      const phones = Object.entries(me.phones), found = person.found_phone;
      // Jeden telefon przypisany do osoby: pole jest, ale nie ma w nim czego wybierać
      const locked = !phones.length || (!person.phone && person.own_phones === 1);
      const about = person.phone ? (phones.length ? "wybrany ręcznie" : "wybrał administrator") : !found ? "brak w ustawieniach HA" : locked ? "z ustawień HA" : "wybierz właściwy";
      const options = locked ? [el("option", {}, found || "brak")]
        : [el("option", { value: "", selected: !person.phone }, found && !person.phone ? `z ustawień HA (${found})` : person.own_phones ? "z ustawień HA" : "wybierz telefon"), ...phones.map(([id, name]) => el("option", { value: id, selected: id === person.phone }, name))];
      const phone = el("label", { className: "set tall", title: !locked ? "" : phones.length ? "Drugi telefon dodasz w Ustawienia → Osoby" : "Telefon może zmienić administrator" },
        el("span", {}, "Telefon ", el("span", { className: "muted" }, `(${about})`)), el("select", { disabled: locked, onchange: (ev) => set({ phone: ev.target.value }) }, ...options));
      const wait = (value) => `Czekaj w nowym powiecie: ${value ? `${value} min` : "wcale"}`, title = el("span", {}, wait(person.travel_wait));
      const others = me.others.filter((item) => item.id !== person.id), tell = el("div", { className: "colors" }, ...others.map((item) => el("label", {},
        el("input", { type: "checkbox", value: item.id, checked: person.travel_tell.includes(item.id), onchange: () => set({ travel_tell: [...tell.querySelectorAll("input:checked")].map((node) => node.value) }) }), item.name)));
      const days = el("div", { className: "chips", style: "margin:8px 0" }, ...["pn", "wt", "śr", "cz", "pt", "so", "nd"].map((name, day) => {
        const on = person.summary_days.includes(day);
        return el("button", { className: "chip", "aria-pressed": String(on), onclick: () => set({ summary_days: on ? person.summary_days.filter((item) => item !== day) : [...person.summary_days, day] }) }, name);
      }));
      parts.push(
        box("Ostrzeżenia tam, gdzie jesteś",
          note("Poza „Moją okolicą” telefon dostaje ostrzeżenia dla powiatu, w którym jest. Położenie zostaje w Home Assistancie."),
          row("Włączone", toggle(person.travel, (travel) => set({ travel }))),
          ...(person.travel ? [!person.located && note("Home Assistant nie zna teraz położenia tej osoby. W aplikacji na telefonie włącz udostępnianie lokalizacji."),
            row("Poziomy", levels(person.travel_level, (travel_level) => set({ travel_level }))),
            el("label", { className: "set tall" }, title, el("input", { type: "range", min: 0, max: 30, step: 5, value: person.travel_wait, oninput: (ev) => { title.textContent = wait(Number(ev.target.value)); }, onchange: (ev) => set({ travel_wait: Number(ev.target.value) }) })),
            note("Dzięki temu nie dostajesz powiadomień z każdego mijanego powiatu. P1 przychodzi zawsze od razu."),
            others.length > 0 && el("div", { className: "set tall" }, el("span", {}, "Powiadom też"), tell), test("travel")] : []).filter(Boolean)),
        box("Poranne podsumowanie",
          note("Jedno ciche powiadomienie o tym, co obowiązuje w „Mojej okolicy”."),
          row("Włączone", toggle(person.summary, (summary) => set({ summary }))),
          ...(person.summary ? [row("Godzina", el("input", { type: "time", value: person.summary_time, onchange: (ev) => ev.target.value && set({ summary_time: ev.target.value }) })), days,
            row("Poziomy", levels(person.summary_level, (summary_level) => set({ summary_level }))),
            row("Wysyłaj także, gdy nic nie obowiązuje", toggle(person.summary_empty, (summary_empty) => set({ summary_empty }))), test("summary")] : [])));
      parts.push(siren(el("button", { className: "b", type: "button", onclick: () => this._tryOwn(person) }, "Próba P1 na ten telefon")));
      if (me.people.length > 1 || phones.length) {
        const who = me.people.length > 1 && el("label", { className: "set tall" }, el("span", {}, "Dla kogo"), el("select", { onchange: (ev) => { this._who = ev.target.value; this._renderMine(); } }, ...me.people.map((item) => el("option", { value: item.id, selected: item === person }, item.name))));
        this._mineBox.replaceChildren(el("h2", {}, "Moja okolica i podróże"), el("div", { className: "forms" }, who || "", phone), el("div", { className: "forms" }, ...parts));
        return;
      }
      parts.splice(1, 0, phone);
    } else parts.push(siren());
    this._mineBox.replaceChildren(el("h2", {}, "Moja okolica i podróże"), el("div", { className: "forms" }, ...parts));
  }

  _renderNow() {
    const areas = this._areas();
    this._now.classList.remove("on");
    this._now.style.borderColor = "";
    if (!areas.length) this._now.replaceChildren(el("div", { className: "muted" }, "Dodaj pierwszy obszar w ustawieniach integracji."));
    else this._renderBar(areas);

    const acks = areas[0]?.acks || [];
    this._acks.replaceChildren(...(acks.length ? [box("Ostatnie potwierdzenia", ...acks.slice(0, 5).map((ack) => el("div", { className: "row muted" },
        `✅ ${when(ack.at)} ${ack.who}${ack.identifier.startsWith("TEST") ? " (próba)" : ""}`)))] : []));
  }

  _renderHistory() {
    const f = this._filter;
    const areas = this._areas();
    const items = new Map();
    for (const area of areas) {
      if (f.area && area.name !== f.area && areas.some((a) => a.name === f.area)) continue;
      for (const entry of area.history) items.set(entry.identifier, entry);
    }
    const acks = areas[0]?.acks || [];
    const since = f.days ? Date.now() - Number(f.days) * 864e5 : 0;
    const text = f.text.trim().toLowerCase();
    const all = [...items.values()].sort((a, b) => (Date.parse(b.sent) || 0) - (Date.parse(a.sent) || 0));
    const found = all.filter((entry) =>
      (f.levels.includes(entry.priority) || !LEVELS[entry.priority]) &&
      (!f.status || entry.status === f.status) &&
      (!f.hazard || entry.event_code === f.hazard) &&
      (!since || new Date(entry.sent) >= since) &&
      (!text || `${entry.headline} ${entry.area}`.toLowerCase().includes(text)));
    this._count.textContent = `Pokazano ${Math.min(found.length, this._limit)} z ${found.length}${found.length === all.length ? "" : ` (wszystkich: ${all.length})`}`;
    const nodes = found.slice(0, this._limit).map((entry) => {
      const places = this._map.places?.(entry), area = places?.short || shortArea(entry.area);
      const who = acks.filter((ack) => ack.identifier === entry.identifier).map((ack) => ack.who).join(", ");
      const full = el("div", { className: "full" });
      const node = el("details", { className: "item", open: this._open.has(entry.identifier), ontoggle: () => {
        if (!node.open) { this._open.delete(entry.identifier); return; }
        this._open.add(entry.identifier);
        this._loadDetails(entry, full, places?.full);
      } },
      el("summary", {}, el("span", { className: "dot", style: `background:${color(entry.priority)}` }),
        el("span", {}, el("b", {}, `${entry.priority} ${entry.headline}`),
          el("br"), el("span", { className: "muted" },
            [when(entry.sent), entry.headline.includes(area) ? "" : area, `${STATUS[entry.status] || entry.status}${entry.replaced_at ? ` (${when(entry.replaced_at)})` : ""}`,
              entry.exercise ? "ćwiczenie" : "", who ? `potwierdził: ${who}` : ""].filter(Boolean).join(" · ")))),
      full);
      return node;
    });
    if (!nodes.length) nodes.push(el("p", { className: "muted" }, all.length ? "Nic nie pasuje do filtrów." : "Brak komunikatów w historii."));
    if (found.length > this._limit) nodes.push(el("button", { className: "b", style: "width:100%;margin-top:12px", onclick: () => { this._limit += 30; this._renderHistory(); } }, "Pokaż więcej"));
    this._list.replaceChildren(...nodes);
  }

  async _loadDetails(entry, target, places) {
    const show = (data) => target.replaceChildren(
      ...[data.description, data.instruction ? `\n${data.instruction}` : ""].filter(Boolean),
      el("div", { className: "muted" }, `\nWażne: ${when(data.effectiveAt || entry.sent)} – ${data.expiresAt ? when(data.expiresAt) : "do odwołania"}\n${data.senderName || ""}${places ? `\n\n${places}` : ""}`));
    if (this._details[entry.identifier]) { show(this._details[entry.identifier]); return; }
    target.textContent = "Wczytuję…";
    try {
      const data = await this._hass.callWS({ type: "alarm_gov_pl/details", identifier: entry.identifier });
      this._details[entry.identifier] = data;
      show(data);
    } catch (err) {
      target.textContent = "Nie udało się pobrać pełnej treści. Serwer mógł już usunąć ten komunikat.";
    }
  }

  // „?” przy działach: jedno hasło z Pomocy w okienku, bez opuszczania strony
  _askable() {
    const load = async () => {
      const response = await fetch(new URL("pomoc/pomoc.md", BASE), { cache: "no-cache" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return (await this._manual).parse(await response.text());
    };
    this._manual = import(new URL(`podrecznik.js${new URL(BASE).search}`, BASE).href);
    this._helper = this._manual.then(({ helper }) => helper({ load, admin: !!this._hass.user?.is_admin, docs: DOCS_URL, texts: { close: "Zamknij", more: "Więcej w Pomocy" },
      go: (id) => this._show(TAB_OF[id]), more: (id) => { this._aim = id; if (!this._help) this._toggleHelp(); } }));
    return this._helper;
  }
  async _explain(id) {
    try { const help = await (this._helper || this._askable()); await help.ready; help.open(id, this.shadowRoot); } catch (err) { this._toast(`Nie udało się wczytać pomocy: ${err.message}`); }
  }

  // Głośna próba tylko na jednym telefonie, bez domu i innych osób
  async _tryOwn(person = this._me?.people.find((item) => item.mine)) {
    if (!person?.found_phone) { this._toast("Nie ma telefonu do próby. Administrator wybierze go w „Moja okolica i podróże”."); return; }
    if (!confirm(`Telefon (${person.name}) zadzwoni głośno, także wyciszony. Zacząć?`)) return;
    try {
      const sent = await this._hass.callWS({ type: "alarm_gov_pl/try_person", person: person.id, what: "alarm" });
      this._toast(sent ? "Wysłane na telefon" : "Nie wysłano. Sprawdź telefon tej osoby");
    } catch (err) { this._toast(`Nie udało się: ${err.message}`); }
  }

  // Wczytywana dopiero po kliknięciu
  async _toggleHelp() {
    if (this._help) {
      this._help.remove();
      this._help = null;
    } else {
      this._helpButton.disabled = true;
      const from = Object.keys(this._tabs).find((key) => !this._tabs[key].hidden);
      try {
        const { buildHelp, HELP_CSS } = await import(new URL(`pomoc.js${new URL(BASE).search}`, BASE).href);
        const areas = {};
        for (const id of this._ids()) {
          const { device_id: device, translation_key: key } = this._hass.entities[id];
          if (!device || !key) continue;
          const info = this._hass.devices[device] || {};
          areas[device] ??= { name: (info.name_by_user || info.name || "").replace(/^Ostrzeżenia /, ""), entities: {} };
          areas[device].entities[key] = id;
          areas[device].teryt ??= this._hass.states[id]?.attributes.teryt;
        }
        this._help = await buildHelp({
          el, hass: this._hass, base: BASE, go: (path) => this._go(path), version: new URL(BASE).searchParams.get("v"),
          open: this._aim || { Historia: "history", Ustawienia: "settings" }[from] || "map", // dział tej zakładki, z której ktoś przyszedł
          tab: (id) => this._show(TAB_OF[id]),
          // Najpierw najmniejsze obszary. Cały kraj na końcu, bo rzadko o niego chodzi
          areas: Object.values(areas).sort((a, b) => areaSize(a.teryt) - areaSize(b.teryt) || a.name.localeCompare(b.name, "pl")),
        });
        this._aim = "";
        this._help.prepend(el("style", {}, HELP_CSS));
        this._root.append(this._help);
      } catch (err) {
        this._toast(`Nie udało się wczytać pomocy: ${err.message}`);
      }
      this._helpButton.disabled = false;
    }
    this._main.hidden = !!this._help;
    this._nav.hidden = !!this._help;
    this._title.textContent = this._help ? "Pomoc" : "Alerty";
    this._helpButton.textContent = this._help ? `← ${Object.keys(this._tabs).find((key) => !this._tabs[key].hidden) || "Alerty"}` : "? Pomoc";
    this.scrollIntoView();
  }

  _go(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  async _test(level) {
    if (level === "P1" && !confirm("Wysłać próbny alarm P1? Telefony, głośniki i światła z włączonymi próbami zareagują jak przy prawdziwym alarmie.")) return;
    try {
      await this._hass.callService("alarm_gov_pl", "wyslij_probne", {
        poziom: level, naglowek: level === "P1" ? "alarm testowy" : "ostrzeżenie testowe" });
      this._toast(`Próba ${level} wysłana`);
    } catch (err) {
      this._toast(`Nie udało się wysłać próby: ${err.message}`);
    }
  }

  // Napis na przycisku, dopóki coś trwa
  async _during(button, text, run) {
    const before = button.textContent;
    button.disabled = true; button.textContent = text;
    try { await run(); } finally { button.disabled = false; button.textContent = before; }
  }

  // mine = tylko moje telefony, bez tego tylko dom
  async _silence(mine = false) {
    try {
      await this._hass.callService("alarm_gov_pl", "potwierdz", { kto: this._hass.user?.name || "ktoś", ...(mine && { moje: true }) });
      this._toast(mine ? "Potwierdzone, Twój telefon już nie zadzwoni" : "Alarm w domu wyciszony i potwierdzony");
    } catch (err) {
      this._toast(err.message);
    }
  }

  // Schematy są częścią integracji, więc zawsze pasują do jej wersji
  async _bundled(kind) {
    // Numer wersji w adresie, bo zaraz po aktualizacji przeglądarka potrafi oddać stary plik z pamięci
    const response = await fetch(`/alarm_gov_pl/schematy/${kind}.yaml${new URL(import.meta.url).search}`, { cache: "no-store" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const yaml = await response.text();
    if (kind !== "meshcore") return yaml;
    const mesh = this._mesh = this._hass.services?.meshtastic ? await this._hass.callWS({ type: "alarm_gov_pl/mesh_channels" }).catch(() => []) : [];
    this._lists = [await this._hass.callWS({ type: "alarm_gov_pl/areas" }), [...new Set([...nodeChannels(this._hass.states), ...mesh.map(({ name }) => name)])]];
    // Węzeł offline nie podaje kanałów, wtedy zostają te z pliku
    if (!this._lists[1].length) return fillList(yaml, "obszary", this._lists[0]);
    return fillList(fillList(yaml, "obszary", this._lists[0]), "kanaly", this._lists[1]);
  }

  async _saveBlueprint(kind, yaml) {
    await this._hass.callWS({ type: "blueprint/save", domain: "automation", path: BLUEPRINTS[kind], yaml,
      source_url: `${BLUEPRINT_URL}${kind}.yaml`, allow_override: true });
  }

  // Obszary z integracji, z nazwami jednostek nad nimi
  _places() {
    const names = this._units ||= {};
    const codes = Object.fromEntries(this._ids().map((id) => [this._hass.entities[id].device_id, this._hass.states[id]?.attributes.teryt]).filter(([device, teryt]) => device && teryt));
    return this._ids().filter((id) => id.startsWith("event.") && codes[this._hass.entities[id].device_id]).map((entity) => {
      const device = this._hass.entities[entity].device_id, info = this._hass.devices[device] || {}, teryt = codes[device];
      return { entity, teryt, name: (info.name_by_user || info.name || entity).replace(/^Ostrzeżenia /, ""), powiat: names[teryt.slice(0, 4)], wojewodztwo: names[teryt.slice(0, 2)]?.replace(/^województwo /, "") };
    }).sort((a, b) => areaSize(a.teryt) - areaSize(b.teryt) || a.name.localeCompare(b.name, "pl"));
  }

  // Listy do formularzy, zawsze świeże
  _look() {
    const by = (a, b) => a.name.localeCompare(b.name, "pl", { numeric: true }), { devices, entities, states } = this._hass;
    return {
      places: this._places(),
      phones: Object.values(devices).filter((device) => (device.identifiers || []).some(([domain]) => domain === "mobile_app")).map((device) => ({ id: device.id, name: device.name_by_user || device.name || device.id })).sort(by),
      nodes: Object.keys(states).filter((id) => id.startsWith("select.") && id.includes("meshcore") && (states[id].attributes.options || []).some((option) => / \(\d{1,3}\)$/.test(option))).map((id) => ({ id, name: devices[entities[id]?.device_id]?.name || states[id].attributes.friendly_name || id })).sort(by),
      things: (domains) => Object.keys(states).filter((id) => domains.includes(id.split(".")[0]) && !entities[id]?.hidden && !entities[id]?.entity_category).map((id) => ({ id, name: states[id].attributes.friendly_name || id })).sort(by),
    };
  }

  // Formularz telefonu, domu albo radia pod nazwą automatyzacji. entity = null: nowa
  async _editAuto(kind, entity) {
    if (this._old?.some(([name]) => name === kind)) { this._toast("Najpierw kliknij „Zaktualizuj schematy” na górze Ustawień"); return; }
    try {
      const { Form, FORM_CSS } = await load("formularz");
      this._formStyle ||= this.shadowRoot.appendChild(el("style", {}, FORM_CSS));
      const id = entity && this._hass.states[entity]?.attributes.id, path = id && `config/automation/config/${id}`;
      const config = path ? await this._hass.callApi("GET", path) : null, input = config?.use_blueprint?.input || {};
      const close = () => { this._form = null; this._renderSetup(); };
      const form = new Form({ el, kind, alias: config?.alias, input, fresh: !entity, look: () => this._look(), close,
        addArea: () => window.open("/config/integrations/integration/alarm_gov_pl", "_blank"),
        edit: entity && (() => this._go(`/config/automation/edit/${id}`)),
        save: async (alias, next) => { await this._saveAuto(kind, path, config, next); this._toast("Zapisane w automatyzacji"); this._form = null; await this._checkSetup(); if (kind === "meshcore" && !entity) this._openRow(this._hass.states[this._used.meshcore[0]]?.attributes.id, null); },
        remove: entity && (async () => { await this._hass.callApi("DELETE", path); await this._until(async () => !(await this._related(kind)).includes(entity)); this._form = null; await this._checkSetup(); }) });
      this._form = { kind, entity, form };
      this._edit = null;
      this._renderSetup();
      form.node.scrollIntoView({ block: "nearest" });
    } catch (err) { this._toast(`Nie udało się otworzyć: ${err.body?.message || err.message}`); }
  }

  // Home Assistant wczytuje automatyzację chwilę po zapisie, więc czekamy, aż ją zobaczy
  async _until(check) {
    for (let n = 0; n < 15; n += 1) {
      if (await check()) return;
      await new Promise((done) => setTimeout(done, 400));
    }
  }

  async _related(kind) { return (await this._hass.callWS({ type: "search/related", item_type: "automation_blueprint", item_id: BLUEPRINTS[kind] })).automation || []; }

  async _saveAuto(kind, path, before, input) {
    const next = { ...input };
    if (kind === "meshcore") {
      const { nodes } = this._look();
      if (![next.lista_kanalow ?? []].flat().length && nodes.length === 1) next.lista_kanalow = [nodes[0].id];
      next.pary ??= [];
      if (!next.pamiec) next.pamiec = await this._memory();
    }
    if (!path) {
      const saved = await this._hass.callWS({ type: "blueprint/list", domain: "automation" });
      if (!saved[BLUEPRINTS[kind]]) await this._saveBlueprint(kind, await this._bundled(kind));
      const taken = new Set(Object.values(this._hass.states).map((state) => state.attributes.friendly_name)), start = { telefon: `Ostrzeżenia na telefon: ${next.kto}`, dom: "Alarm w domu", meshcore: "Ostrzeżenia na radio" }[kind];
      let alias = start;
      for (let n = 2; taken.has(alias); n += 1) alias = `${start} ${n}`;
      const count = (await this._related(kind)).length;
      await this._hass.callApi("POST", `config/automation/config/${Date.now()}`, { alias, description: "", use_blueprint: { path: BLUEPRINTS[kind], input: next } });
      await this._until(async () => (await this._related(kind)).length > count);
      return;
    }
    const now = await this._hass.callApi("GET", path);
    if (JSON.stringify(now.use_blueprint) !== JSON.stringify(before.use_blueprint)) throw new Error("ktoś w tym czasie zmienił tę automatyzację. Kliknij „Anuluj” i otwórz ją jeszcze raz.");
    await this._hass.callApi("POST", path, { ...now, use_blueprint: { ...now.use_blueprint, input: next } });
  }

  // Pomocnik, w którym schemat radiowy pamięta, co i dokąd wysłał
  async _memory() {
    const made = await this._hass.callWS({ type: "input_text/create", name: "Ostrzeżenia na radio, pamięć wysłanych", max: 255, icon: "mdi:radio-tower" });
    let found;
    await this._until(async () => (found = (await this._hass.callWS({ type: "config/entity_registry/list" })).find((item) => item.platform === "input_text" && item.unique_id === made.id)));
    if (!found) throw new Error("Home Assistant nie utworzył pomocnika na pamięć wysłanych");
    return found.entity_id;
  }

  // Które automatyzacje korzystają ze schematów i czy schematy są aktualne
  async _checkSetup() {
    if (!this._hass.user?.is_admin) return;
    try {
      if (!this._hushed) await this._loadHushed();
      const saved = await this._hass.callWS({ type: "blueprint/list", domain: "automation" });
      const old = [];
      let lists = null;
      const used = {};
      for (const kind of Object.keys(BLUEPRINTS)) {
        used[kind] = [];
        if (!saved[BLUEPRINTS[kind]]) continue;
        const yaml = await this._bundled(kind);
        const version = schemaVersion(saved[BLUEPRINTS[kind]].metadata?.description);
        if (version < schemaVersion(yaml)) old.push([kind, yaml]);
        else if (kind === "meshcore" && version === schemaVersion(yaml) && this._lists[1].length && listsOf(saved[BLUEPRINTS[kind]].metadata) !== JSON.stringify(this._lists)) {
          lists = yaml; // ta sama wersja, tylko nowe obszary albo kanały
        }
        used[kind] = await this._related(kind);
      }
      // null = automatyzacja z pliku, której strona nie zapisze
      const configs = {};
      await Promise.all(Object.values(used).flat().map(async (entity) => {
        const id = this._hass.states[entity]?.attributes.id;
        configs[entity] = id ? await this._hass.callApi("GET", `config/automation/config/${id}`).catch((err) => (err.status_code === 404 ? null : undefined)) : null;
      }));
      this._configs = configs;
      this._byHand = await this._hass.callWS({ type: "alarm_gov_pl/changed_by_hand" }).catch(() => []);
      const units = await this._hass.callWS({ type: "alarm_gov_pl/areas" }).catch(() => []);
      this._units = Object.fromEntries(units.map((name) => [/\((PL|\d+)\)$/.exec(name)?.[1], name.replace(/,? ?\((PL|\d+)\)$/, "").replace(/,.*$/, "")]));
      this._tools ||= await load("formularz");
      this._regions = (saved[BLUEPRINTS.meshcore]?.metadata?.input?.regiony?.selector?.object?.fields?.region?.selector?.select?.options || []).map((item) => (item.value ? item : { value: item, label: item }));
      this._old = old;
      this._newLists = lists;
      this._used = used;
      this._renderSetup();
      this._loadRadio();
    } catch (err) {
      this._setup.hidden = true; // same podpowiedzi, reszta widoku działa bez nich
      if (this.isConnected) setTimeout(() => this._checkSetup(), 30000); // np. HA dopiero się uruchamia
    }
  }

  // Co na jaki kanał, ze wszystkich automatyzacji. Zmiana na stronie zapisuje się w tej samej automatyzacji
  async _loadRadio() {
    if (!this._radio || !this._hass.services?.meshcore && !this._hass.services?.meshtastic) return;
    const { rows = [], queue } = await this._hass.callWS({ type: "alarm_gov_pl/radio_rows" }).catch(() => ({}));
    this._queue = queue;
    // Brak czatu to nie błąd, więc kropka jest wtedy szara
    const [dot, name, about] = { ok: ["#43a047", "Kolejka czatu połączona", "Ostrzeżenia czekają na swoją kolej w czacie."], silent: ["#fb8c00", "Czat nie odpowiada", `Zauważone ${queue?.since ? when(new Date(queue.since * 1000).toISOString()) : "teraz"}. Na razie ostrzeżenia nadają się same.`], old: ["#8a8f98", "Czat bez kolejki", "Ta wersja czatu nie ma jeszcze kolejki nadawania. Ostrzeżenia nadają się same, po kolei."], none: ["#8a8f98", "Bez czatu", "Ostrzeżenia nadają się same, po kolei."] }[queue?.state] || [];
    this._link.replaceChildren(...(name ? [el("span", { className: "dot", style: `background:${dot}` }), el("span", {}, el("b", {}, name), el("span", { className: "muted" }, about)),
      ...(queue.state === "ok" ? [el("button", { className: "b", type: "button", ariaLabel: "Otwórz kolejkę", onclick: () => this._go("/mesh-radio-chat#settings.queue") }, "Otwórz")] : [])] : []));
    this._link.hidden = !name;
    this._rows = rows;
    this._drawRows();
    this._sectionStates();
  }

  _drawRows() {
    const how = { pytaj: "po pytaniu", samo: "po pytaniu, P1 także bez odpowiedzi", "od razu": "od razu" };
    const rows = this._rows || [], autos = this._used?.meshcore || [], edit = this._edit, form = this._form?.kind === "meshcore" && this._form, look = this._look(), old = this._oldRadio();
    this._adders.meshcore.parentNode.hidden = autos.length > 0 || !!form; // następne wiersze dodaje się w spisie
    if (!autos.length) { this._radio.replaceChildren(...(form ? [box("Nowe radio", form.form.node)] : [])); return; }
    const codeOf = (area) => /(PL|\d{2,7})\)?\s*$/.exec(area)?.[1];
    const about = (row) => {
      if (old.includes(row.id) || !row.switches) return "";
      const place = look.places.find((item) => item.teryt === codeOf(row.area));
      return place ? this._tools.switchText(row.switches, place.teryt) : "";
    };
    const lost = (row) => !old.includes(row.id) && row.switches && !look.places.some((item) => item.teryt === codeOf(row.area));
    const line = (row) => {
      const mine = edit?.id === row.id && edit.at === row.at;
      if (mine && !this._saving) return edit.node;
      return el("div", { className: `entry${mine ? " new" : this._saving ? " waits" : ""}` },
        el("div", { className: "what2" }, el("b", {}, row.area.replace(/ \((PL|\d+)\)$/, "")), el("span", { className: `net ${row.net}` }, row.net === "meshtastic" ? "Meshtastic" : "MeshCore"),
          el("div", { className: "muted" }, [row.channel, row.levels.join(", "), how[row.how] || row.how, about(row)].filter(Boolean).join(" · ")),
          lost(row) ? el("div", { className: "bad" }, "Tego obszaru nie ma w integracji, więc nic tu nie przyjdzie.") : null,
          mine ? el("div", { className: "busy", role: "status" }, "Zapisuję w automatyzacji…") : null),
        mine ? null : el("button", { className: "b", type: "button", ariaLabel: `Zmień: ${row.area}, ${row.channel}`, disabled: !!this._saving, onclick: () => this._openRow(row.id, row.at) }, "Zmień"));
    };
    const ids = autos.map((id) => this._hass.states[id]?.attributes.id).filter(Boolean);
    const fresh = edit?.at === null ? (this._saving ? el("div", { className: "entry new" }, el("div", { className: "busy", role: "status" }, "Zapisuję w automatyzacji…")) : edit.node) : null;
    this._radio.replaceChildren(
      ...old.map((id) => this._switchRules(id, look)),
      el("section", { className: "st-box" },
        el("h3", { className: "st-bar" }, el("span", {}, "Co na jaki kanał"), ids.length ? el("button", { className: "b", type: "button", ariaLabel: "Dodaj wiersz", disabled: !!this._saving, onclick: () => this._openRow(ids[0], null) }, "+ Dodaj") : null),
        ...[fresh, ...rows.map(line)].filter(Boolean),
        rows.length || fresh ? "" : el("div", { className: "muted" }, "Nie ma jeszcze żadnego wiersza, więc nic nie jest nadawane.")));
  }

  // Automatyzacje radiowe sprzed 0.26, numery
  _oldRadio() {
    return (this._used?.meshcore || []).filter((entity) => this._tools?.isOld("meshcore", this._configs?.[entity]?.use_blueprint?.input)).map((entity) => this._hass.states[entity]?.attributes.id).filter(Boolean);
  }

  // Przejście całej automatyzacji radiowej na nowe zasady
  _switchRules(id, look) {
    const entity = this._used.meshcore.find((item) => this._hass.states[item]?.attributes.id === id), config = this._configs[entity], input = config.use_blueprint.input;
    const codeOf = (area) => /(PL|\d{2,7})\)?\s*$/.exec(area || "")?.[1], placeOf = (row) => look.places.find((item) => item.teryt === codeOf(row.obszar));
    const gone = [...new Set(input.pary.filter((row) => !placeOf(row)).map((row) => row.obszar.replace(/ \((PL|\d+)\)$/, "")))];
    const why = el("div", { className: "bad", role: "alert" });
    const button = el("button", { className: "b", type: "button", disabled: gone.length > 0, onclick: () => this._during(button, "Zapisuję w automatyzacji…", async () => {
      try {
        const pary = input.pary.map((row) => ({ ...row, ...this._tools.withSwitches({}, placeOf(row).teryt) }));
        await this._saveAuto("meshcore", `config/automation/config/${id}`, config, { ...input, zrodlo: "", pary });
        this._toast("Zapisane w automatyzacji");
        await this._reloadRows((rows) => rows.every((row) => row.id !== id || row.switches));
        await this._checkSetup();
      } catch (err) { why.textContent = `Nie udało się: ${err.body?.message || err.message}`; }
    }) }, "Przejdź na nowe zasady");
    return box("Działa po staremu", el("div", { className: "muted" }, "Kanał dostaje też ostrzeżenia dla mniejszych miejsc, które leżą w jego obszarze. Według nowych zasad dostaje tylko ostrzeżenia dla swojego obszaru i te, które włączysz przy wierszu. Dla mniejszych miejsc służy tam „części województwa”."),
      gone.length ? el("div", {}, `Nie ma w integracji: ${gone.join(", ")}. Dodaj albo zmień w wierszu na inny obszar.`) : null, why,
      el("div", { className: "btns" }, button, gone.length ? el("button", { className: "b", type: "button", onclick: () => window.open("/config/integrations/integration/alarm_gov_pl", "_blank") }, "+ Dodaj obszar w integracji") : null));
  }

  // Czytamy wiersze, aż będzie w nich to, co zapisane
  async _reloadRows(good) {
    await this._until(async () => { const { rows = [] } = await this._hass.callWS({ type: "alarm_gov_pl/radio_rows" }); return good(rows); });
    await this._loadRadio();
  }

  // at = null: nowy wiersz
  async _openRow(id, at) {
    if (this._saving || !id) return;
    if (this._old?.some(([kind]) => kind === "meshcore")) { this._toast("Najpierw kliknij „Zaktualizuj schematy” na górze Ustawień"); return; }
    const path = `config/automation/config/${id}`, turn = this._turnRow = {};
    try {
      const [{ editor, inputsOf, markOf }, tools, config] = await Promise.all([load("kanaly"), load("formularz"), this._hass.callApi("GET", path)]);
      if (turn !== this._turnRow) return; // w tym czasie kliknięto inny wiersz
      const seen = this._rows.find((row) => row.id === id && row.at === at), row = inputsOf(config)?.pary?.[at];
      // Automatyzacja bez schematu albo zmieniona po wczytaniu strony
      if (!inputsOf(config)) { this._go(`/config/automation/edit/${id}`); return; }
      if (at !== null && (row?.obszar !== seen?.area || row?.kanal !== seen?.channel)) { this._toast("Ten wiersz zmienił się w automatyzacji, lista jest odświeżona"); this._loadRadio(); return; }
      const close = () => { this._edit = null; this._drawRows(); }, mark = markOf(config);
      const save = async (next) => {
        const now = await this._hass.callApi("GET", path).catch((err) => { throw new Error(`Nie udało się odczytać automatyzacji: ${err.body?.message || err.message || "brak połączenia"}`); });
        if (markOf(now) !== mark) throw new Error("Ktoś w tym czasie zmienił tę automatyzację. Kliknij „Anuluj” i otwórz wiersz jeszcze raz.");
        // Wszystko poza wierszami i regionami bierzemy z tego, co jest teraz
        const input = { ...inputsOf(now), pary: inputsOf(next).pary, ...("zrodlo" in inputsOf(now) ? { zrodlo: inputsOf(next).zrodlo } : {}), ...(inputsOf(next).regiony ? { regiony: inputsOf(next).regiony } : {}) };
        const ready = { ...now, use_blueprint: { ...now.use_blueprint, input } };
        await this._hass.callApi("POST", path, ready).catch((err) => { throw new Error(`Nie udało się zapisać: ${err.body?.message || err.message || "brak połączenia"}`); });
        // Przejście na nowe zasady patrzy na wiersze w tej kopii
        const entity = (this._used?.meshcore || []).find((item) => this._hass.states[item]?.attributes.id === id);
        if (entity) this._configs = { ...this._configs, [entity]: ready };
        const wanted = JSON.stringify(input.pary.map((item) => [item.obszar, item.kanal, item.poziomy, item.wysylanie || "pytaj", item.powiat, item.wojewodztwo, item.kraj, !!item.czesc]));
        await this._reloadRows((rows) => JSON.stringify(rows.filter((item) => item.id === id).map((item) => [item.area, item.channel, item.levels, item.how, item.switches?.powiat, item.switches?.wojewodztwo, item.switches?.kraj, !!item.switches?.czesc])) === wanted);
        this._toast("Zapisane w automatyzacji");
      };
      const saving = async (next) => {
        this._saving = true; this._drawRows();
        try { await save(next); this._edit = null; } finally { this._saving = false; this._drawRows(); }
      };
      const autos = (this._used?.meshcore || []).map((entity) => this._hass.states[entity]).filter((state) => state?.attributes.id);
      const others = at === null && autos.length > 1 ? el("label", {}, "Automatyzacja", el("select", { onchange: (ev) => this._openRow(ev.target.value, null) }, ...autos.map((state) => el("option", { value: state.attributes.id, selected: state.attributes.id === id }, state.attributes.friendly_name)))) : null;
      const channels = [...nodeChannels(this._hass.states).map((name) => ({ net: "meshcore", name, open: /^(#|public$)/i.test(name) })), ...(this._mesh || []).map((item) => ({ net: "meshtastic", ...item }))];
      const old = tools.isOld("meshcore", inputsOf(config));
      this._form = null;
      this._edit = { id, at, node: editor({ el, config, at, channels, regions: this._regions || [], save: saving, close, others, places: this._places(), addArea: () => window.open("/config/integrations/integration/alarm_gov_pl", "_blank"),
        start: (place) => (old ? {} : tools.withSwitches({}, place.teryt)), switches: (item, place, change) => (old ? [] : tools.switchRows(el, item, place, change)) }) };
      this._drawRows();
      this._edit.node.scrollIntoView({ block: "nearest" });
    } catch (err) {
      // Automatyzacja z pliku YAML nie ma zapisu przez stronę
      if (err.status_code === 404) this._toast("Tę automatyzację zmienisz tylko w pliku, z którego pochodzi");
      else this._toast(`Nie udało się otworzyć: ${err.body?.message || err.message}`);
    }
  }

  _setupState() {
    return Object.values(this._used || {}).flat().map((id) => `${id}=${this._hass.states[id]?.state}`).join();
  }

  // Wiersze MeshCore z obszarem, którego nie ma już w wykazie
  async _loadRows() {
    try { this._missing = await this._hass.callWS({ type: "alarm_gov_pl/missing_rows" }); } catch (err) { this._missing = []; }
    this._renderRegister();
  }

  // Obszar, którego nie ma już w wykazie, widzi każdy. Zmienia go administrator
  _renderRegister() {
    const found = this._ids().map((id) => this._hass.states[id]?.attributes.wykaz).filter(Boolean), rows = this._missing || [], admin = this._hass.user?.is_admin;
    const key = JSON.stringify([found, rows]);
    if (key === this._registerKey) return;
    this._registerKey = key;
    const tell = "Powiedz o tym administratorowi.";
    const notice = (title, text, ...nodes) => el("section", { className: "card notice" }, el("h2", {}, title), el("div", { className: "muted" }, text), ...nodes);
    const replace = async (button, area, teryt) => {
      button.disabled = true;
      try {
        await this._hass.callWS({ type: "alarm_gov_pl/replace_area", entry_id: area.wpis, teryt });
        this._toast("Obszar zmieniony");
        this._loadMine();
      } catch (err) { button.disabled = false; this._toast(`Nie udało się zapisać: ${err.message}`); }
    };
    const cards = found.filter((area) => area.brak).map((area) => {
      const text = `Gmina albo powiat mogły się połączyć lub zmienić granice. Na razie przychodzą ostrzeżenia dla obszaru „${area.zamiast}”, więc nic Cię nie ominie.`;
      if (!admin) return notice(`„${area.obszar}” nie ma już w wykazie obszarów`, `${text} ${tell}`);
      const list = el("select", { "aria-label": "Nowy obszar", disabled: true }, el("option", { value: "" }, "Wczytuję…"));
      const save = el("button", { className: "b", disabled: true, onclick: () => replace(save, area, list.value) }, "Zmień obszar");
      this._hass.callWS({ type: "alarm_gov_pl/area_choices", entry_id: area.wpis }).then((items) => {
        list.replaceChildren(el("option", { value: "" }, "Wybierz nowy obszar"), ...items.map(({ teryt, name }) => el("option", { value: teryt }, name)));
        list.disabled = false;
        list.onchange = () => { save.disabled = !list.value; };
      }, (err) => list.replaceChildren(el("option", { value: "" }, `Nie udało się wczytać: ${err.message}`)));
      return notice(`„${area.obszar}” nie ma już w wykazie obszarów`, text, el("div", { className: "btns", style: "margin-top:12px" }, list, save));
    });
    if (rows.length) {
      const names = rows.map((row) => `„${row.area}”`).join(", ");
      cards.push(notice("Kanał radiowy ma obszar, którego nie ma już w wykazie", `Dotyczy: ${names}. Ostrzeżenia wysłane tylko dla niego tam nie trafią. ${admin ? "Popraw wiersz w automatyzacji." : tell}`,
        ...(admin ? [el("div", { className: "btns", style: "margin-top:12px" }, el("button", { className: "b", onclick: () => this._go(`/config/automation/edit/${rows[0].id}`) }, "Popraw wiersz"))] : [])));
    }
    if (admin) for (const area of found.filter((item) => !item.brak)) {
      const save = el("button", { className: "b wide", onclick: () => replace(save, area, area.kod) }, "Zmień nazwę");
      cards.push(notice("Obszar ma nową nazwę w wykazie", `„${area.obszar}” to teraz „${area.nazwa}”. Ostrzeżenia przychodzą bez przerwy, zmieni się tylko nazwa.`, el("div", { className: "btns", style: "margin-top:12px" }, save)));
    }
    this._register.replaceChildren(...cards);
    this._register.hidden = !cards.length;
  }

  // Schowane komunikaty są na koncie. Do 0.20.1 były w przeglądarce, więc za pierwszym razem je przenosimy
  async _loadHushed() {
    let saved = null;
    try { saved = (await this._hass.callWS({ type: "frontend/get_user_data", key: ACCOUNT })).value; } catch (err) { /* zostanie to, co w przeglądarce */ }
    this._hushed = saved || {};
    let moved = false;
    for (const key of [OWN_STORE, OFF_STORE, LISTS_STORE]) {
      try {
        const old = JSON.parse(localStorage.getItem(key) || "null");
        if (old !== null && !(key in this._hushed)) { this._hushed[key] = old; moved = true; }
        localStorage.removeItem(key);
      } catch (err) { /* tryb prywatny */ }
    }
    if (moved) this._saveHushed();
  }

  _saveHushed() {
    this._hass.callWS({ type: "frontend/set_user_data", key: ACCOUNT, value: this._hushed }).catch((err) => this._toast(`Nie udało się zapisać: ${err.message}`));
  }

  _remembered(key) { return this._hushed?.[key] ?? null; }

  // Bez wartości komunikat znów się pokaże
  _remember(key, value = null) {
    if (value === null) delete this._hushed[key]; else this._hushed[key] = value;
    this._saveHushed();
    this._renderSetup();
  }

  // Każdy schowany komunikat można tu przywrócić
  _again(text, key, value) {
    return el("div", { className: "hushed" }, `${text} · `, el("button", { onclick: () => this._remember(key, value) }, "przypominaj znowu"));
  }

  // Trwający alarm dokończy się normalnie. Przerwany w połowie zostawiłby światła w kolorze ostrzeżenia
  async _turn(id, value) {
    this._asking = null;
    try {
      await this._hass.callService("automation", value ? "turn_on" : "turn_off", value ? {} : { stop_actions: false }, { entity_id: id });
    } catch (err) {
      this._toast(`Nie udało się ${value ? "włączyć" : "wyłączyć"}: ${err.message}`);
    }
    this._renderSetup();
  }

  // Podpowiedzi na górze i stan automatyzacji przy telefonach i domu
  _renderSetup() {
    this._shownState = this._setupState();
    const name = (id) => this._hass.states[id]?.attributes.friendly_name || id;
    const on = (id) => this._hass.states[id]?.state === "on";
    for (const [kind, ids] of Object.entries(this._used)) {
      this._status[kind].replaceChildren(...ids.flatMap((id) => {
        const state = this._hass.states[id], broken = !["on", "off"].includes(state?.state);
        const config = this._configs?.[id], open = this._form?.entity === id, locked = config === null;
        const about = locked ? "ustawiona w pliku, ta strona jej nie zmieni" : config?.use_blueprint ? this._tools.describe(kind, config.use_blueprint.input || {}, this._look()) : "";
        const link = el("button", { className: "status", type: "button", onclick: () => (locked ? this._go(`/config/automation/dashboard`) : open ? this._form.form.close() : this._editAuto(kind, id)) },
          el("span", { className: "dot", style: `background:${broken ? "#e53935" : on(id) ? "#43a047" : "#fb8c00"}` }),
          el("span", {}, name(id), ...(broken ? [": ", el("b", {}, "nie działa, sprawdź ustawienia")] : []), about ? el("div", { className: "muted" }, about) : null), locked ? null : el("span", { ariaHidden: "true" }, open ? "▴" : "▾"));
        link.ariaExpanded = String(!!open);
        const inside = open ? [this._form.form.node] : [];
        if (broken) return [link, ...inside];
        const ask = (value) => { this._asking = value; this._renderSetup(); };
        const toggle = el("input", { type: "checkbox", className: "sw", checked: on(id), onchange: () => (on(id) ? ask(id) : this._turn(id, true)) });
        toggle.setAttribute("role", "switch");
        toggle.setAttribute("aria-label", name(id));
        const row = el("div", { className: "auto" }, link, toggle);
        const meant = this._remembered(OFF_STORE) || [];
        if (!on(id) && meant.includes(id)) return [row, ...inside, this._again("wyłączona celowo", OFF_STORE, meant.filter((other) => other !== id))];
        if (this._asking !== id || !on(id)) return [row, ...inside];
        return [row, el("div", { className: "ask", role: "alert" }, `Wyłączyć? ${OFF_WARNINGS[kind]}`,
          el("div", { className: "btns" }, el("button", { className: "b", onclick: () => this._turn(id, false) }, "Wyłącz"),
            el("button", { className: "b", onclick: () => ask(null) }, "Anuluj"))), ...inside];
      }), ...(this._byHand || []).filter((item) => item.kind === kind).map(({ entity_id: id }) => el("div", { className: "auto" }, el("div", { className: "hand" }, name(id), el("div", { className: "muted" }, "Zmieniona ręcznie, tej strona nie ustawia.")),
        el("button", { className: "b", type: "button", onclick: () => this._go(`/config/automation/edit/${this._hass.states[id]?.attributes.id}`) }, "Otwórz automatyzację"))),
      ...(kind !== "meshcore" && this._form?.kind === kind && !this._form.entity ? [this._form.form.node] : []));
      if (kind !== "meshcore") this._adders[kind].parentNode.hidden = this._form?.kind === kind && !this._form.entity;
    }
    this._form?.form.tick();
    if (this._radio && this._rows) this._drawRows();

    const cards = [];
    const notice = (title, text, ...buttons) => cards.push(el("section", { className: "card notice" },
      el("h2", {}, title), el("div", { className: "muted" }, text),
      el("div", { className: "btns", style: "margin-top:12px" }, ...buttons)));
    const phones = this._used.telefon;
    if (!phones.length && !this._remembered(OWN_STORE)) {
      notice("Nikt nie dostaje jeszcze powiadomień",
        `Ostrzeżenia widać na razie tylko tutaj. Kliknij „Dodaj telefon”, wybierz telefon i obszar, potem zapisz.`,
        el("button", { className: "b", onclick: () => { this._show("Ustawienia"); this._sections?.show("telefony"); this._editAuto("telefon", null); } }, "Dodaj telefon"),
        el("button", { className: "b", onclick: () => this._remember(OWN_STORE, 1) }, "Mam własną automatyzację"));
    }
    if (!phones.length && this._remembered(OWN_STORE)) this._status.telefon.replaceChildren(this._again("Masz własną automatyzację", OWN_STORE));
    // Celowo wyłączone nie przypominają się, dopóki ktoś ich nie włączy i znów nie wyłączy
    const all = Object.values(this._used).flat();
    const accepted = (this._remembered(OFF_STORE) || []).filter((id) => all.includes(id) && !on(id));
    if (accepted.length !== (this._remembered(OFF_STORE) || []).length) {
      this._hushed[OFF_STORE] = accepted;
      this._saveHushed();
    }
    const off = all.filter((id) => !on(id) && !accepted.includes(id));
    if (off.length) {
      notice(phones.length && !phones.some(on) ? "Żaden telefon nie dostaje powiadomień" : "Część powiadomień jest wyłączona",
        `Nie zadziała: ${off.map(name).join(", ")}.`,
        el("button", { className: "b", onclick: async () => {
          try {
            await this._hass.callService("automation", "turn_on", {}, { entity_id: off });
            this._toast("Włączone");
          } catch (err) {
            this._toast(`Nie udało się włączyć: ${err.message}`);
          }
        } }, "Włącz"),
        el("button", { className: "b", onclick: () => this._remember(OFF_STORE, [...accepted, ...off]) }, "To celowe"));
    }
    if (this._old.length) {
      const button = el("button", { className: "b wide", onclick: async () => {
        if (!confirm("Zaktualizować schematy? Ustawienia automatyzacji zostaną. Jeśli ktoś zmieniał sam plik schematu, te zmiany przepadną.")) return;
        button.disabled = true;
        try {
          for (const [kind, yaml] of this._old) await this._saveBlueprint(kind, yaml);
          this._toast("Schematy zaktualizowane, Twoje ustawienia zostały bez zmian");
        } catch (err) {
          this._toast(`Nie udało się zaktualizować schematów: ${err.message}`);
        }
        this._checkSetup();
      } }, "Zaktualizuj schematy");
      notice("Jest nowsza wersja schematów",
        `Dotyczy: ${this._old.map(([kind]) => BLUEPRINT_NAMES[kind]).join(", ")}. Wybrane przez Ciebie ustawienia zostaną.`, button);
    }
    const lists = JSON.stringify(this._lists);
    if (this._newLists && this._remembered(LISTS_STORE) !== lists) {
      const button = el("button", { className: "b", onclick: async () => {
        if (!confirm("Zaktualizować listy w schemacie MeshCore? Ustawienia automatyzacji zostaną. Jeśli ktoś zmieniał sam plik schematu, te zmiany przepadną.")) return;
        button.disabled = true;
        try {
          await this._saveBlueprint("meshcore", this._newLists);
          this._toast("Listy zaktualizowane, Twoje ustawienia zostały bez zmian");
        } catch (err) {
          this._toast(`Nie udało się zaktualizować list: ${err.message}`);
        }
        this._checkSetup();
      } }, "Zaktualizuj listy");
      notice("Zmieniła się lista obszarów lub kanałów",
        "Schemat MeshCore pokazuje do wyboru starą listę. Wybrane przez Ciebie obszary i kanały działają dalej.", button,
        el("button", { className: "b", onclick: () => this._remember(LISTS_STORE, lists) }, "Pomiń"));
    }
    if (this._newLists && this._remembered(LISTS_STORE) === lists) this._status.meshcore.append(this._again("Zmieniona lista obszarów lub kanałów, pominięta", LISTS_STORE));
    this._sectionStates();
    this._setup.replaceChildren(...cards);
    this._setup.hidden = !cards.length;
  }
}

if (!customElements.get("alarm-gov-pl-panel")) customElements.define("alarm-gov-pl-panel", AlarmGovPlPanel);
