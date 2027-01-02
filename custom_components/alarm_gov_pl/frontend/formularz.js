// Ustawienia telefonu, alarmu w domu i radia na tej stronie. Zapis to ta sama automatyzacja Home Assistanta.
// Własne warunki i akcje zostają w jego edytorze, a zapis stąd ich nie rusza.
export const LEVELS = ["P1", "P2", "P3", "P4"];
export const FORM_CSS = `.fm{display:grid;gap:14px;padding:14px;margin:8px 0;border:2px solid var(--primary-color);border-radius:12px}.fm .f{display:grid;gap:6px;min-width:0}.fm .f>b,.fm label>b{font-weight:500}
.fm select,.fm input[type=text],.fm input[type=search]{width:100%;max-width:none;box-sizing:border-box;min-height:44px;font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color)}
.fm .yes{display:flex;align-items:center;gap:12px;min-height:40px}.fm .yes>span{flex:1;min-width:0}.fm .four{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.fm .b{min-height:44px;padding:8px 14px}.fm .b[aria-pressed=true]{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff));font-weight:600}
.fm input[type=checkbox]:not(.sw){width:22px;height:22px;flex:none;accent-color:var(--primary-color)}.fm input[type=color]{flex:none;width:56px;height:36px;padding:2px}.fm .tags{display:flex;flex-wrap:wrap;gap:8px}.fm .pickbox{max-height:280px;overflow:auto;border:1px solid var(--divider-color);border-radius:8px;padding:4px 10px}.fm .slide{display:flex;align-items:center;gap:12px}.fm .slide input{flex:1;min-width:0;accent-color:var(--primary-color)}.fm .slide output{min-width:64px;text-align:right}
.fold{border:1px solid var(--divider-color);border-radius:12px;overflow:hidden}.fold.on{border-color:var(--primary-color)}.fold>button{all:unset;box-sizing:border-box;width:100%;display:flex;align-items:center;gap:10px;padding:10px 14px;min-height:48px;cursor:pointer}.fold>button:focus-visible{outline:2px solid var(--primary-color);outline-offset:-2px}.fold>button>span:first-child{flex:1;min-width:0}.fold .in{display:grid;gap:12px;padding:4px 14px 14px}
.fm .end{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.fm .end .drop{margin-left:auto}.fm .save{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff));font-weight:600}.fm .save:disabled{opacity:.5}.fm .why{color:var(--error-color,#e53935)}.fm .why:empty{display:none}.fm .tip{border-left:3px solid var(--info-color,#2196f3);padding-left:10px}.fm .lnk{all:unset;cursor:pointer;color:var(--primary-color);text-decoration:underline;padding:6px 0;justify-self:start}.fm .lnk:focus-visible{outline:2px solid var(--primary-color)}
.busy{display:flex;align-items:center;gap:10px;min-height:44px}.busy::before{content:"";width:16px;height:16px;border:2px solid var(--primary-color);border-right-color:transparent;border-radius:50%;animation:fmspin 1s linear infinite}@keyframes fmspin{to{transform:rotate(1turn)}}@media(prefers-reduced-motion:reduce){.busy::before{animation:none}}.waits{opacity:.5;pointer-events:none}`;

// Wartości startowe, zakresy i wybory takie same jak w schematach. Pilnuje tego test
const level = (name, start, help) => ({ type: "levels", name, start, help });
const yes = (name, start, help) => ({ type: "yes", name, start, help });
const number = (name, start, min, max, step, unit, help) => ({ type: "number", name, start, min, max, step, unit, help });
const choice = (name, start, options, help) => ({ type: "choice", name, start, options, help });
const text = (name, start, help) => ({ type: "text", name, start, help });
const things = (name, domain, help) => ({ type: "things", name, start: [], domain, help });
export const FIELDS = {
  telefon: {
    kto: text("Imię", "telefon", "Pokaże się przy potwierdzonym ostrzeżeniu."),
    telefony: { type: "phones", name: "Telefon", start: [], help: "Telefony jednej osoby. „Potwierdzam” na jednym ucisza wszystkie wybrane tutaj." },
    zasady: { type: "areas", name: "Obszary", start: [] },
    poziomy: level("Poziomy", ["P1", "P2"]),
    glosne: level("Głośne poziomy", ["P1"], "Dzwonią nawet przy wyciszonym telefonie."),
    glosnosc: choice("Głośność", "alarm_stream", { alarm_stream: "jak budzik w telefonie", alarm_stream_max: "najgłośniej, jak się da" }),
    odwolania: yes("Powiadamiaj o odwołaniu", true),
    powtorzenia: number("Powtórz głośne najwyżej", 2, 0, 5, 1, "razy"),
    odstep: number("Powtarzaj co", 20, 10, 120, 5, "s"),
    wyciszanie: yes("Pozwól uciszać ten telefon innym przyciskiem", false, "Na przykład „Wycisz alarm w domu” uciszy też ten telefon."),
    czytaj: yes("Czytaj głośne na głos (Android)", true),
    dzwiek_iphone: text("Dźwięk na iPhonie", "default", "Nazwa pliku z dźwiękiem w telefonie. „default” to zwykły dźwięk."),
    cwiczenia: yes("Powiadamiaj o ćwiczeniach", false),
    proby: yes("Odbieraj próby", true),
    otworz: text("Po dotknięciu otwórz", "/alarm-gov-pl"),
  },
  dom: {
    zasady: { type: "areas", name: "Obszary", start: [] },
    poziomy: level("Poziomy", ["P1"]),
    czas: number("Najdłużej przez", 120, 10, 600, 10, "s", "Tylko bez czytania na głos. Z czytaniem alarm kończy się po ostatnim powtórzeniu."),
    powtorzenia: number("Powtórz najwyżej", 2, 0, 5, 1, "razy"),
    glosniki: things("Głośniki", ["media_player"]),
    glosnosc: number("Głośność", 60, 5, 100, 5, "%"),
    nagranie: choice("Dźwięk", "syrena", { syrena: "syrena", gong: "gong", brak: "bez dźwięku, tylko głos" }),
    wlasne: text("Własny dźwięk", "", "Adres pliku mp3. Zastępuje wybrany wyżej."),
    glos: things("Czytaj treść głosem", ["tts"]),
    swiatla: things("Światła", ["light"]),
    efekt: choice("Efekt", "pulsuje", { pulsuje: "pulsuje", plynnie: "płynnie", mruga: "mruga", ciagle: "świeci ciągle" }),
    kolory: choice("Kolory", "widok", { widok: "jak w Alertach", wlasne: "własne" }),
    kolor_p1: { type: "color", name: "Kolor P1", start: [255, 0, 0] },
    kolor_p2: { type: "color", name: "Kolor P2", start: [255, 160, 0] },
    kolor_p3: { type: "color", name: "Kolor P3", start: [255, 200, 0] },
    kolor_p4: { type: "color", name: "Kolor P4", start: [0, 90, 255] },
    jasnosc: number("Jasność", 100, 10, 100, 5, "%"),
    tempo: number("Tempo mrugania i pulsowania", 2, 1, 5, 1, "s"),
    zwykle: things("Zwykłe światła na przełącznikach", ["switch", "light"]),
    zwykle_efekt: choice("Zwykłe światła, efekt", "ciagle", { ciagle: "świecą ciągle", mruga: "mrugają" }),
    zwykle_co: number("Zwykłe światła, mrugaj co", 5, 3, 15, 1, "s"),
    po_alarmie: choice("Po alarmie", "przywroc", { przywroc: "wróć do tego, co było", wlaczone: "zostaw włączone" }),
    plansza: yes("Plansza na cały ekran", true),
    plansza_czas: number("Plansza zostaje najdłużej", 30, 1, 120, 1, "min"),
    proby: yes("Uruchamiaj przy próbach", true),
    cwiczenia: yes("Uruchamiaj przy ćwiczeniach", false),
  },
  meshcore: {
    telefony: { type: "phones", name: "Telefony, które dostają pytanie", start: [] },
    lista_kanalow: { type: "node", name: "Nadaje węzeł MeshCore", start: [], help: "Masz ich kilka, więc wybierz, z którego idą ostrzeżenia." },
    gotowe: yes("Sprawdziłem, nikt inny nie nadaje na moich kanałach", false, "Bez tego nic nie zostanie nadane."),
    waznosc: number("Przycisk „Nadaj” ważny przez", 15, 2, 60, 1, "min"),
    limit: number("Najwięcej ostrzeżeń na godzinę na kanale", 3, 1, 10, 1, ""),
    odstep: number("Odstęp między wiadomościami", 20, 10, 60, 5, "s"),
    ponow: yes("Powtórz raz, gdy nikt nie powtórzył", true),
    proby: yes("Pokazuj próby na telefonie", true),
  },
};
const count = (items) => (items.length ? `wybrane: ${items.length}` : "brak");
// Zwijane części: nazwa, pola i krótki stan pod nazwą
export const FOLDS = {
  telefon: [["Więcej ustawień", ["odwolania", "powtorzenia", "odstep", "wyciszanie", "czytaj", "dzwiek_iphone", "cwiczenia", "proby", "otworz"], (v) => `powtórzenia: ${v.powtorzenia}, ${v.czytaj ? "czyta na głos" : "nie czyta na głos"}`]],
  dom: [
    ["Głośniki", ["glosniki", "glosnosc", "nagranie", "wlasne", "glos"], (v) => (v.glosniki.length ? `wybrane: ${v.glosniki.length}, głośność ${v.glosnosc}%` : "brak")],
    ["Światła", ["swiatla", "efekt", "kolory", "kolor_p1", "kolor_p2", "kolor_p3", "kolor_p4", "jasnosc", "tempo", "zwykle", "zwykle_efekt", "zwykle_co", "po_alarmie"], (v) => count([...v.swiatla, ...v.zwykle])],
    ["Ekrany", ["plansza", "plansza_czas"], (v) => (v.plansza ? `plansza do ${v.plansza_czas} min` : "bez planszy")],
    ["Więcej ustawień", ["proby", "cwiczenia"], (v) => (v.proby ? "próby włączone" : "próby wyłączone")],
  ],
  meshcore: [["Więcej ustawień", ["waznosc", "limit", "odstep", "ponow", "proby"], (v) => `najwyżej ${v.limit} na godzinę na kanale`]],
};
// Te pola mają sens tylko przy innych
const HIDDEN = {
  lista_kanalow: (v, kind, look) => look.nodes.length < 2,
  kolor_p1: (v) => v.kolory !== "wlasne", kolor_p2: (v) => v.kolory !== "wlasne", kolor_p3: (v) => v.kolory !== "wlasne", kolor_p4: (v) => v.kolory !== "wlasne",
  zwykle_efekt: (v) => !v.zwykle.length, zwykle_co: (v) => !v.zwykle.length || v.zwykle_efekt !== "mruga", plansza_czas: (v) => v.plansza === false, glosnosc: (v, kind) => kind === "telefon" && !v.glosne.length,
};
const OWN_FIELDS = { telefon: ["akcje"], dom: ["warunki", "na_start", "na_koniec"], meshcore: [] };
const same = (one, other) => JSON.stringify(one) === JSON.stringify(other);

export const values = (kind, input = {}) => {
  const all = {};
  for (const [key, field] of Object.entries(FIELDS[kind])) {
    const value = input[key] ?? structuredClone(field.start);
    all[key] = Array.isArray(field.start) ? [value].flat().filter((item) => item !== "") : value;
  }
  return all;
};

// Automatyzacja sprzed 0.26: obszary bez przełączników
export const isOld = (kind, input = {}) => (kind === "meshcore" ? !!input.zrodlo && (input.pary || []).length > 0 : !(input.zasady || []).length && [input.obszary ?? []].flat().length > 0);
export const SWITCHES = [["powiat", 4], ["wojewodztwo", 2], ["kraj", 0]];
// Jednostki nad obszarem. Kod PL nie ma nic nad sobą
export const above = (teryt) => (teryt === "PL" ? [] : SWITCHES.filter(([, size]) => size < Math.min(teryt.length, 6)).map(([name]) => name));
export const withSwitches = (area, teryt) => ({ ...area, ...Object.fromEntries(above(teryt).map((name) => [name, true])) });
// Miasto na prawach powiatu to jedna gmina, więc nie ma w nim mniejszych miejsc
const isCity = (teryt) => teryt.length === 4 && Number(teryt.slice(2)) > 60;
// Mniejsze miejsca w środku: nazwa przełącznika i co obejmuje. Na początku wyłączony
export const partOf = (teryt) => (teryt === "PL" ? ["części kraju", "dowolne województwo, powiat lub gmina, czyli bardzo dużo ostrzeżeń"]
  : teryt.length === 2 ? ["części województwa", "dowolny powiat lub gmina"] : teryt.length === 4 && !isCity(teryt) ? ["części powiatu", "dowolna gmina"] : null);
// „powiat słupecki” → „powiatu słupeckiego”. Nazwy powiatów i województw to przymiotniki
export const ofName = (name) => name.split(" ").map((word) => (word === "powiat" ? "powiatu" : word === "województwo" ? "województwa" : word.replace(/i$/, "iego").replace(/[ye]$/, "ego"))).join(" ");
// „także dla powiatu, województwa i całej Polski”
export const switchText = (row, teryt) => {
  const words = { powiat: "powiatu", wojewodztwo: "województwa", kraj: "całej Polski" }, on = above(teryt).filter((name) => row[name] !== false).map((name) => words[name]);
  const part = partOf(teryt);
  if (part && row.czesc) on.push(part[0]);
  if (teryt === "PL" && !on.length) return "tylko ostrzeżenia dla całej Polski";
  return on.length ? `także dla ${on.length > 1 ? `${on.slice(0, -1).join(", ")} i ` : ""}${on.at(-1)}` : "tylko ten obszar";
};
export const tipOf = (teryt) => (teryt !== "PL" && partOf(teryt) ? "Chodzi o Twoją okolicę? Najprościej wybierz swoją gminę i zostaw włączone przełączniki." : "");
export const switchRows = (el, row, place, onchange) => {
  const names = { powiat: place.powiat ? (/^[A-ZĄĆĘŁŃÓŚŹŻ]/.test(place.powiat) ? `miasta ${place.powiat}` : ofName(place.powiat)) : "powiatu", wojewodztwo: ofName(`województwo ${place.wojewodztwo || ""}`.trim()), kraj: "całej Polski" };
  const part = partOf(place.teryt), list = [...above(place.teryt).map((name) => [name, names[name], "", row[name] !== false]), ...(part ? [["czesc", ...part, !!row.czesc]] : [])];
  return [list.length ? el("div", { className: "f" }, el("b", {}, "Także ostrzeżenia dla:"), ...list.map(([name, text, more, checked]) => {
    const box = el("input", { type: "checkbox", className: "sw", checked, onchange: () => onchange(name, box.checked) });
    box.setAttribute("role", "switch"); box.setAttribute("aria-label", text);
    return el("label", { className: "yes" }, el("span", {}, text, more ? el("div", { className: "muted" }, more) : null), box);
  })) : null, tipOf(place.teryt) ? el("div", { className: "muted tip" }, tipOf(place.teryt)) : null].filter(Boolean);
};

// { el, kind, alias, input, fresh, look(), save(alias, input), close(), remove(), edit(), addArea() }
// look() = { places: [{ entity, teryt, name, powiat, wojewodztwo }], phones: [{ id, name }], things(domeny): [{ id, name }] }
export class Form {
  constructor(options) {
    Object.assign(this, { input: {}, ...options });
    this.v = values(this.kind, this.input);
    if (this.fresh && this.kind === "telefon") this.v.kto = "";
    // Jedyny obszar jest od razu wybrany
    const { places } = this.look();
    if (this.fresh && this.v.zasady && places.length === 1) this.v.zasady = [withSwitches({ obszar: places[0].entity }, places[0].teryt)];
    this.old = isOld(this.kind, this.input);
    this.open = ""; this.area = this.fresh ? 0 : -1; this.pick = ""; this.find = "";
    this.node = this.el("div", { className: "fm" });
    this.draw();
  }

  get dirty() { return !same(this.v, values(this.kind, this.input)); }

  set(key, value, redraw = true) { this.v[key] = value; if (redraw) this.draw(); else this.check(); }

  missing() {
    const { v, kind } = this;
    if (kind === "telefon" && !v.kto.trim()) return "Wpisz imię.";
    if (kind === "meshcore" && this.look().nodes.length > 1 && !v.lista_kanalow.length) return "Wybierz węzeł, który nadaje.";
    if (kind !== "dom" && !v.telefony.length) return "Wybierz telefon.";
    if (v.zasady && !this.old && !v.zasady.length) return "Dodaj choć jeden obszar.";
    if (v.poziomy && !v.poziomy.length) return "Wybierz choć jeden poziom.";
    return "";
  }

  check() { if (this.saver) { this.saver.disabled = !!this.missing() || this.busy; this.why.textContent = this.failed || (this.touched || !this.fresh ? this.missing() : ""); } }

  // Zapisujemy to, co zmienione albo już było. Reszta zostaje, jak ją ktoś ustawił w edytorze
  result() {
    const out = { ...this.input };
    for (const [key, field] of Object.entries(FIELDS[this.kind])) if (key in out || !same(this.v[key], field.start)) out[key] = this.v[key];
    if (this.v.zasady?.length) out.obszary = [];
    return out;
  }

  async run(action) {
    this.busy = true; this.failed = ""; this.draw();
    try { await action(); } catch (err) { this.failed = `Nie udało się: ${err.body?.message || err.message || "brak połączenia"}`; }
    this.busy = false;
    if (this.node.isConnected) this.draw();
  }

  // Nowy obszar albo telefon pojawia się bez zamykania formularza
  tick() {
    const { places, phones } = this.look(), now = JSON.stringify([places, phones]);
    if (this.seen && this.seen !== now && !this.busy) { this.seen = now; this.draw(); }
    this.seen = now;
  }

  // ---- pola ----

  place(entity) { return this.look().places.find((item) => item.entity === entity); }

  levels(key, field) {
    return this.el("div", { className: "four", role: "group", ariaLabel: field.name }, ...LEVELS.map((item) => {
      const button = this.el("button", { className: "b", type: "button", onclick: () => { this.v[key] = LEVELS.filter((other) => (other === item) !== this.v[key].includes(other)); this.touched = true; this.draw(); } }, item);
      button.ariaPressed = String(this.v[key].includes(item)); button.dataset.k = `${key}${item}`;
      return button;
    }));
  }

  many(key, items, label) {
    const { el, v } = this, name = (id) => items.find((item) => item.id === id)?.name || `${id} (nie widać)`, open = this.pick === key;
    const more = el("button", { className: "b", type: "button", onclick: () => { this.pick = open ? "" : key; this.find = ""; this.draw(); } }, open ? "Zwiń listę" : "+ Wybierz");
    more.ariaExpanded = String(open); more.dataset.k = `add${key}`;
    const chips = v[key].map((id) => { const chip = el("button", { className: "b", type: "button", ariaLabel: `Usuń z wyboru: ${name(id)}`, onclick: () => this.set(key, v[key].filter((other) => other !== id)) }, `${name(id)} ✕`); chip.dataset.k = `${key}${id}`; return chip; });
    if (!open) return [el("div", { className: "tags" }, ...chips, more)];
    const box = el("div", { className: "pickbox" }), fill = () => {
      const found = items.filter((item) => `${item.name} ${item.id}`.toLowerCase().includes(this.find.toLowerCase().trim()));
      box.replaceChildren(...(found.length ? found.slice(0, 200).map((item) => { const check = el("input", { type: "checkbox", checked: v[key].includes(item.id), onchange: () => { this.at = box.scrollTop; this.set(key, check.checked ? [...v[key], item.id] : v[key].filter((other) => other !== item.id)); } }); check.dataset.k = `box${key}${item.id}`; return el("label", { className: "yes" }, el("span", {}, item.name), check); }) : [el("div", { className: "muted" }, "Nic nie pasuje.")]));
    };
    fill();
    queueMicrotask(() => { box.scrollTop = this.at || 0; });
    const find = el("input", { type: "search", value: this.find, placeholder: "Szukaj", ariaLabel: `Szukaj: ${label}`, oninput: () => { this.find = find.value; this.at = 0; fill(); } }); find.dataset.k = `find${key}`;
    return [el("div", { className: "tags" }, ...chips, more), items.length > 6 ? find : null, box].filter(Boolean);
  }

  areas() {
    const { el, v } = this, { places } = this.look();
    if (this.old) {
      const names = [this.input.obszary].flat().map((id) => this.place(id)?.name || id);
      return [el("b", {}, "Obszary"), el("div", {}, names.join(", ")), el("div", { className: "muted tip" }, "Działa po staremu: obszar dostaje też ostrzeżenia dla mniejszych miejsc, które w nim leżą. Według nowych zasad dostaje tylko swoje i te z przełączników."),
        el("button", { className: "b", type: "button", onclick: () => { v.zasady = [this.input.obszary].flat().map((id) => withSwitches({ obszar: id }, this.place(id)?.teryt || "")); this.old = false; this.draw(); } }, "Przejdź na nowe zasady")];
    }
    const rows = v.zasady.map((row, at) => {
      const place = this.place(row.obszar), open = this.area === at;
      const head = el("button", { type: "button", onclick: () => { this.area = open ? -1 : at; this.draw(); } }, el("span", {}, place?.name || row.obszar, el("div", { className: "muted" }, place ? switchText(row, place.teryt) : "tego obszaru nie ma już w integracji")), el("span", { ariaHidden: "true" }, open ? "▴" : "▾"));
      head.ariaExpanded = String(open); head.dataset.k = `area${at}`;
      const change = (name, value) => { v.zasady = v.zasady.map((item, other) => (other === at ? { ...item, [name]: value } : item)); this.draw(); };
      return el("div", { className: `fold ${open ? "on" : ""}` }, head, open ? el("div", { className: "in" }, ...(place ? switchRows(el, row, place, change) : []),
        el("div", { className: "end" }, el("button", { className: "b drop", type: "button", onclick: () => { this.area = -1; this.set("zasady", v.zasady.filter((_, other) => other !== at)); } }, "Usuń obszar"))) : null);
    });
    const free = places.filter((item) => !v.zasady.some((row) => row.obszar === item.entity));
    const add = el("select", { ariaLabel: "Dodaj obszar", onchange: () => { if (!add.value) return; if (add.value === "+") { this.addArea(); return; } const place = this.place(add.value); this.area = v.zasady.length; this.touched = true; this.set("zasady", [...v.zasady, withSwitches({ obszar: place.entity }, place.teryt)]); } },
      el("option", { value: "" }, "+ Dodaj obszar"), ...free.map((item) => el("option", { value: item.entity }, item.name)), el("option", { value: "+" }, "inny, dodam go w integracji…"));
    add.dataset.k = "addarea";
    return [el("b", {}, "Obszary"), ...rows, add];
  }

  field(key) {
    const { el, v, kind } = this, field = FIELDS[kind][key], value = v[key];
    if (HIDDEN[key]?.(v, kind, this.look())) return null;
    const help = field.help ? el("div", { className: "muted" }, field.help) : null, box = (...nodes) => el("div", { className: "f" }, el("b", {}, field.name), ...nodes, help);
    if (field.type === "areas") return el("div", { className: "f" }, ...this.areas());
    if (field.type === "levels") return box(this.levels(key, field));
    if (field.type === "phones") return box(...this.many(key, this.look().phones, field.name));
    if (field.type === "things") return box(...this.many(key, this.look().things(field.domain), field.name));
    let input;
    if (field.type === "node") {
      input = el("select", { ariaLabel: field.name, onchange: () => this.set(key, input.value ? [input.value] : []) }, el("option", { value: "" }, "wybierz"), ...this.look().nodes.map((item) => el("option", { value: item.id }, item.name)));
      input.value = value[0] || ""; input.dataset.k = key;
      return box(input);
    }
    if (field.type === "yes") {
      input = el("input", { type: "checkbox", className: "sw", checked: !!value, onchange: () => this.set(key, input.checked) });
      input.setAttribute("role", "switch"); input.setAttribute("aria-label", field.name); input.dataset.k = key;
      return el("div", { className: "f" }, el("label", { className: "yes" }, el("span", {}, field.name), input), help);
    }
    if (field.type === "choice") input = el("select", { ariaLabel: field.name, onchange: () => this.set(key, input.value) }, ...Object.entries(field.options).map(([id, name]) => el("option", { value: id }, name)), field.options[value] ? null : el("option", { value }, value));
    else if (field.type === "number") {
      const shown = el("output", {}, `${value} ${field.unit}`.trim());
      input = el("input", { type: "range", min: field.min, max: field.max, step: field.step, ariaLabel: field.name, oninput: () => { shown.textContent = `${input.value} ${field.unit}`.trim(); this.set(key, Number(input.value), false); } });
      input.value = value; input.dataset.k = key;
      return box(el("div", { className: "slide" }, input, shown));
    } else if (field.type === "color") input = el("input", { type: "color", ariaLabel: field.name, onchange: () => this.set(key, [1, 3, 5].map((at) => parseInt(input.value.slice(at, at + 2), 16)), false) });
    else input = el("input", { type: "text", ariaLabel: field.name, oninput: () => this.set(key, input.value, false) });
    input.value = field.type === "color" ? `#${value.map((part) => Number(part).toString(16).padStart(2, "0")).join("")}` : value; input.dataset.k = key;
    return field.type === "color" ? el("label", { className: "yes" }, el("span", {}, field.name), input) : box(input);
  }

  draw() {
    const { el, kind } = this, active = this.node.getRootNode().activeElement?.dataset?.k;
    if (this.busy) { this.node.replaceChildren(el("div", { className: "busy", role: "status" }, "Zapisuję w automatyzacji…")); return; }
    const folded = FOLDS[kind].flatMap(([, keys]) => keys), nodes = Object.keys(FIELDS[kind]).filter((key) => !folded.includes(key)).map((key) => this.field(key));
    const folds = FOLDS[kind].map(([name, keys, about]) => {
      const open = this.open === name, head = el("button", { type: "button", onclick: () => { this.open = open ? "" : name; this.draw(); } }, el("span", {}, name, el("div", { className: "muted" }, about(this.v))), el("span", { ariaHidden: "true" }, open ? "▴" : "▾"));
      head.ariaExpanded = String(open); head.dataset.k = `fold${name}`;
      return el("div", { className: `fold ${open ? "on" : ""}` }, head, open ? el("div", { className: "in" }, ...keys.map((key) => this.field(key))) : null);
    });
    this.why = el("div", { className: "why", role: "alert" });
    this.saver = el("button", { className: "b save", type: "button", onclick: () => this.run(() => this.save(this.alias, this.result())) }, "Zapisz");
    const own = OWN_FIELDS[kind].filter((key) => [this.input[key] ?? []].flat().length);
    const more = { telefon: "Dodatkowe akcje ustawisz w automatyzacji", dom: "„Tylko gdy” i dodatkowe akcje ustawisz w automatyzacji", meshcore: "Otwórz automatyzację" }[kind];
    const edit = this.edit ? el("button", { className: "lnk", type: "button", onclick: () => this.edit() }, more) : null;
    this.node.replaceChildren(...[...nodes, ...folds, edit, own.length ? el("div", { className: "muted" }, "Masz tam już własne. Zapis na tej stronie ich nie zmienia.") : null, this.why,
      this.sure ? el("div", { className: "f", role: "alert" }, el("span", {}, { telefon: "Usunąć? Na ten telefon nie przyjdzie już żadne ostrzeżenie.", dom: "Usunąć? Syrena i światła nie włączą się już przy ostrzeżeniu.", meshcore: "Usunąć razem z wierszami? Ostrzeżenia nie pójdą już na żaden kanał." }[kind]),
        el("div", { className: "end" }, el("button", { className: "b", type: "button", onclick: () => this.run(() => this.remove()) }, "Usuń"), el("button", { className: "b", type: "button", onclick: () => { this.sure = false; this.draw(); } }, "Anuluj")))
        : el("div", { className: "end" }, this.saver, el("button", { className: "b", type: "button", onclick: () => this.close() }, "Anuluj"), this.remove ? el("button", { className: "b drop", type: "button", onclick: () => { this.sure = true; this.draw(); } }, "Usuń") : null)].filter(Boolean));
    this.check();
    if (active) [...this.node.querySelectorAll("[data-k]")].find((item) => item.dataset.k === active)?.focus({ preventScroll: true });
  }
}

// Krótki opis pod nazwą: telefony, obszary i poziomy
export const describe = (kind, input, { places, phones }) => {
  const v = values(kind, input), old = isOld(kind, input), name = (id) => places.find((item) => item.entity === id)?.name || "obszar spoza integracji";
  const areas = (v.zasady?.length ? v.zasady : [input.obszary ?? []].flat()).map((item) => name(item.obszar || item));
  const who = (v.telefony || []).map((id) => phones.find((item) => item.id === id)?.name || "telefon, którego nie widać");
  const out = { telefon: [who.join(", "), areas.join(", "), v.poziomy?.join(", ")], dom: [areas.join(", "), v.poziomy?.join(", ")], meshcore: [who.join(", ") || "brak telefonu", v.gotowe ? "potwierdzone, że nikt inny nie nadaje" : "bez potwierdzenia, więc na kanały publiczne nic nie idzie"] }[kind];
  return [...out, old && kind !== "meshcore" && "działa po staremu"].filter(Boolean).join(" · ");
};
