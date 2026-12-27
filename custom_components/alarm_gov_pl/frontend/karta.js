// Karta „Ostrzeżenia dla Polski” do zwykłych dashboardów. Bez zewnętrznych bibliotek.
const TYPE = "alarm-gov-pl-card";
const PANEL = "alarm-gov-pl";
const LEVELS = ["P1", "P2", "P3", "P4"];
const DEFAULT_COLORS = { P1: "#e53935", P2: "#fb8c00", P3: "#fbc02d", P4: "#1e88e5" };
const DEFAULTS = { header: true, devices: [], levels: LEVELS, max: 3, instruction: false, hide_ok: false, no_tap: false };

// Każde urządzenie integracji to jeden obszar
export function findAreas(hass) {
  const areas = {};
  for (const entity of Object.values(hass.entities)) {
    if (entity.platform !== "alarm_gov_pl" || !entity.device_id) continue;
    const device = hass.devices[entity.device_id] || {};
    areas[entity.device_id] ??= { id: entity.device_id, name: (device.name_by_user || device.name || "").replace(/^Ostrzeżenia /, "") };
    if (entity.translation_key === "active") areas[entity.device_id].entity = entity.entity_id;
    if (entity.translation_key === "connection") areas[entity.device_id].teryt = hass.states[entity.entity_id]?.attributes.teryt;
  }
  return Object.values(areas).filter((area) => area.entity).sort((a, b) => a.name.localeCompare(b.name, "pl"));
}

// Co pokazać: ostrzeżenia bez powtórzeń, obszary bez danych i obserwowane obszary
export function summarize(hass, config) {
  const all = findAreas(hass);
  // Nic nie zaznaczono = wszystko. Pusta lista nie może po cichu ukryć alarmu
  const levels = config.levels?.length ? config.levels : LEVELS;
  const areas = config.devices.length ? all.filter((area) => config.devices.includes(area.id)) : all;
  const alerts = new Map();
  const missing = [];
  for (const area of areas) {
    const list = hass.states[area.entity]?.attributes.alerts;
    if (!Array.isArray(list)) { missing.push(area.name); continue; }
    for (const alert of list) {
      // Nieznany poziom pokazuj zawsze, żeby go nie zgubić
      if (levels.includes(alert.priority) || !LEVELS.includes(alert.priority)) alerts.set(alert.identifier, alert);
    }
  }
  const rank = (alert) => LEVELS.indexOf(alert.priority);
  return {
    areas: areas.map((area) => area.name), missing,
    alerts: [...alerts.values()].sort((a, b) => rank(a) - rank(b) || (Date.parse(b.sent) || 0) - (Date.parse(a.sent) || 0)),
  };
}

// Karta z pamięci przeglądarki bywa na stronie wcześniej niż integracja
export function waiting(hass, data) {
  const { components, state } = hass.config || {};
  const starting = !!state && state !== "RUNNING";
  if (components && !components.includes("alarm_gov_pl")) return starting ? "start" : "broken";
  return starting && !data.alerts.length && (data.missing.length > 0 || !data.areas.length) ? "start" : "";
}

const CSS = `
ha-card{padding:12px 16px;display:grid;gap:10px;height:100%;box-sizing:border-box;align-content:center;font-size:14px;line-height:1.4}
ha-card.open{cursor:pointer}ha-card:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
.row{display:grid;grid-template-columns:24px minmax(0,1fr);gap:12px;align-items:center}
.alert{border-left:5px solid;padding-left:12px;margin-left:-4px;align-items:start}
.head{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:32px;padding-bottom:6px;border-bottom:2px solid var(--divider-color);font-size:17px;font-weight:500}ha-card.with-head{align-content:start}
.head span{font-size:14px;text-align:right}.badge{border-radius:12px;padding:2px 10px;white-space:nowrap}
.title{font-weight:500;overflow-wrap:anywhere}.muted{color:var(--secondary-text-color);overflow-wrap:anywhere}
.instruction{margin-top:4px;white-space:pre-line}`;

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter(Boolean));
  return node;
};
const icon = (name, color) => {
  const node = document.createElement("ha-icon");
  node.setAttribute("icon", name);
  node.style.color = color;
  return node;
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

// 1 trwa, 2 trwają, 5 trwa, 22 trwają
export const running = (count) => `${count} ${[2, 3, 4].includes(count % 10) && ![12, 13, 14].includes(count % 100) ? "trwają" : "trwa"}`;
// Czarny albo biały napis, zależnie od jasności tła
export const readable = (color) => {
  const [r, g, b] = [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16));
  return r * 0.299 + g * 0.587 + b * 0.114 > 150 ? "#000" : "#fff";
};

class AlarmGovPlCard extends HTMLElement {
  // Ukryta karta ma nadal śledzić ostrzeżenia, żeby mogła się pokazać
  connectedWhileHidden = true;

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._colors = DEFAULT_COLORS;
    this._reload = () => this._loadColors();
  }

  static getStubConfig(hass) {
    const local = findAreas(hass).filter((area) => area.teryt !== "PL" && area.name !== "cała Polska");
    // Pełne ustawienia, bo okno edycji nie pokazuje wartości domyślnych
    return { ...DEFAULTS, devices: local.map((area) => area.id) };
  }

  static getConfigForm() {
    const labels = {
      header: "Pokaż nagłówek z liczbą ostrzeżeń", devices: "Obszary", levels: "Poziomy", max: "Najwięcej ostrzeżeń naraz", instruction: "Pokaż instrukcję, co robić",
      hide_ok: "Ukryj, gdy nie ma ostrzeżeń", no_tap: "Nie otwieraj widoku Alerty po dotknięciu",
    };
    const helpers = {
      devices: "Puste = wszystkie. Nazwę obszaru zmienisz w ustawieniach jego urządzenia.",
      hide_ok: "Przy braku danych karta i tak się pokaże.",
      levels: "Nic nie zaznaczone = wszystkie.",
      max: "Domyślnie 3. O pozostałych karta napisze, ile ich jest.",
      no_tap: "Przydatne na tablecie na ścianie, żeby nikt nie wyszedł z dashboardu.",
    };
    return {
      schema: [
        { name: "header", selector: { boolean: {} } },
        { name: "devices", selector: { device: { multiple: true, filter: [{ integration: "alarm_gov_pl" }] } } },
        { name: "levels", selector: { select: { multiple: true, mode: "list", options: [
          { value: "P1", label: "P1 alarm" }, { value: "P2", label: "P2 ostrzeżenie" },
          { value: "P3", label: "P3 uwaga" }, { value: "P4", label: "P4 informacja" }] } } },
        { name: "max", selector: { number: { min: 1, max: 10, step: 1, mode: "slider" } } },
        { name: "instruction", selector: { boolean: {} } },
        { name: "hide_ok", selector: { boolean: {} } },
        { name: "no_tap", selector: { boolean: {} } },
      ],
      computeLabel: (field) => labels[field.name],
      computeHelper: (field) => helpers[field.name],
    };
  }

  setConfig(config) {
    if (config.devices && !Array.isArray(config.devices)) throw new Error("„devices” musi być listą");
    // open: false to zapis z wersji 0.9.0
    this._config = { ...DEFAULTS, no_tap: config.open === false, ...config };
    this._key = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  set preview(value) {
    this._preview = value;
    this._key = null;
    this._render();
  }

  getCardSize() { return 1 + (this._data?.alerts.length || 0); }

  getGridOptions() { return { columns: 12, rows: "auto", min_columns: 6 }; }

  connectedCallback() {
    window.addEventListener("alarm-gov-pl-kolory", this._reload);
    this._loadColors();
  }

  disconnectedCallback() { window.removeEventListener("alarm-gov-pl-kolory", this._reload); }

  // Te same kolory co w widoku Alerty, na planszy i światłach
  async _loadColors() {
    if (!this._hass) return;
    try {
      this._colors = { ...DEFAULT_COLORS, ...await this._hass.callWS({ type: "alarm_gov_pl/colors" }) };
      this._colorsLoaded = true;
      this._key = null;
      this._render();
    } catch (err) { /* zostają domyślne */ }
  }

  _head({ alerts, missing, areas }, wait) {
    const state = el("span");
    if (wait) {
      state.textContent = wait === "broken" ? "Nie działają" : "Uruchamianie";
      state.style.color = wait === "broken" ? "var(--error-color,#c62828)" : "var(--secondary-text-color)";
    } else if (alerts.length) {
      const color = this._colors[alerts[0].priority] || this._colors.P1;
      state.className = "badge";
      state.textContent = running(alerts.length);
      Object.assign(state.style, { background: color, color: readable(color) });
    } else if (areas.length) {
      state.textContent = missing.length ? "Brak danych" : "Brak ostrzeżeń";
      state.style.color = missing.length ? "var(--warning-color,#ffa600)" : "var(--success-color,#43a047)";
    }
    return el("div", { className: "head" }, "Alerty", state);
  }

  _render() {
    if (!this._hass || !this._config) return;
    const data = summarize(this._hass, this._config);
    const wait = waiting(this._hass, data);
    if (!wait && !this._colorsLoaded && !this._colorsAsked) {
      this._colorsAsked = true;
      this._loadColors();
    }
    const key = `${wait} ${new Date().toDateString()} ${JSON.stringify(data)}`; // o północy „dziś” znaczy co innego
    if (key === this._key) return;
    this._key = key;
    this._data = data;

    const { header, max, instruction, no_tap: noTap } = this._config;
    const rows = data.alerts.slice(0, max).map((alert) => {
      const color = this._colors[alert.priority] || this._colors.P1;
      const row = el("div", { className: "row alert" }, icon("mdi:alert", color), el("div", {},
        el("div", { className: "title" }, `${alert.exercise ? "ĆWICZENIE " : ""}${alert.priority}: ${alert.headline}`),
        el("div", { className: "muted" }, [alert.area, until(alert)].filter(Boolean).join(" · ")),
        instruction && alert.instruction ? el("div", { className: "instruction" }, alert.instruction) : null));
      row.style.borderColor = color;
      return row;
    });
    if (data.alerts.length > max) rows.push(el("div", { className: "muted" }, `Kolejnych ostrzeżeń: ${data.alerts.length - max}`));
    if (wait) {
      const broken = wait === "broken";
      const text = broken ? "Integracja się nie wczytała. Sprawdź ją w Ustawieniach." : "Trwa uruchamianie Home Assistant";
      if (header) rows.push(el("div", { className: "muted" }, text));
      else {
        rows.push(el("div", { className: "row" }, broken ? icon("mdi:shield-off", "var(--error-color,#c62828)") : icon("mdi:timer-sand", "var(--secondary-text-color)"),
          el("div", {}, broken && el("div", { className: "title" }, "Ostrzeżenia nie działają"), el("div", { className: "muted" }, text))));
      }
    } else if (!data.areas.length) {
      rows.push(el("div", { className: "row" }, icon("mdi:map-marker-question", "var(--secondary-text-color)"), el("div", {}, "Nie ma wybranego obszaru")));
    } else if (header && !data.alerts.length) {
      rows.push(el("div", { className: "muted" }, (data.missing.length ? data.missing : data.areas).join(", ")));
    } else if (data.missing.length) {
      rows.push(el("div", { className: "row" }, icon("mdi:cloud-off-outline", "var(--warning-color,#ffa600)"),
        el("div", {}, el("div", { className: "title" }, "Brak danych o ostrzeżeniach"), el("div", { className: "muted" }, data.missing.join(", ")))));
    } else if (!data.alerts.length) {
      rows.push(el("div", { className: "row" }, icon("mdi:shield-check", "var(--success-color,#43a047)"),
        el("div", {}, el("div", { className: "title" }, "Brak ostrzeżeń"), el("div", { className: "muted" }, data.areas.join(", ")))));
    }

    if (header) rows.unshift(this._head(data, wait));
    const card = el("ha-card", { className: header ? "with-head" : "" }, ...rows);
    if (!noTap && this._hass.panels?.[PANEL]) {
      card.classList.add("open");
      card.tabIndex = 0;
      card.setAttribute("role", "link");
      const go = () => {
        history.pushState(null, "", `/${PANEL}`);
        window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
      };
      card.addEventListener("click", go);
      card.addEventListener("keydown", (ev) => { if (ev.key === "Enter") go(); });
    }
    this.shadowRoot.replaceChildren(el("style", {}, CSS), card);

    const quiet = wait ? wait === "start" : data.areas.length > 0 && !data.alerts.length && !data.missing.length;
    const hidden = !!this._config.hide_ok && !this._preview && quiet;
    if (hidden !== this.hidden) {
      this.hidden = hidden;
      this.dispatchEvent(new CustomEvent("card-visibility-changed", { detail: { value: !hidden }, bubbles: true, composed: true }));
    }
  }
}

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, AlarmGovPlCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: TYPE, name: "Ostrzeżenia dla Polski", preview: true,
    description: "Obowiązujące ostrzeżenia dla wybranych obszarów",
    documentationURL: "https://github.com/agrestbobo/ha-alarm-gov-pl#karta-na-dashboard",
  });
}
