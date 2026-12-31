// Wspólny wygląd: tytuły części, kolory stanów i tekst na wybranym przycisku.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski”, „Mesh Radio Chat + Bot” i „Strażnik sieci dla UniFi”.

// Kolor stanu mieszany z kolorem tekstu, więc jest czytelny w jasnym i ciemnym motywie
const state = (color, part) => `color-mix(in srgb,${color} ${part}%,var(--primary-text-color))`;
const shade = (part) => `color-mix(in srgb,var(--primary-text-color) ${part}%,transparent)`;

export const STYLE_CSS = `
:host{--st-tab:color-mix(in srgb,var(--app-header-text-color,#fff) 13%,transparent);--st-ok:${state("#43a047", 60)};--st-warn:${state("#fb8c00", 55)};--st-bad:${state("#e53935", 68)}}
.st-title{margin:0;font-size:20px;font-weight:700;line-height:1.3;color:var(--primary-text-color)}
.st-box{display:flex;flex-direction:column;gap:10px;min-width:0;margin:0;padding:0 14px 14px;border:1px solid ${shade(18)};border-radius:12px}
.st-box>.st-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px 12px;margin:0 -14px 2px;padding:10px 14px;border:0;border-radius:11px 11px 0 0;font-size:17px;font-weight:700;line-height:1.3;color:var(--primary-text-color);background:${shade(9)}}
.st-box>.st-bar .muted{font-weight:400}.st-box>.st-bar .b:not(.danger){background:none;border-color:${shade(28)};font-weight:500}
.secs .in>:not(.askrow)+.st-box,.secs .in>.st-box+*,.secs .in>div+div>.st-box:first-child{margin-top:16px}
.secs .in>.card:not(:only-child):not(.askrow+:last-child)>h2:first-child{margin:-14px -14px 2px;padding:10px 14px;border-radius:11px 11px 0 0;font-size:17px;font-weight:700;line-height:1.3;background:${shade(9)}}`;

// Każdy nagłówek h3 w karcie zaczyna nową część w ramce. first = pierwszy h3 jest tytułem całej karty
export const boxed = (card, { first = false } = {}) => {
  let box = null, seen = false;
  for (const child of [...card.children]) {
    const title = child.matches("h3") && !child.classList.contains("st-title");
    if (title && first && !seen) child.classList.add("st-title");
    else if (title) {
      box = document.createElement("section");
      box.className = "st-box";
      child.classList.add("st-bar");
      child.replaceWith(box);
      box.append(child);
    } else if (child.matches(".st-box,.st-end")) box = null;
    else if (box) box.append(child);
    seen ||= child.matches("h2,h3");
  }
  return card;
};

// Motywy często podają biały tekst nawet na żółtym przycisku, więc kolor tekstu wynika z jasności tła
const brightness = (color) => {
  const pen = document.createElement("canvas").getContext("2d");
  pen.fillStyle = color;
  pen.fillRect(0, 0, 1, 1);
  const [r, g, b] = [...pen.getImageData(0, 0, 1, 1).data].map((value) => value / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const inkFor = (color) => (brightness(color) > 0.18 ? "#111111" : "#ffffff");
const primaryOf = (host) => getComputedStyle(host).getPropertyValue("--primary-color").trim();
// Wybrana zakładka w kolorze głównym, ale tylko tam, gdzie widać go na nagłówku. W wielu motywach nagłówek sam ma ten kolor
export const mark = (host) => {
  const primary = primaryOf(host), header = host.shadowRoot?.querySelector("header");
  if (!primary || !header) return;
  const [a, b] = [brightness(primary), brightness(getComputedStyle(header).backgroundColor)].sort((x, y) => y - x);
  host.style[(a + 0.05) / (b + 0.05) >= 3 ? "setProperty" : "removeProperty"]("--st-mark", primary);
};
export const paint = (host) => {
  const primary = primaryOf(host);
  if (primary) host.style.setProperty("--st-on-primary", inkFor(primary));
  mark(host);
};
