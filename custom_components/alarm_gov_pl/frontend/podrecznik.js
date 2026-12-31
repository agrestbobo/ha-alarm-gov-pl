// Pomoc w widoku integracji: działy jak w Ustawieniach, opisy przycisków i wyszukiwarka.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski” i „Mesh Radio Chat + Bot”.
const V = new URL(import.meta.url).search;

export const MANUAL_CSS = `
.man{max-width:1240px;margin:0 auto;padding:16px;display:grid;grid-template-columns:minmax(0,1fr);gap:16px;line-height:1.5}
.man>input{width:100%;box-sizing:border-box;min-height:46px;padding:8px 14px;font:inherit;color:inherit;background:var(--primary-background-color);border:1px solid var(--divider-color);border-radius:10px}
.man .part{display:grid;grid-template-columns:minmax(0,1fr);gap:4px}.man h2{margin:0 0 4px;font-size:20px;font-weight:700;line-height:1.3}.man h3{margin:18px 0 4px;padding:8px 12px;border-radius:8px;font-size:17px;font-weight:700;line-height:1.3;background:color-mix(in srgb,var(--primary-text-color) 9%,transparent)}
.man p,.man ul,.man ol{margin:0 0 12px}.man ul,.man ol{padding-left:22px}.man li{margin:4px 0}
.man details{border-top:1px solid var(--divider-color)}.man summary{display:flex;justify-content:space-between;gap:12px;padding:12px 0;font-weight:500;cursor:pointer;list-style:none}
.man summary::-webkit-details-marker{display:none}.man summary small{display:block;font-weight:400;font-size:13px;color:var(--secondary-text-color)}
.man summary::after{content:"";flex:none;width:8px;height:8px;margin:5px 6px 0;border:solid var(--secondary-text-color);border-width:0 2px 2px 0;transform:rotate(45deg)}
.man details[open]>summary::after{transform:rotate(225deg);margin-top:10px}
.man a,.man .to{color:var(--primary-color)}.man .to{font:inherit;background:none;border:0;padding:0;text-align:left;text-decoration:underline;cursor:pointer}.man b{font-weight:600}
.man code{font-family:var(--ha-font-family-code,monospace);font-size:13px;background:var(--secondary-background-color);border-radius:4px;padding:1px 4px;overflow-wrap:anywhere}
.man pre{margin:0 0 8px;padding:12px;overflow:auto;background:var(--secondary-background-color);border-radius:8px;line-height:1.45}.man pre code{padding:0;background:none;white-space:pre;overflow-wrap:normal}
.man dl{display:grid;grid-template-columns:minmax(84px,auto) minmax(0,1fr);gap:4px 14px;margin:0 0 14px;padding:10px 12px;font-size:14px;background:var(--secondary-background-color);border-radius:10px}.man dt{color:var(--secondary-text-color)}.man dd{margin:0}
.man .table{overflow:auto;margin:0 0 12px}.man table{border-collapse:collapse;font-size:14px}.man th,.man td{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid var(--divider-color);vertical-align:top}
.man .found{background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--ha-card-border-color,var(--divider-color));border-radius:var(--ha-card-border-radius,12px);padding:4px 16px}.man .found>details:first-child{border:0}.man .quiet{color:var(--secondary-text-color);font-size:14px}
.man .secs:not(.tight)>.in{max-height:max(380px,calc(100vh - 230px));overflow-y:auto} /* lista działów zostaje na ekranie */
.man [hidden]{display:none!important}`;

const node = (tag, props = {}, ...children) => {
  const made = Object.assign(document.createElement(tag), props);
  made.append(...children);
  return made;
};

const TYPE = (line) => (line.startsWith("|") ? "table" : line.startsWith(":: ") ? "dl" : /^- /.test(line) ? "ul" : /^\d+\. /.test(line) ? "ol" : "p");

// # dział {#id}, > podpis, ## grupa albo hasło, {#dział.część} = to hasło otwiera „?” przy tej części strony, ### hasło w grupie, {admin} = tylko administrator, :: Co: wartość
export function parse(markdown) {
  const parts = [], lines = markdown.replace(/<!-- tylko GitHub -->[\s\S]*?<!-- koniec -->\n?/g, "").split("\n");
  let part, blocks;
  const marked = (text) => {
    const made = heading(text);
    return { ...made, id: made.ids[0] || "" };
  };
  const heading = (text) => ({ title: text.replace(/\s*\{[^}]*\}/g, "").trim(), ids: (/\{#([\w. -]+)\}/.exec(text)?.[1] || "").split(" ").filter(Boolean), admin: /\{admin\}/.test(text) });
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!line.trim()) continue;
    if (line.startsWith("# ")) {
      parts.push(part = { ...marked(line.slice(2)), sub: "", intro: [], items: [] });
      blocks = part.intro;
    } else if (line.startsWith("> ") && !blocks.length && !part.items.length) part.sub = line.slice(2);
    else if (line.startsWith("## ") || line.startsWith("### ")) {
      const deep = line.startsWith("###");
      if (deep && !part.items.at(-1)?.deep) part.items.at(-1).group = true;
      part.items.push({ ...marked(line.slice(deep ? 4 : 3)), deep, blocks: [] });
      blocks = part.items.at(-1).blocks;
    } else if (line.startsWith("```")) {
      const code = [];
      while (++i < lines.length && !lines[i].startsWith("```")) code.push(lines[i]);
      blocks.push({ type: "code", text: `${code.join("\n")}\n` });
    } else {
      const type = TYPE(line);
      if (type === "p" || !lines[i - 1]?.trim() || blocks.at(-1)?.type !== type) blocks.push({ type, lines: [] });
      blocks.at(-1).lines.push(line);
    }
  }
  return parts;
}

// Opis dla administratora nie pokazuje się zwykłemu kontu, razem z grupą, w której nic nie zostało
export const allowed = (parts, admin) => parts.filter((part) => admin || !part.admin).map((part) => {
  const items = part.items.filter((item) => admin || !item.admin);
  return { ...part, items: items.filter((item, i) => !item.group || items[i + 1]?.deep) };
}).filter((part) => part.intro.length || part.items.length);

// **pogrubienie**, `kod`, [strona](https://…) i [zakładka](#nazwa). Reszta to zwykły tekst, bez wstawiania HTML
export function inline(text, { go, docs = "https://github.com/" } = {}) {
  return text.split(/(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/).filter(Boolean).map((piece) => {
    if (piece.startsWith("**")) return node("b", {}, ...inline(piece.slice(2, -2), { go, docs }));
    if (piece.startsWith("`")) return node("code", {}, piece.slice(1, -1));
    const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(piece);
    if (!link) return piece;
    if (link[2].startsWith("#")) return go ? node("button", { className: "to", type: "button", onclick: () => go(link[2].slice(1)) }, link[1]) : node("b", {}, link[1]);
    const url = new URL(link[2], docs);
    return url.protocol === "https:" ? node("a", { href: url.href, target: "_blank", rel: "noopener" }, link[1]) : link[1];
  });
}

export const plain = (text) => text.toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const words = (item) => plain([item.title, ...item.blocks.flatMap((block) => block.lines || [block.text])].join(" "));

// Rysowanie bloków i haseł, wspólne dla Pomocy i okienka „?”
const painter = ({ go, docs, code }) => {
  const text = (line) => inline(line, { go, docs });
  const draw = (block) => {
    if (block.type === "code") return code ? code(block) : node("pre", {}, node("code", {}, block.text));
    if (block.type === "p") return node("p", {}, ...text(block.lines.join(" ")));
    if (block.type === "dl") return node("dl", {}, ...block.lines.flatMap((line) => { const [, name, value] = /^:: ([^:]+): (.+)$/.exec(line); return [node("dt", {}, name), node("dd", {}, ...text(value))]; }));
    if (block.type === "table") {
      const cells = (line) => line.split("|").slice(1, -1).map((cell) => cell.trim()), [head, , ...rows] = block.lines;
      return node("div", { className: "table" }, node("table", {}, node("tr", {}, ...cells(head).map((cell) => node("th", {}, ...text(cell)))),
        ...rows.map((row) => node("tr", {}, ...cells(row).map((cell) => node("td", {}, ...text(cell)))))));
    }
    return node(block.type, {}, ...block.lines.map((line) => node("li", {}, ...text(line.replace(/^(- |\d+\. )/, "")))));
  };
  const entry = (item, from) => node("details", {}, node("summary", {}, node("span", {}, item.title, ...(from ? [node("small", {}, from)] : []))), ...item.blocks.map(draw));
  return { draw, entry };
};

// open = dział na start, go = przejście do zakładki, code = własne rysowanie przykładów, before = dodatek na górze działu
export async function buildManual({ parts, admin, open = "", go, docs, texts, code, before, foot }) {
  const { sections, SECTIONS_CSS } = await import(new URL(`./sekcje.js${V}`, import.meta.url).href);
  const { draw, entry } = painter({ go, docs, code });
  const shown = allowed(parts, admin);
  // Na start dział albo jedno hasło, z którym ktoś przyszedł z okienka „?”
  const chosen = shown.find((part) => part.id === open) || shown.find((part) => part.items.some((item) => item.ids.includes(open))), rows = new Map();
  const keep = (item, row) => { for (const id of item.ids) rows.set(id, row); return row; };
  const list = sections(shown.map((part) => ({ id: part.id || part.title, name: part.title, body: [node("section", { className: "part" }, node("h2", {}, part.title), ...part.intro.map(draw), ...(before?.(part) || []),
    ...part.items.flatMap((item) => (item.group ? [keep(item, node("h3", {}, item.title)), ...item.blocks.map(draw)] : [keep(item, entry(item))])))] })), { open: chosen?.id || chosen?.title || "" });
  for (const part of shown) if (part.sub) list.status(part.id || part.title, part.sub);
  const found = node("div", { className: "found", hidden: true });
  const search = node("input", { type: "search", placeholder: texts.search, oninput: () => {
    const query = plain(search.value.trim()), active = query.length > 1;
    list.root.hidden = active;
    found.hidden = !active;
    if (!active) return;
    const all = shown.flatMap((part) => part.items.filter((item) => !item.group).map((item) => ({ item, part })));
    const hits = all.filter(({ item }) => words(item).includes(query)).sort((a, b) => plain(b.item.title).includes(query) - plain(a.item.title).includes(query));
    found.replaceChildren(...(hits.length ? hits.map(({ item, part }, i) => Object.assign(entry(item, part.title), { open: hits.length < 3 || (!i && plain(item.title).includes(query)) })) : [node("p", { className: "quiet", style: "margin:12px 0" }, texts.none)]));
  } });
  search.setAttribute("aria-label", texts.search);
  const aim = rows.get(open);
  if (aim) { aim.open = true; setTimeout(() => aim.scrollIntoView({ block: "start" }), 60); }
  return node("div", { className: "man" }, node("style", {}, SECTIONS_CSS + MANUAL_CSS), search, list.root, found, ...(foot ? [node("div", { className: "quiet" }, foot)] : []));
}

export const HELPER_CSS = `
dialog.asked{box-sizing:border-box;width:min(620px,calc(100vw - 32px));max-width:none;max-height:min(80vh,720px);margin:auto;padding:0;border:1px solid var(--primary-color);border-radius:16px;overflow:hidden;background:var(--ha-card-background,var(--card-background-color));color:var(--primary-text-color)}
dialog.asked[open]{display:flex;flex-direction:column}dialog.asked::backdrop{background:rgba(0,0,0,.5)}
.asked header{all:unset;display:flex;align-items:center;gap:12px;padding:14px 14px 10px 20px}.asked header b{flex:1;font-size:19px;font-weight:700;line-height:1.3}.asked .x{flex:none;width:40px;height:40px;padding:0;border:0;border-radius:50%;background:var(--secondary-background-color);color:inherit;font:inherit;cursor:pointer}
.asked .man{display:block;margin:0;padding:0 20px 6px;overflow-y:auto;overscroll-behavior:contain;font-size:15px}.asked footer{padding:10px 20px 14px;border-top:1px solid var(--divider-color)}.asked footer button{font:inherit;background:none;border:0;padding:8px 0;color:var(--primary-color);text-decoration:underline;cursor:pointer}
@media (max-width:600px){dialog.asked{width:100vw;max-height:85vh;margin:auto 0 0;border-width:1px 0 0;border-radius:18px 18px 0 0;padding-bottom:env(safe-area-inset-bottom)}}`;

// Okienko „?”: jedno hasło z Pomocy nad stroną. load() = części z pliku, more(id) = otwórz Pomoc na tym haśle
export const helper = ({ load, admin, go, more, docs, texts }) => {
  let parts = [];
  const ready = load().then((found) => { parts = allowed(found, admin); }, () => {});
  const find = (id) => {
    for (const { items } of parts) {
      const at = items.findIndex((item) => item.ids.includes(id));
      if (at < 0) continue;
      const under = [];
      if (items[at].group) for (let i = at + 1; items[i]?.deep; i++) under.push(items[i]);
      return { item: items[at], under };
    }
    return null;
  };
  return {
    ready,
    has: (id) => !!find(id),
    open(id, host) {
      const found = find(id);
      if (!found) { more(id); return; }
      const box = node("dialog", { className: "asked" }), leave = (then) => { box.close(); then?.(); };
      const { draw, entry } = painter({ go: (to) => leave(() => go(to)), docs });
      const close = node("button", { className: "x", type: "button", title: texts.close, onclick: () => leave() }, "✕");
      close.setAttribute("aria-label", texts.close);
      box.setAttribute("aria-label", found.item.title);
      box.append(node("style", {}, MANUAL_CSS + HELPER_CSS), node("header", {}, node("b", {}, found.item.title), close),
        node("div", { className: "man" }, ...found.item.blocks.map(draw), ...found.under.map((item, i) => Object.assign(entry(item), { open: !i && !found.item.blocks.length }))),
        node("footer", {}, node("button", { type: "button", onclick: () => leave(() => more(id)) }, texts.more)));
      box.addEventListener("click", (ev) => { if (ev.target === box) leave(); });
      box.addEventListener("close", () => box.remove());
      (host.body || host).append(box);
      box.showModal();
    },
  };
};
