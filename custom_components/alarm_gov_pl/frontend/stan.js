// Karta „Stan integracji” dla administratora. Dane liczą się dopiero, gdy karta jest na ekranie.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski”, „Mesh Radio Chat + Bot” i „Strażnik sieci dla UniFi”.
export const TEXTS = {
  title: ["Stan integracji", "Integration status"], help: ["Ile miejsca i pracy zajmuje. Dla ciekawych i do zgłoszeń na GitHubie.", "How much space and work it takes. For the curious and for GitHub reports."],
  version: ["Wersja", "Version"], downloads: ["Pobrania tej wersji", "Downloads of this version"], files: ["Pliki integracji", "Integration files"], data: ["Zapisane dane", "Saved data"], work: ["Praca procesora", "Processor work"], boot: ["Uruchamianie", "Start"],
  within: ["w ciągu", "within"], core: ["jednego rdzenia", "of one core"], none: ["brak", "none"], never: ["jeszcze nie", "not yet"], unknown: ["pojawi się po restarcie Home Assistanta", "appears after a Home Assistant restart"],
  copy: ["Kopiuj", "Copy"], copied: ["Skopiowane", "Copied"], select: ["Zaznacz i skopiuj ręcznie", "Select and copy by hand"], again: ["Odśwież dane", "Refresh data"], loading: ["Liczę…", "Counting…"], failed: ["Nie udało się wczytać danych.", "The data could not be loaded."],
  copyHelp: ["Kopia nie zawiera nazw, treści wiadomości ani położeń.", "The copy has no names, message texts or positions."],
};

export const say = (pl) => (key) => TEXTS[key][pl ? 0 : 1];
export const tools = (pl) => {
  const language = pl ? "pl" : "en", word = say(pl);
  const number = (value, digits = 0) => value.toLocaleString(language, { maximumFractionDigits: digits });
  const unit = (n, one, few, many) => (n === 1 ? one : !pl || (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14)) ? few : many);
  return {
    number,
    size: (bytes) => (bytes < 1e6 ? `${number(Math.max(bytes ? 1 : 0, bytes / 1000))} kB` : `${number(bytes / 1e6, 1)} MB`),
    seconds: (value) => `${number(value, value < 10 ? 1 : 0)} s`,
    span: (value) => (value < 5400 ? `${number(Math.max(1, value / 60))} min` : value < 172800 ? `${number(value / 3600)} ${pl ? "godz." : "h"}` : `${number(value / 86400)} ${pl ? "dni" : "days"}`),
    at: (sec) => (sec ? new Date(sec * 1000).toLocaleString(language, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : word("never")),
    unit,
  };
};

// Wiersze wspólne dla obu integracji
export const common = (state, pl) => {
  const word = say(pl), { size, seconds, span, number } = tools(pl), share = (state.work / Math.max(1, state.uptime)) * 100;
  return [
    [word("version"), `${state.version}, Home Assistant ${state.ha}`],
    // Tylko gdy GitHub odpowiedział. To pobrania, a nie instalacje
    ...(typeof state.downloads === "number" ? [[word("downloads"), number(state.downloads)]] : []),
    [word("files"), size(state.files)],
    [word("data"), size(state.data)],
    [word("work"), `${seconds(state.work)} ${word("within")} ${span(state.uptime)} (${share < 0.01 ? `${pl ? "poniżej" : "below"} ${number(0.01, 2)}` : number(share, 2)}% ${word("core")})`],
    [word("boot"), state.boot === null ? word("unknown") : seconds(state.boot)],
  ];
};

// load = pobierz stan, extra = własne wiersze integracji: [nazwa, wartość]
export const card = ({ load, extra, pl, ha }) => {
  const word = say(pl);
  const el = (tag, props = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) if (key === "style") node.style.cssText = value; else node[key] = value;
    node.append(...children);
    return node;
  };
  const muted = "color:var(--secondary-text-color);font-size:14px";
  const body = el("div", { style: "display:grid;gap:12px;margin-top:12px;min-height:1px" });
  const fill = async () => {
    body.replaceChildren(el("div", { style: muted }, word("loading")));
    let rows;
    try {
      const state = { ha, ...await load() };
      rows = [...common(state, pl), ...extra(state)];
    } catch (err) { body.replaceChildren(el("div", { style: muted }, word("failed"))); return; }
    const list = el("dl", { style: "display:grid;gap:0;margin:0" }, ...rows.map(([name, value]) => el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 16px;padding:8px 0;border-top:1px solid var(--divider-color)" },
      el("dt", { style: muted }, name), el("dd", { style: "margin:0;font-variant-numeric:tabular-nums;overflow-wrap:anywhere" }, String(value)))));
    const copy = el("button", { className: "b", type: "button", style: "min-height:44px;padding:8px 18px", onclick: async () => {
      const text = rows.map(([name, value]) => `- ${name}: ${value}`).join("\n");
      try {
        await navigator.clipboard.writeText(text);
        copy.textContent = `${word("copied")} ✓`;
      } catch (err) { // aplikacja albo strona bez https
        const field = el("textarea", { readOnly: true, value: text, rows: rows.length, style: "width:100%;box-sizing:border-box;font:13px/1.4 monospace;background:var(--secondary-background-color);color:inherit;border:1px solid var(--divider-color);border-radius:8px;padding:8px" });
        body.append(el("div", { style: muted }, word("select")), field);
        field.select();
      }
    } }, word("copy"));
    const again = el("button", { className: "b", type: "button", style: "min-height:44px;padding:8px 18px", onclick: fill }, word("again"));
    body.replaceChildren(list, el("div", { style: "display:flex;flex-wrap:wrap;gap:8px" }, copy, again), el("div", { style: muted }, word("copyHelp")));
  };
  // Ukryty dział nie jest na ekranie, więc niczego nie liczy, dopóki ktoś go nie otworzy
  const watch = new IntersectionObserver((seen) => { if (seen.some((item) => item.isIntersecting)) { watch.disconnect(); fill(); } });
  watch.observe(body);
  return el("section", { className: "card" }, el("h2", { style: "margin:0;font-size:20px;font-weight:700" }, word("title")), el("div", { style: `${muted};margin-top:4px` }, word("help")), body);
};
