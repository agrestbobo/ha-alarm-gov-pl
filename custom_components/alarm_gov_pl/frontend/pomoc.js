// Pomoc w widoku „Alerty”. Treść z plików Markdown, przykłady dostają encje użytkownika.
const DOCS = "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/docs/";
const SAMPLE_TERYT = "1261";
const SUFFIXES = {
  danger: "pilne_ostrzezenie", connection: "polaczenie", alert: "zmiana_ostrzezenia",
  active: "aktywne_ostrzezenia", level: "najwyzszy_poziom", latest: "ostatni_komunikat", history: "historia",
};

export const HELP_CSS = `
.help-button{margin-left:auto}
.man .copy{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:0 0 16px}
.man label{display:grid;gap:4px;font-size:14px;margin-bottom:12px;max-width:360px}`;

// Encje, jakie dostanie obszar po dodaniu go w integracji, np. "powiat bielski, śląskie (2402)"
export function future(option) {
  const [, full, teryt] = /^(.+) \((PL|\d{2,7})\)$/.exec(option) || [];
  if (!teryt) return null;
  const name = full.split(",")[0];
  const slug = name.toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "_");
  const domains = { danger: "binary_sensor", connection: "binary_sensor", alert: "event" };
  return { name, teryt, missing: true, entities: Object.fromEntries(Object.entries(SUFFIXES)
    .map(([key, suffix]) => [key, `${domains[key] || "sensor"}.ostrzezenia_${slug}_${suffix}`])) };
}

// Encje i kod obszaru z przykładów zamień na wybrane przez użytkownika
export function personalize(code, area) {
  if (!area) return code;
  let result = code;
  for (const [key, suffix] of Object.entries(SUFFIXES)) {
    if (area.entities[key]) result = result.replace(new RegExp(`\\b[a-z_]+\\.ostrzezenia_[a-z_]+?_${suffix}\\b`, "g"), area.entities[key]);
  }
  return area.teryt ? result.replace(`"${SAMPLE_TERYT}"`, `"${area.teryt}"`) : result;
}

// Co jeszcze trzeba podmienić ręcznie, np. rolety. Akcje też mają kropkę, więc je pomijamy
export function placeholders(code, states) {
  const found = [...code.matchAll(/entity(?:_id)?: ([a-z_]+\.[a-z0-9_]+)/g)].map((match) => match[1]);
  return [...new Set(found)].filter((id) => !states[id]);
}

async function copy(text, root) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (err) {
    // Schowek działa tylko przez https, a wiele osób ma lokalny adres http
    const field = document.createElement("textarea");
    field.value = text;
    field.style.cssText = "position:fixed;top:0;opacity:0";
    root.append(field);
    field.select();
    const done = document.execCommand("copy");
    field.remove();
    return done;
  }
}

export async function buildHelp({ el, hass, areas, base, version, go, open, tab }) {
  const { buildManual, parse } = await import(new URL(`podrecznik.js${new URL(base).search}`, base).href);
  const load = async (name) => {
    const response = await fetch(new URL(name, base), { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return parse(await response.text());
  };
  const admin = !!hass.user?.is_admin, parts = await load("pomoc/pomoc.md");
  // Przykłady są też osobną stroną na GitHubie, więc bez znaczników w nagłówku
  if (admin) parts.splice(-1, 0, ...(await load("pomoc/automatyzacje.md")).map((part) => ({ ...part, id: "examples", admin: true, sub: "gotowy kod dla Twojego obszaru" })));

  // Najpierw obszary użytkownika, potem wszystkie pozostałe z kraju
  const choices = new Map(areas.map((item) => [`${item.name}${item.teryt ? ` (${item.teryt})` : ""}`, item]));
  try {
    const mine = new Set(areas.map((item) => item.teryt));
    for (const option of await hass.callWS({ type: "alarm_gov_pl/areas" })) {
      const item = future(option);
      if (item && !mine.has(item.teryt)) choices.set(option, item);
    }
  } catch (err) { /* zostają własne obszary */ }
  let area = [...choices.values()][0], root;
  const examples = [];

  const code = (block) => {
    const text = el("code"), todo = el("p", { className: "muted" });
    const button = el("button", { className: "b", onclick: async () => {
      button.textContent = await copy(text.textContent, root) ? "Skopiowano ✓" : "Zaznacz i skopiuj ręcznie";
      setTimeout(() => { button.textContent = "Kopiuj"; }, 2500);
    } }, "Kopiuj");
    const update = () => {
      text.textContent = personalize(block.text, area);
      const left = placeholders(text.textContent, hass.states).filter((id) => !Object.values(area?.entities || {}).includes(id));
      todo.replaceChildren(...(left.length ? ["Zamień na swoje: ", ...left.flatMap((id, i) => [i ? ", " : "", el("code", {}, id)])] : []));
      todo.hidden = !left.length;
    };
    examples.push(update);
    update();
    return el("div", {}, el("pre", {}, text), todo, el("div", { className: "copy" }, button));
  };

  const picker = (part) => {
    if (part.id !== "examples" || !choices.size) return [];
    const list = el("datalist", { id: "obszary" }, ...[...choices.keys()].map((value) => el("option", { value })));
    const input = el("input", { type: "search", autocomplete: "off", value: [...choices.keys()][0] });
    input.setAttribute("list", "obszary");
    const note = el("p", { className: "muted", hidden: !area.missing }, "Tego obszaru jeszcze nie obserwujesz. Przykłady zadziałają, gdy go dodasz. ",
      el("button", { className: "b", onclick: () => go("/config/integrations/integration/alarm_gov_pl") }, "Dodaj obszar"));
    let last = input.value;
    input.addEventListener("input", () => {
      if (!choices.has(input.value)) return;
      last = input.value;
      area = choices.get(last);
      note.hidden = !area.missing;
      examples.forEach((update) => update());
    });
    // Puste pole pokazuje całą listę, a bez wyboru wraca poprzedni obszar
    input.addEventListener("focus", () => { input.placeholder = last; input.value = ""; });
    input.addEventListener("blur", () => { input.value = last; });
    input.addEventListener("keydown", (ev) => { if (ev.key === "Enter") input.blur(); });
    return [el("label", {}, "Przygotuj przykłady dla obszaru (wpisz kilka liter, np. pozn)", input, list), note];
  };

  root = await buildManual({ parts, admin, open, go: tab, docs: DOCS, code, before: picker, foot: version && `Wersja integracji: ${version}`,
    texts: { search: "Szukaj w pomocy, np. „próba” albo „wycisz”", none: "Nic takiego nie ma. Spróbuj innego słowa." } });
  return root;
}
