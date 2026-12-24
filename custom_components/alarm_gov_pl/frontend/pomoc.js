// Pomoc w widoku „Alerty”. Treść z plików Markdown, przykłady dostają encje użytkownika.
const DOCS = "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/docs/";
const SAMPLE_TERYT = "1261";
const SUFFIXES = {
  danger: "pilne_ostrzezenie", connection: "polaczenie", alert: "zmiana_ostrzezenia",
  active: "aktywne_ostrzezenia", level: "najwyzszy_poziom", latest: "ostatni_komunikat", history: "historia",
};

export const HELP_CSS = `
.help{max-width:860px;margin:0 auto;padding:16px;display:grid;gap:16px;grid-template-columns:minmax(0,1fr);line-height:1.5}
.narrow .help{padding:8px;gap:8px}
.help p,.help ul,.help ol{margin:0 0 12px}.help ul,.help ol{padding-left:24px}.help li{margin:4px 0}
.help details{border-top:1px solid var(--divider-color)}.help summary{display:flex;justify-content:space-between;gap:12px;padding:12px 0;font-weight:500;cursor:pointer;list-style:none}
.help summary::-webkit-details-marker{display:none}
.help summary::after{content:"";flex:none;width:8px;height:8px;margin:4px 6px 0;border:solid var(--secondary-text-color);border-width:0 2px 2px 0;transform:rotate(45deg)}
.help details[open]>summary::after{transform:rotate(225deg);margin-top:9px}
.help a{color:var(--primary-color)}.help b{font-weight:600}
.help code{font-family:var(--ha-font-family-code,monospace);font-size:13px;background:var(--secondary-background-color);border-radius:4px;padding:1px 4px;overflow-wrap:anywhere}
.help pre{margin:0 0 8px;padding:12px;overflow:auto;background:var(--secondary-background-color);border-radius:8px;line-height:1.45}
.help pre code{padding:0;background:none;white-space:pre;overflow-wrap:normal}
.help .table{overflow:auto;margin:0 0 12px}.help table{border-collapse:collapse;font-size:14px}
.help th,.help td{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid var(--divider-color);vertical-align:top}
.help .copy{display:flex;flex-wrap:wrap;align-items:center;gap:12px;margin:0 0 16px}
.help label{display:grid;gap:4px;font-size:14px;margin-bottom:12px;max-width:360px}`;

// **pogrubienie**, `kod` i [link](adres); reszta to zwykły tekst, bez wstawiania HTML
export function inline(el, text) {
  return text.split(/(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/).filter(Boolean).map((part) => {
    if (part.startsWith("**")) return el("b", {}, ...inline(el, part.slice(2, -2)));
    if (part.startsWith("`")) return el("code", {}, part.slice(1, -1));
    const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(part);
    if (!link) return part;
    const url = new URL(link[2], DOCS);
    return url.protocol === "https:"
      ? el("a", { href: url.href, target: "_blank", rel: "noopener" }, ...inline(el, link[1])) : link[1];
  });
}

export function parse(markdown) {
  const parts = [];
  let blocks = null;
  const lines = markdown.replace(/<!-- tylko GitHub -->[\s\S]*?<!-- koniec -->\n?/g, "").split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (line.startsWith("# ")) {
      parts.push({ title: line.slice(2), intro: [], items: [] });
      blocks = parts.at(-1).intro;
    } else if (line.startsWith("## ")) {
      parts.at(-1).items.push({ title: line.slice(3), blocks: [] });
      blocks = parts.at(-1).items.at(-1).blocks;
    } else if (line.startsWith("```")) {
      const code = [];
      while (++i < lines.length && !lines[i].startsWith("```")) code.push(lines[i]);
      blocks.push({ type: "code", text: `${code.join("\n")}\n` });
    } else {
      const type = line.startsWith("|") ? "table" : /^- /.test(line) ? "ul" : /^\d+\. /.test(line) ? "ol" : "p";
      const same = type !== "p" && lines[i - 1]?.trim() && blocks.at(-1)?.type === type;
      if (!same) blocks.push({ type, lines: [] });
      blocks.at(-1).lines.push(line);
    }
  }
  return parts;
}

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

export async function buildHelp({ el, hass, areas, base, version, go }) {
  const load = async (name) => {
    const response = await fetch(new URL(name, base), { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return parse(await response.text());
  };
  const parts = await load("pomoc/pomoc.md");
  if (hass.user?.is_admin) parts.splice(2, 0, ...await load("pomoc/automatyzacje.md"));

  const root = el("div", { className: "help" });
  // Najpierw obszary użytkownika, potem wszystkie pozostałe z kraju
  const choices = new Map(areas.map((item) => [`${item.name}${item.teryt ? ` (${item.teryt})` : ""}`, item]));
  try {
    const mine = new Set(areas.map((item) => item.teryt));
    for (const option of await hass.callWS({ type: "alarm_gov_pl/areas" })) {
      const item = future(option);
      if (item && !mine.has(item.teryt)) choices.set(option, item);
    }
  } catch (err) { /* zostają własne obszary */ }
  let area = [...choices.values()][0];
  const examples = [];
  const cells = (line) => line.split("|").slice(1, -1).map((cell) => cell.trim());

  const render = (block) => {
    if (block.type === "code") {
      const code = el("code");
      const todo = el("p", { className: "muted" });
      const button = el("button", { className: "b", onclick: async () => {
        button.textContent = await copy(code.textContent, root) ? "Skopiowano ✓" : "Zaznacz i skopiuj ręcznie";
        setTimeout(() => { button.textContent = "Kopiuj"; }, 2500);
      } }, "Kopiuj");
      examples.push(() => {
        code.textContent = personalize(block.text, area);
        const left = placeholders(code.textContent, hass.states).filter((id) => !Object.values(area?.entities || {}).includes(id));
        todo.replaceChildren(...(left.length ? ["Zamień na swoje: ", ...left.flatMap((id, i) => [i ? ", " : "", el("code", {}, id)])] : []));
        todo.hidden = !left.length;
      });
      return el("div", {}, el("pre", {}, code), todo, el("div", { className: "copy" }, button));
    }
    if (block.type === "table") {
      const [head, , ...rows] = block.lines;
      return el("div", { className: "table" }, el("table", {},
        el("tr", {}, ...cells(head).map((cell) => el("th", {}, ...inline(el, cell)))),
        ...rows.map((row) => el("tr", {}, ...cells(row).map((cell) => el("td", {}, ...inline(el, cell)))))));
    }
    if (block.type === "p") return el("p", {}, ...inline(el, block.lines.join(" ")));
    return el(block.type, {}, ...block.lines.map((line) => el("li", {}, ...inline(el, line.replace(/^(- |\d+\. )/, "")))));
  };

  for (const part of parts) {
    const card = el("section", { className: "card" }, el("h2", {}, part.title), ...part.intro.map(render));
    if (part.items.some((item) => item.blocks.some((block) => block.type === "code")) && choices.size) {
      const list = el("datalist", { id: "obszary" }, ...[...choices.keys()].map((value) => el("option", { value })));
      const input = el("input", { type: "search", autocomplete: "off", value: [...choices.keys()][0] });
      input.setAttribute("list", "obszary");
      const note = el("p", { className: "muted", hidden: true }, "Tego obszaru jeszcze nie obserwujesz. Przykłady zadziałają, gdy go dodasz. ",
        el("button", { className: "b", onclick: () => go("/config/integrations/integration/alarm_gov_pl") }, "Dodaj obszar"));
      let last = input.value;
      const pick = () => {
        if (!choices.has(input.value)) return;
        last = input.value;
        area = choices.get(last);
        note.hidden = !area.missing;
        examples.forEach((update) => update());
      };
      input.addEventListener("input", pick);
      // Puste pole pokazuje całą listę, a bez wyboru wraca poprzedni obszar
      input.addEventListener("focus", () => { input.placeholder = last; input.value = ""; });
      input.addEventListener("blur", () => { input.value = last; });
      input.addEventListener("keydown", (ev) => { if (ev.key === "Enter") input.blur(); });
      card.append(el("label", {}, "Przygotuj przykłady dla obszaru (wpisz kilka liter, np. pozn)", input, list), note);
      note.hidden = !area.missing;
    }
    card.append(...part.items.map((item) => el("details", {}, el("summary", {}, item.title), ...item.blocks.map(render))));
    root.append(card);
  }
  examples.forEach((update) => update());
  if (version) root.append(el("div", { className: "muted" }, `Wersja integracji: ${version}`));
  return root;
}
