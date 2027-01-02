// Karta „Ostrzeżenia – mapa Polski” na całą zakładkę dashboardu. W czasie alarmu ma też przyciski uciszania. Bez zewnętrznych bibliotek.
// Bez „-map” w nazwie: Kiosk Satellite uznałby kartę za mapę do przesuwania i blokował zmianę zakładek palcem
const TYPE = "alarm-gov-pl-kraj";
const LEVELS = { P1: "alarm", P2: "ostrzeżenie", P3: "uwaga", P4: "informacja" };
const DEFAULT_COLORS = { P1: "#e53935", P2: "#fb8c00", P3: "#fbc02d", P4: "#1e88e5" };
const STATUS = { active: "trwa", cancelled: "odwołane", updated: "zastąpione nowszym", expired: "zakończone" };
const DEFAULTS = { days: 7, levels: Object.keys(LEVELS), exercises: true, silence: true };
const DAY = 864e5;
const VERSION = new URL(import.meta.url).search;

const levelOf = (alert) => (LEVELS[alert.priority] ? alert.priority : "P1"); // nieznany poziom traktuj jak pilny
const worst = (alerts) => alerts.map(levelOf).sort()[0];

// Dane z obszaru „cała Polska”, a gdy go nie ma, ze wszystkich dodanych obszarów
export function collect(hass) {
  const areas = {};
  for (const entity of Object.values(hass.entities)) {
    if (entity.platform !== "alarm_gov_pl" || !entity.device_id) continue;
    const area = areas[entity.device_id] ??= {};
    const state = hass.states[entity.entity_id];
    if (entity.translation_key === "active") area.active = state?.attributes.alerts ?? null;
    if (entity.translation_key === "history") area.history = state?.attributes.history ?? [];
    if (entity.translation_key === "connection") {
      area.teryt = state?.attributes.teryt;
      area.gone = state?.attributes.wykaz?.brak && state.attributes.wykaz;
    }
  }
  const all = Object.values(areas).filter((area) => area.active !== undefined);
  const country = all.find((area) => area.teryt === "PL");
  const used = country ? [country] : all;
  const active = new Map(), past = new Map();
  for (const area of used) for (const alert of area.active || []) active.set(alert.identifier, { ...alert, status: "active" });
  for (const area of used) {
    for (const entry of area.history || []) {
      if (!active.has(entry.identifier)) past.set(entry.identifier, entry);
    }
  }
  const newest = (a, b) => (Date.parse(b.sent) || 0) - (Date.parse(a.sent) || 0);
  return {
    gone: Object.values(areas).map((area) => area.gone).filter(Boolean), areas: used.length, whole: !!country, missing: used.some((area) => !Array.isArray(area.active)),
    active: [...active.values()].sort((a, b) => levelOf(a).localeCompare(levelOf(b)) || newest(a, b)),
    past: [...past.values()].sort(newest),
  };
}

export function filter(data, { levels, days, exercises, region }, now = Date.now()) {
  const fits = (alert) => levels.includes(levelOf(alert)) && (exercises || !alert.exercise)
    && (!region || (alert.voivodeship_codes || []).includes(region));
  return {
    active: data.active.filter(fits),
    past: data.past.filter((entry) => fits(entry) && now - new Date(entry.sent) < days * DAY),
  };
}

// Które powiaty zaznaczyć, a które województwa całe. counties = kształty powiatów z powiaty.json
export function paint(alerts, region, counties) {
  const mine = Object.keys(counties).filter((code) => code.startsWith(region));
  const level = {}, whole = [];
  for (const alert of alerts) {
    if (!(alert.voivodeship_codes || []).includes(region)) continue;
    const parts = (alert.county_codes || []).filter((code) => code.startsWith(region) && counties[code]);
    // Bez listy powiatów (starszy wpis) albo ze wszystkimi: całe województwo
    if (!parts.length || parts.length === mine.length || alert.whole_codes?.includes(region)) { whole.push(alert); continue; }
    for (const code of parts) level[code] = [level[code], levelOf(alert)].filter(Boolean).sort()[0];
  }
  const all = whole.length ? worst(whole) : "";
  // Powiat o niższym poziomie niż całe województwo niczego nie dodaje
  for (const code of Object.keys(level)) if (all && level[code] >= all) delete level[code];
  return { whole: all, level };
}

// Obszar jednego ostrzeżenia: województwa w całości i osobne powiaty
export function extent(alert, counties) {
  const whole = [], parts = [];
  for (const region of alert.voivodeship_codes || []) {
    const { whole: all, level } = paint([alert], region, counties);
    if (all) whole.push(region); else parts.push(...Object.keys(level).sort());
  }
  return { whole, parts };
}

const many = (n, one, few, more) => `${n} ${n === 1 ? one : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? few : more}`;
// Nadawca bywa w opisie niedokładny, a kody decydują, kto dostanie ostrzeżenie. null = opis się zgadza
export function placesOf(alert, counties, shapes) {
  const { whole, parts } = extent(alert, counties), text = String(alert.area || "").toLowerCase();
  // Bez końcówki, bo opis bywa odmieniony: „powiatu żywieckiego”
  const said = (name) => text.includes(name.toLowerCase().replace(/i$/, "")), partial = alert.partial_codes || [];
  if (!text || !parts.length && !whole.length || /cał(a|ej) polsk|cały kraj/.test(text)) return null;
  const silent = parts.filter((code) => !partial.includes(code) && !said(counties[code][0]) && !said(shapes[code.slice(0, 2)]?.[0] || "?"));
  if (!silent.length && whole.every((code) => said(shapes[code]?.[0] || ""))) return null;
  const titleOf = (code) => (/^\p{Lu}/u.test(counties[code][0]) ? counties[code][0] : `powiat ${counties[code][0]}`);
  const regions = [...new Set(parts.map((code) => code.slice(0, 2)))], land = (code) => shapes[code]?.[0] || code;
  const some = parts.length <= 3 ? parts.map(titleOf).join(", ") : `${many(parts.length, "powiat", "powiaty", "powiatów")} w ${regions.length === 1 ? `woj. ${land(regions[0])}` : `${regions.length} województwach`}`;
  const all = whole.length > 3 ? `całe ${many(whole.length, "województwo", "województwa", "województw")}` : whole.map((code) => `całe woj. ${land(code)}`).join(", ");
  const list = [...whole.map((code) => `${land(code)}: całe województwo`), ...regions.map((region) => `${land(region)}: ${parts.filter((code) => code.startsWith(region)).map((code) => counties[code][0]).join(", ")}`)];
  return { short: [all, some].filter(Boolean).join(", "), full: `Obszar według kodów ostrzeżenia:\n${list.join("\n")}\nNadawca wpisał: ${alert.area}` };
}

// Jest co wyciszać: wisi plansza albo działa automatyzacja „Alarm w domu”
export function ringing(alarm, states) {
  return !!alarm?.allowed && (alarm.board || alarm.automations.some((id) => states[id]?.attributes.current > 0));
}

const CSS = `
:host{display:block}
ha-card{display:block;container-type:inline-size;padding:16px;box-sizing:border-box;background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--ha-card-border-color,var(--divider-color));border-radius:var(--ha-card-border-radius,12px);font-size:14px;line-height:1.4;color:var(--primary-text-color)}
button{font:inherit;color:inherit;cursor:pointer}
button:focus-visible,summary:focus-visible,path:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
.silence{display:block;width:100%;min-height:64px;margin-bottom:16px;padding:12px 16px;border:0;border-radius:12px;background:#c62828;color:#fff;font-size:22px;font-weight:600}
.silence:disabled{opacity:.7}
.silence.phone{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff))}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:16px}
.level{display:flex;align-items:center;gap:8px;min-height:40px;padding:4px 14px;border-radius:20px;border:1px solid var(--divider-color);background:none}
.level i{width:12px;height:12px;border-radius:50%;flex:none}
.level b{font-weight:600;font-variant-numeric:tabular-nums}
.level[aria-pressed=false]{opacity:.5;text-decoration:line-through}
.seg{display:flex;border:1px solid var(--divider-color);border-radius:20px;overflow:hidden}
.seg button{min-height:40px;padding:4px 14px;border:0;background:none}
.seg [aria-pressed=true]{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff))}
.push{margin-left:auto}
.body{display:grid;gap:24px;grid-template-columns:minmax(0,1fr)}
.maphead{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;min-height:42px}
svg{display:block;width:100%;max-height:72vh;margin-top:8px}
path{stroke:var(--ha-card-background,var(--card-background-color,#fff));stroke-width:2;stroke-linejoin:round;cursor:pointer;transition:opacity .15s;outline-offset:-2px}
path:hover{opacity:.8}
.dim{opacity:.35}
.picked{stroke:var(--primary-text-color);stroke-width:calc(5px * var(--k,1))}
path:focus-visible{outline-width:calc(2px * var(--k,1))}.picked:focus-visible{outline:none}
text{pointer-events:none;text-anchor:middle;font-family:inherit;font-size:var(--t,34px);font-weight:500}
text.name{display:none}
.halo{paint-order:stroke;stroke:var(--ha-card-background,var(--card-background-color,#fff));stroke-width:.22em;stroke-linejoin:round}
.county{pointer-events:none}.county:hover{opacity:1}.county.on{pointer-events:auto;cursor:pointer}
.mark{pointer-events:none}.mark path{transition:none}.one .count{display:none}.one .name{fill:var(--primary-text-color)!important}
.only{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:4px 12px;margin-top:8px;padding:8px 14px;border:1px solid var(--primary-color);border-radius:12px}.only:empty{display:none}.only button{min-height:40px;padding:0;border:0;background:none;color:var(--primary-color)}
.ring{fill:none;stroke:var(--primary-text-color);transform-box:fill-box;transform-origin:center;animation:ring 1.6s ease-out infinite}
@keyframes ring{from{transform:scale(.55);opacity:1}to{transform:scale(1.25);opacity:0}}
@media (prefers-reduced-motion:reduce){.ring{animation:none}}
h3{font-size:16px;font-weight:500;margin:0 0 4px;display:flex;gap:8px;align-items:baseline}
h3 span{color:var(--secondary-text-color);font-weight:400}
h3:not(:first-child){margin-top:24px}
h4{font-size:13px;font-weight:500;margin:16px 0 0;color:var(--secondary-text-color)}
details{border-left:5px solid;padding:10px 0 10px 12px;margin-top:8px}
details.over .title{color:var(--secondary-text-color)}details.lit{background:var(--secondary-background-color)}
.show{justify-self:start;margin-top:10px;padding:6px 0;min-height:40px;border:0;background:none;color:var(--primary-color)}
.map{scroll-margin-top:72px}
summary{cursor:pointer;list-style:none;display:grid;gap:2px}
summary::-webkit-details-marker{display:none}
.title{font-weight:500;overflow-wrap:anywhere}
.changed{display:inline-block;padding:0 8px;border:1px solid var(--secondary-text-color);border-radius:10px;font-size:.8em;font-weight:400;color:var(--secondary-text-color)}
.muted{color:var(--secondary-text-color);overflow-wrap:anywhere}
.do{margin-top:4px;white-space:pre-line;overflow-wrap:anywhere}
.more{margin-top:8px;white-space:pre-line;overflow-wrap:anywhere;display:grid;gap:8px}
.note{padding:12px;border:1px solid var(--warning-color,#ffa600);border-radius:8px;margin-bottom:16px}
.foot{margin-top:24px;font-size:12px}
@container (min-width:560px){svg{--t:24px}text.name{display:block}}
@container (min-width:900px){.body{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.show{display:none}.map{position:sticky;top:72px;align-self:start}svg{--t:22px}}`;

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((child) => child || child === 0));
  return node;
};
const pressed = (node, value) => { node.setAttribute("aria-pressed", String(value)); return node; };
const svg = (tag, attributes, text) => {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text) node.textContent = text;
  return node;
};
const ink = (color) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  return r * 299 + g * 587 + b * 114 > 150000 ? "#000" : "#fff";
};
const outline = (county) => county && county[3].map((ring) => `M${ring.map((v) => v / 10).join(" ")}z`).join("");
// Skrajne punkty: lewy, prawy, górny, dolny
const bounds = (rings) => {
  const range = (odd) => rings.flatMap((ring) => ring.filter((_, i) => i % 2 === odd)).reduce(([low, high], v) => [Math.min(low, v / 10), Math.max(high, v / 10)], [Infinity, -Infinity]);
  return [...range(0), ...range(1)];
};
const mouse = (node, enter, leave) => {
  node.addEventListener("pointerenter", (ev) => { if (ev.pointerType === "mouse") enter(); });
  node.addEventListener("pointerleave", (ev) => { if (ev.pointerType === "mouse") leave(); });
};
const hour = (iso) => new Date(iso).toLocaleTimeString("pl", { hour: "2-digit", minute: "2-digit" });
const midnight = (value) => new Date(value).setHours(0, 0, 0, 0);
const dayName = (iso) => {
  const ago = Math.round((midnight(Date.now()) - midnight(iso)) / DAY);
  const date = new Date(iso).toLocaleDateString("pl", { weekday: "long", day: "numeric", month: "long" });
  return ago === 0 ? "dziś" : ago === 1 ? "wczoraj" : date;
};
const when = (iso) => {
  const date = new Date(iso);
  const days = Math.round((new Date(date).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
  const name = { "-1": "wczoraj, ", 0: "dziś, ", 1: "jutro, " }[days] || "";
  return `${name}${date.toLocaleDateString("pl", { day: "2-digit", month: "2-digit" })}, ${date.toLocaleTimeString("pl", { hour: "2-digit", minute: "2-digit" })}`;
};
const until = ({ expires, previous_expires: before }) => {
  if (!expires) return "do odwołania";
  const to = (iso) => `do ${when(iso)}`.replace("jutro", "jutra");
  const change = before ? Date.parse(expires) - Date.parse(before) : 0;
  return change ? `${change > 0 ? "przedłużone" : "skrócone"} ${to(expires)} (było ${to(before)})` : to(expires);
};

class AlarmGovPlMapa extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._colors = DEFAULT_COLORS;
    this._open = new Set();
    this._texts = {};
    this._view = { region: "", period: false };
    this._reload = () => this._loadColors();
  }

  static getStubConfig() { return { ...DEFAULTS, days: "7" }; } // lista wyboru zna tylko teksty

  static getConfigForm() {
    const labels = { days: "Historia z ostatnich", levels: "Poziomy", exercises: "Pokazuj ćwiczenia", silence: "Pokazuj przyciski uciszania alarmu" };
    const helpers = {
      days: "Na karcie możesz to w każdej chwili przełączyć.",
      levels: "Nic nie zaznaczone = wszystkie. Na karcie też można je włączać i wyłączać.",
      silence: "Pojawia się tylko podczas alarmu w domu i tylko na kontach, które mogą go wyciszyć (Alerty → Ustawienia).",
    };
    return {
      schema: [
        { name: "days", selector: { select: { mode: "dropdown", options: [
          { value: "1", label: "1 dzień" }, { value: "7", label: "7 dni" }, { value: "30", label: "30 dni" }] } } },
        { name: "levels", selector: { select: { multiple: true, mode: "list",
          options: Object.entries(LEVELS).map(([value, name]) => ({ value, label: `${value} ${name}` })) } } },
        { name: "exercises", selector: { boolean: {} } },
        { name: "silence", selector: { boolean: {} } },
      ],
      computeLabel: (field) => labels[field.name],
      computeHelper: (field) => helpers[field.name],
    };
  }

  setConfig(config) {
    this._config = { ...DEFAULTS, ...config };
    this._levels = new Set(this._config.levels?.length ? this._config.levels : DEFAULTS.levels);
    this._days = Number(this._config.days) || DEFAULTS.days;
    this._watch();
    this._update();
  }

  set hass(hass) {
    this._hass = hass;
    this._watch();
    if (!this._asked) {
      this._asked = true;
      this._loadColors();
      import(`./wojewodztwa.js${VERSION}`).then((shapes) => { this._shapes = shapes; this._update(); }, () => {});
      fetch(new URL(`powiaty.json${VERSION}`, import.meta.url)).then((answer) => answer.json()).then((data) => { this._counties = data.powiaty; this._update(); }, () => {});
    }
    if (hass.themes !== this._themes) { this._themes = hass.themes; import(`./styl.js${VERSION}`).then(({ paint }) => paint(this), () => {}); }
    const rings = ringing(this._alarm, hass.states);
    if (rings !== this._rings) {
      this._rings = rings;
      this.dispatchEvent(new CustomEvent("alarm-gov-pl-dzwoni", { detail: rings }));
    }
    const phone = !!this._alarm?.phone;
    if (phone !== this._phone) {
      this._phone = phone;
      this.dispatchEvent(new CustomEvent("alarm-gov-pl-telefon", { detail: phone }));
    }
    // Rysuj od nowa tylko po zmianie ostrzeżeń albo dnia
    const key = JSON.stringify([collect(hass), midnight(Date.now()), rings, phone]);
    if (key === this._key) return;
    this._key = key;
    this._update();
  }

  getCardSize() { return 12; }
  getGridOptions() { return { columns: "full", rows: "auto", min_columns: 6 }; }
  connectedCallback() {
    window.addEventListener("alarm-gov-pl-kolory", this._reload);
    this._watch();
  }
  disconnectedCallback() {
    window.removeEventListener("alarm-gov-pl-kolory", this._reload);
    this._unwatch();
  }

  // Słuchaj, czy trwa alarm. Po restarcie HA integracja wstaje później niż połączenie, stąd ponawianie
  _watch() {
    const conn = this._hass?.connection;
    if (!conn || !this._config?.silence || !this.isConnected) { this._unwatch(); return; }
    if (this._conn === conn) return;
    this._unwatch();
    this._conn = conn;
    conn.addEventListener("ready", this._again = () => this._subscribe(conn));
    this._subscribe(conn);
  }

  async _subscribe(conn) {
    const mine = this._try = {};
    clearTimeout(this._later);
    try {
      const stop = await conn.subscribeMessage((alarm) => {
        if (this._try !== mine) return;
        this._alarm = alarm;
        this.hass = this._hass;
      }, { type: "alarm_gov_pl/alarm" }, { resubscribe: false });
      if (this._try === mine) this._stop = stop; else stop().catch(() => {});
    } catch (err) {
      if (this._try === mine) this._later = setTimeout(() => this._subscribe(conn), 5000);
    }
  }

  _unwatch() {
    if (!this._conn) return;
    this._conn.removeEventListener("ready", this._again);
    clearTimeout(this._later);
    this._stop?.()?.catch?.(() => {});
    this._conn = this._stop = this._try = this._alarm = null;
  }

  async _silence(button, change) {
    button.disabled = true;
    button.textContent = "Wyciszam…";
    try {
      await this._hass.callService("alarm_gov_pl", "potwierdz", { kto: this._hass.user?.name || "ktoś", ...change });
      button.textContent = "Wyciszone";
    } catch (err) {
      button.disabled = false;
      button.textContent = "Nie udało się, spróbuj ponownie";
    }
  }

  _button() {
    if (this._config.silence === "widok") return [];
    const make = (id, name, change, look = "") => {
      const node = el("button", { className: `silence${look}`, onclick: () => this._silence(node, change) }, name);
      node.dataset.id = id;
      return node;
    };
    return [
      this._phone && make("telefon", "Potwierdzam na moim telefonie", { moje: true }, " phone"),
      ringing(this._alarm, this._hass.states) && make("cisza", "Wycisz alarm w domu", {}),
    ].filter(Boolean);
  }

  async _loadColors() {
    try {
      this._colors = { ...DEFAULT_COLORS, ...await this._hass.callWS({ type: "alarm_gov_pl/colors" }) };
      this._update();
    } catch (err) { /* zostają domyślne */ }
  }

  _set(change) {
    Object.assign(this, change);
    this._update();
  }

  _update() {
    if (!this._hass || !this._config) return;
    const data = collect(this._hass);
    const options = { levels: [...this._levels], days: this._days, exercises: this._config.exercises };
    const everywhere = filter(data, options);
    const shown = filter(data, { ...options, region: this._view.region });
    const focus = this.shadowRoot.activeElement?.dataset?.id;
    this.shadowRoot.replaceChildren(el("style", {}, CSS), el("ha-card", {},
      ...this._button(),
      this._bar(data),
      this._warning(data),
      el("div", { className: "body" }, this._map(everywhere), this._lists(shown)),
      el("div", { className: "foot muted" }, "Dane: alarm.gov.pl. Karta nieoficjalna, nie zastępuje syren, Alertu RCB ani aplikacji ALARM.SOIA.")));
    if (focus) this.shadowRoot.querySelector(`[data-id="${focus}"]`)?.focus();
    this._mark();
  }

  // Wpis pod myszą, a na telefonie rozwinięty: na mapie jest tylko jego obszar w jego kolorze
  _mark() {
    const image = this.shadowRoot.querySelector(".map svg"), note = this.shadowRoot.querySelector(".only");
    image?.querySelector(".mark")?.remove();
    image?.classList.remove("one");
    note?.replaceChildren();
    const items = this._items || new Map(), chosen = items.get(this._chosen), alert = items.get(this._hover) || chosen;
    if (!image || !alert) return;
    const { SHAPES } = this._shapes, counties = this._counties || {}, { region } = this._view, { whole, parts } = extent(alert, counties);
    if (alert === chosen) {
      const back = el("button", { type: "button", onclick: () => { this._chosen = null; this._mark(); } }, "Wróć do trwających");
      note?.append(el("span", {}, `Na mapie: ${alert.headline}, ${new Date(alert.sent).toLocaleDateString("pl", { day: "numeric", month: "long" })}`), back);
    }
    const scale = image.getAttribute("viewBox").split(" ")[2] / Number(this._shapes.VIEW.split(" ")[2]);
    const color = this._colors[levelOf(alert)], edge = `color-mix(in srgb,${color} 45%,#000)`, size = region ? scale * 1.5 : 1;
    const mark = svg("g", { class: "mark" }), back = "var(--ha-card-background,var(--card-background-color,#fff))";
    for (const [code, [, path]] of Object.entries(SHAPES)) {
      mark.append(svg("path", { d: path, style: `fill:${back};stroke:${back}` }));
      mark.append(svg("path", { d: path, style: whole.includes(code) ? `fill:${color}` : "fill:var(--disabled-color,#9e9e9e);fill-opacity:.45" }));
    }
    for (const code of region ? Object.keys(counties).filter((item) => item.startsWith(region)) : []) mark.append(svg("path", { d: outline(counties[code]), style: `fill:none;stroke:var(--secondary-text-color);stroke-width:${0.8 * size}px` }));
    for (const code of parts) mark.append(svg("path", { class: "here", d: outline(counties[code]), "fill-rule": "evenodd", style: `fill:${color};stroke:${edge};stroke-width:${1.6 * size}px` }));
    for (const code of parts) {
      const [left, right, top, bottom] = bounds(counties[code][3]), wide = Math.max(right - left, bottom - top);
      // Miasto na mapie całej Polski miałoby kilka pikseli, a pojedynczy mały powiat łatwo przeoczyć
      if (!region && right - left < 18) mark.append(svg("circle", { class: "here", cx: counties[code][1], cy: counties[code][2], r: 9, style: `fill:${color};stroke:${edge};stroke-width:1.6px` }));
      if (!whole.length && parts.length <= 3 && wide < 60 * scale) mark.append(svg("circle", { class: "ring", cx: (left + right) / 2, cy: (top + bottom) / 2, r: wide / 2 + 22 * scale, "stroke-width": 4 * scale }));
    }
    image.classList.add("one");
    image.insertBefore(mark, image.querySelector("text")); // nazwy zostają na wierzchu
  }

  // Wpisy na liście, które dotyczą miejsca pod myszą
  _light(alerts = []) {
    const ids = new Set(alerts.map((alert) => alert.identifier));
    for (const node of this.shadowRoot.querySelectorAll("details")) node.classList.toggle("lit", ids.has(node.dataset.alert));
  }

  _warning(data) {
    const text = !data.areas ? "Najpierw dodaj w integracji obszar „cała Polska”."
      : data.missing ? "Brak aktualnych danych z alarm.gov.pl. Mapa może nie pokazywać wszystkiego."
        : !data.whole ? "Widać tylko dodane obszary. Żeby zobaczyć cały kraj, dodaj w integracji obszar „cała Polska”." : "";
    // W widoku Alerty ten sam komunikat jest wyżej, z przyciskiem
    const gone = this._config.silence === "widok" ? [] : data.gone.map((area) => `„${area.obszar}” nie ma już w wykazie obszarów. Na razie przychodzą ostrzeżenia dla obszaru „${area.zamiast}”. ${this._hass.user?.is_admin ? "Wybierz nowy obszar w widoku Alerty." : "Powiedz o tym administratorowi."}`);
    const notes = [...gone, text].filter(Boolean);
    return notes.length > 0 && el("div", { className: "note" }, ...notes.map((line) => el("div", {}, line)));
  }

  _bar(data) {
    const count = (level) => data.active.filter((alert) => levelOf(alert) === level && !alert.exercise).length;
    const levels = Object.entries(LEVELS).map(([level, name]) => {
      const dot = el("i");
      dot.style.background = this._colors[level];
      const node = el("button", { className: "level", title: `${level}: pokaż albo ukryj`, onclick: () => {
        const next = new Set(this._levels);
        if (!next.delete(level)) next.add(level);
        this._set({ _levels: next });
      } }, dot, `${level} ${name}`, el("b", {}, count(level)));
      node.dataset.id = level;
      return pressed(node, this._levels.has(level));
    });
    const days = [[1, "1 dzień"], [7, "7 dni"], [30, "30 dni"]].map(([value, name]) => {
      const node = el("button", { onclick: () => this._set({ _days: value }) }, name);
      node.dataset.id = `d${value}`;
      return pressed(node, this._days === value);
    });
    return el("div", { className: "bar" }, ...levels, el("div", { className: "seg push", role: "group", ariaLabel: "Historia z ostatnich" }, ...days));
  }

  _map(alerts) {
    const { region, period } = this._view;
    const choose = (change) => this._set({ _view: { ...this._view, ...change } });
    const tab = (value, name) => {
      const node = el("button", { onclick: () => choose({ period: value }) }, name);
      node.dataset.id = `m${value}`;
      return pressed(node, period === value);
    };
    const head = el("div", { className: "maphead" },
      el("div", { className: "seg", role: "group", ariaLabel: "Co pokazuje mapa" }, tab(false, "Trwa teraz"), tab(true, this._days === 1 ? "Ostatni dzień" : `Ostatnie ${this._days} dni`)));
    const box = el("section", { className: "map" }, head, el("div", { className: "only", role: "status" }));
    if (!this._shapes) return box;
    const { SHAPES, VIEW } = this._shapes;
    if (region) {
      const back = el("button", { className: "level", onclick: () => choose({ region: "" }) }, `✕ ${SHAPES[region][0]}`);
      back.title = "Pokaż cały kraj";
      head.append(back);
    }
    // Ćwiczenie nie może wyglądać na mapie jak prawdziwy alarm
    const list = (period ? [...alerts.active, ...alerts.past] : alerts.active).filter((alert) => !alert.exercise);
    const counties = this._counties || {}, view = region && this._zoom(region) || VIEW.split(" ").map(Number);
    const scale = view[2] / Number(VIEW.split(" ")[2]);
    const image = svg("svg", { viewBox: view.join(" "), role: "group", "aria-label": "Mapa Polski z województwami i powiatami", style: `--k:${scale}` });
    const names = [], small = [];
    // Wybrane na końcu, żeby sąsiedzi nie zasłonili jego obrysu
    for (const code of Object.keys(SHAPES).sort((a, b) => (a === region) - (b === region))) {
      const [name, path, x, y] = SHAPES[code];
      const here = list.filter((alert) => (alert.voivodeship_codes || []).includes(code));
      const level = here.length ? worst(here) : "", picked = code === region, faded = region && !picked;
      const { whole, level: parts } = paint(here, code, counties);
      const touched = Object.keys(parts).sort();
      const label = `${name}: ${here.length ? `${level}, ostrzeżenia: ${here.length}${touched.length ? `, powiaty: ${touched.map((c) => counties[c][0]).join(", ")}` : ""}` : "brak ostrzeżeń"}`;
      const shape = svg("path", { d: path, tabindex: 0, role: "button", "aria-label": label, "aria-pressed": picked, "data-id": `w${code}`,
        class: `${faded ? "dim" : ""} ${picked ? "picked" : ""}` });
      shape.style.fill = level ? this._colors[whole || level] : "var(--disabled-color,#9e9e9e)";
      if (!whole) shape.style.fillOpacity = level ? ".3" : ".45";
      shape.append(svg("title", {}, label));
      const pick = () => choose({ region: picked ? "" : code });
      shape.addEventListener("click", pick);
      shape.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(); } });
      mouse(shape, () => this._light(here), () => this._light());
      image.append(shape);
      // W przybliżeniu widać granice wszystkich powiatów, w całej Polsce tylko zaznaczone
      for (const county of picked ? Object.keys(counties).filter((c) => c.startsWith(code)) : touched) {
        const [title, cx, cy, rings] = counties[county], color = parts[county] && this._colors[parts[county]];
        const edge = color ? `color-mix(in srgb,${color} 45%,#000)` : "var(--secondary-text-color)";
        const area = svg("path", { class: `county ${color ? "on" : ""} ${faded ? "dim" : ""}`, "fill-rule": "evenodd", d: outline(counties[county]) });
        Object.assign(area.style, { fill: color || "none", stroke: edge, strokeWidth: `${(color ? 1.6 : 0.8) * (picked ? scale * 1.5 : 1)}px` });
        image.append(area);
        if (!color) continue;
        const [left, right] = bounds(rings), wide = right - left;
        const live = (node) => {
          node.addEventListener("click", pick);
          mouse(node, () => this._light(here.filter((alert) => { const { whole: all, parts: some } = extent(alert, counties); return all.includes(code) || some.includes(county); })), () => this._light());
        };
        live(area);
        // Miasto na mapie całej Polski miałoby kilka pikseli
        if (!region && wide < 18) {
          const dot = svg("circle", { class: "county on", cx, cy, r: 9 });
          Object.assign(dot.style, { fill: color, stroke: edge, strokeWidth: "1.6px" });
          live(dot);
          small.push(dot);
        }
        if (picked && touched.length <= 15) names.push(svg("text", { x: cx, y: cy, class: "halo", style: `fill:var(--primary-text-color);font-size:calc(var(--t,34px) * ${scale})` }, title));
      }
      if (picked) continue;
      const fill = whole && !faded ? ink(this._colors[whole]) : "var(--primary-text-color)", halo = touched.length ? " halo" : "";
      names.push(svg("text", { x, y: here.length ? y : y + 8, class: `name${halo}`, style: `fill:${fill}` }, name));
      if (here.length) names.push(svg("text", { x, y: y + 28, class: `count${halo}`, style: `fill:${fill}` }, here.length > 1 ? `${level} · ${here.length}` : level));
    }
    image.append(...small, ...(region ? names.filter((node) => node.classList.contains("halo") && node.style.fontSize) : names));
    box.append(image);
    return box;
  }

  // Prostokąt wokół województwa, z zapasem
  _zoom(region) {
    const points = Object.entries(this._counties || {}).filter(([code]) => code.startsWith(region)).flatMap(([, county]) => county[3]);
    if (!points.length) return null;
    const [left, right, top, bottom] = bounds(points);
    return [left - 10, top - 10, right - left + 20, bottom - top + 20];
  }

  _lists({ active, past }) {
    // Nowe ostrzeżenie jest ważniejsze niż oglądana historia
    const now = new Set(collect(this._hass).active.map((alert) => alert.identifier));
    if (this._now && [...now].some((id) => !this._now.has(id))) this._chosen = null;
    this._now = now;
    this._items = new Map([...active, ...past].map((alert) => [alert.identifier, alert]));
    if (!this._items.has(this._hover)) this._hover = null;
    const box = el("section", {});
    const where = this._view.region && this._shapes ? `, ${this._shapes.SHAPES[this._view.region][0]}` : "";
    box.append(el("h3", {}, `Trwa teraz${where}`, el("span", {}, active.length)));
    if (!active.length) box.append(el("div", { className: "muted" }, "Brak ostrzeżeń."));
    box.append(...active.map((alert) => this._item(alert)));
    box.append(el("h3", {}, this._days === 1 ? "Ostatni dzień" : `Ostatnie ${this._days} dni`, el("span", {}, past.length)));
    if (!past.length) box.append(el("div", { className: "muted" }, "Nic więcej w tym czasie."));
    let day = "";
    for (const entry of past) {
      const name = dayName(entry.sent);
      if (name !== day) box.append(el("h4", {}, day = name));
      box.append(this._item(entry));
    }
    return box;
  }

  // Obszar z kodów, gdy opis od nadawcy się z nimi nie zgadza. Używa tego też zakładka Historia
  places(alert) { return placesOf(alert, this._counties || {}, this._shapes?.SHAPES || {}); }

  // Długą listę powiatów zastępują województwa, pełna jest po rozwinięciu
  _area(alert) {
    const found = this.places(alert);
    if (found) return found.short;
    const names = (alert.voivodeship_codes || []).map((code) => this._shapes?.SHAPES[code]?.[0]).filter(Boolean);
    if (names.length === 16) return "cała Polska";
    if (!names.length || String(alert.area || "").length <= 70) {
      const known = names.length === 1 && !String(alert.area).includes(names[0]);
      return [alert.area, known && `woj. ${names[0]}`].filter(Boolean).join(", ");
    }
    return names.length > 4 ? `${names.slice(0, 3).join(", ")} i ${names.length - 3} ${names.length < 8 ? "inne województwa" : "innych województw"}` : names.join(", ");
  }

  _item(alert) {
    const id = alert.identifier, over = alert.status !== "active";
    const near = (iso, base) => (midnight(iso) === midnight(base) ? hour(iso) : when(iso));
    const time = over ? `${hour(alert.sent)} · ${STATUS[alert.status] || alert.status}${alert.replaced_at ? ` o ${near(alert.replaced_at, alert.sent)}` : ""}`
      : alert.first_sent ? until(alert) : `od ${when(alert.sent)} ${until(alert)}`;
    const first = !over && alert.first_sent && `pierwsze ostrzeżenie: ${when(alert.first_sent)} · zmiana: ${near(alert.sent, alert.first_sent)}`;
    const more = el("div", { className: "more" });
    const node = el("details", { className: over || alert.exercise ? "over" : "", open: this._open.has(id) },
      el("summary", {},
        el("div", { className: "title" }, `${alert.exercise ? "ĆWICZENIE " : ""}${alert.priority}: ${alert.headline}`, !over && alert.changed && " ", !over && alert.changed && el("span", { className: "changed" }, "zmienione")),
        el("div", { className: "muted" }, this._area(alert)),
        el("div", { className: "muted" }, time),
        first && el("div", { className: "muted" }, first),
        // Przy trwającym ostrzeżeniu instrukcja musi być widoczna bez klikania
        !over && alert.instruction && el("div", { className: "do" }, alert.instruction)), more);
    node.dataset.alert = id;
    node.append(el("button", { className: "show", type: "button", onclick: () => {
      this._chosen = id;
      this._mark();
      this.shadowRoot.querySelector(".map").scrollIntoView({ behavior: "smooth", block: "start" });
    } }, "Pokaż na mapie"));
    mouse(node, () => { this._hover = id; this._mark(); }, () => { this._hover = null; this._mark(); });
    node.style.borderColor = this._colors[levelOf(alert)];
    node.addEventListener("toggle", () => {
      if (node.open) { this._open.add(id); this._fill(alert, more); } else this._open.delete(id);
    });
    // Myszą wystarczy najechać. Palcem wpis pokazuje się na mapie po rozwinięciu
    node.querySelector("summary").addEventListener("click", (ev) => {
      if (ev.pointerType === "mouse") return;
      if (!node.open) this._chosen = id; else if (this._chosen === id) this._chosen = null;
      this._mark();
    });
    if (node.open) this._fill(alert, more);
    return node;
  }

  async _fill(alert, box) {
    const { identifier: id, status } = alert;
    if (box.childNodes.length) return;
    box.append("Pobieram treść…");
    try {
      const data = this._texts[id] ??= await this._hass.callWS({ type: "alarm_gov_pl/details", identifier: id });
      const same = data.description === data.instruction; // instrukcja trwającego jest już widoczna wyżej
      box.replaceChildren(...[!(same && status === "active") && data.description, status !== "active" && !same && data.instruction && `Co robić: ${data.instruction}`,
        this.places(alert)?.full || data.areaDesc && `Obszar: ${data.areaDesc}`, data.senderName && `Nadawca: ${data.senderName}`].filter(Boolean).map((text) => el("div", {}, text)));
    } catch (err) {
      box.replaceChildren("Nie udało się pobrać treści. Sprawdź na alarm.gov.pl.");
    }
  }
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, AlarmGovPlMapa);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: TYPE, name: "Ostrzeżenia dla Polski – mapa", preview: false,
    description: "Mapa województw, trwające ostrzeżenia i historia, najlepiej na całą zakładkę",
    documentationURL: "https://github.com/agrestbobo/ha-alarm-gov-pl#mapa-na-całą-zakładkę",
  });
}
