// Edycja wierszy „Co na jaki kanał”. Zapisuje się w tej samej automatyzacji co dotąd, zmieniamy tylko wiersze i regiony
const LEVELS = ["P1", "P2", "P3", "P4"];
const BAD_REGION = "Region może mieć tylko litery a–z, cyfry i myślnik, do 28 znaków.";
const WITHOUT_REGION = ["public", "#public", "#emergency"];
const low = (text) => String(text ?? "").trim().toLowerCase();
const netOf = (row) => (row?.siec === "meshtastic" ? "meshtastic" : "meshcore");

export const NET_NAMES = { meshcore: "MeshCore", meshtastic: "Meshtastic" };
export const inputsOf = (config) => config?.use_blueprint?.input;
// Tak samo sprawdza schemat: kod w nawiasie na końcu albo wpisany sam
export const hasCode = (area) => /(?:\((?:PL|\d{2}|\d{4}|\d{6,7})\)|^(?:PL|\d{2}|\d{4}|\d{6,7}))$/.test(String(area).trim());
// Ten sam stan przed otwarciem i przed zapisem znaczy, że nikt niczego w tym czasie nie zmienił
export const markOf = (config) => JSON.stringify([inputsOf(config)?.pary ?? [], inputsOf(config)?.regiony ?? [], inputsOf(config)?.zrodlo ?? ""]);
export const regionOf = (config, channel) => (inputsOf(config)?.regiony || []).find((item) => low(item.kanal) === low(channel))?.region || "";

// Czego brakuje w wierszu. Pusty napis = można zapisać
export const problemOf = (row, rows, at) => {
  if (!row.obszar) return "Wybierz obszar.";
  if (!hasCode(row.obszar)) return "W obszarze brakuje kodu. Wybierz go z listy albo wpisz sam kod TERYT, np. 3010032.";
  if (!row.kanal) return "Wybierz kanał.";
  if (!row.poziomy.length) return "Wybierz choć jeden poziom.";
  const code = (area) => /(PL|\d{2,7})\)?\s*$/.exec(area)?.[1];
  const same = rows.some((item, index) => index !== at && netOf(item) === netOf(row) && low(item.kanal) === low(row.kanal) && code(item.obszar) === code(row.obszar));
  return same ? "Ten obszar ma już wiersz z tym kanałem. Zmień tamten." : "";
};

// Nowa treść automatyzacji. row = null usuwa wiersz, at = null dopisuje nowy, region = null zostawia regiony
export const changed = (config, at, row, region = null) => {
  const input = { ...inputsOf(config) }, rows = [...(input.pary || [])];
  if (at === null) rows.push(row);
  else if (row) {
    const { powiat, wojewodztwo, kraj, czesc, ...rest } = rows[at]; // przełączniki zależą od obszaru, więc nowe zastępują stare
    rows[at] = { ...rest, ...row };
  }
  else rows.splice(at, 1);
  input.pary = rows;
  if (row && region !== null && netOf(row) === "meshcore") {
    const rest = (input.regiony || []).filter((item) => low(item.kanal) !== low(row.kanal));
    const wanted = region.trim().replace(/^#/, "").toLowerCase();
    if (wanted !== low(regionOf(config, row.kanal))) input.regiony = wanted ? [...rest, { kanal: row.kanal, region: wanted }] : rest;
  }
  // Automatyzacja bez wierszy zaczyna od nowych zasad
  if (input.zrodlo && !(inputsOf(config).pary || []).length) input.zrodlo = "";
  return { ...config, use_blueprint: { ...config.use_blueprint, input } };
};

const CSS = `.kedit{display:grid;gap:14px;padding:14px;margin:8px 0;border:2px solid var(--primary-color);border-radius:12px}.kedit .yes{display:flex;align-items:center;gap:12px;min-height:40px}.kedit .yes>span{flex:1;min-width:0}.kedit .tip{border-left:3px solid var(--info-color,#2196f3);padding-left:10px}
.kedit label,.kedit .f{display:grid;gap:5px;min-width:0}.kedit select,.kedit input[type=text]{width:100%;max-width:none;box-sizing:border-box;min-height:44px;font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--divider-color);background:var(--secondary-background-color);color:var(--primary-text-color)}
.kedit .four{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}.kedit .four .b[aria-pressed=true]{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff));font-weight:600}
.kedit .how{display:flex;align-items:flex-start;gap:10px;min-height:32px}.kedit .how input[type=radio]{width:20px;height:20px;margin:1px 0 0;flex:none;accent-color:var(--primary-color)}.kedit .how>span{flex:1;min-width:0}.kedit .how.off{opacity:.6}
.kedit .end{display:flex;flex-wrap:wrap;gap:8px}.kedit .end .drop{margin-left:auto}.kedit .b{min-height:44px;padding:8px 14px}@media(max-width:599px){.kedit .end .b{flex:1}.kedit .end .drop{order:3;flex-basis:100%;margin:0}}.kedit .save{background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color,#fff));font-weight:600}.kedit .why:empty{display:none}.kedit .why{color:var(--error-color,#e53935)}`;

// Obszary w grupach, bo samych powiatów jest 314
const grouped = (areas) => {
  const codeOf = (name) => /\((PL|\d+)\)$/.exec(name)?.[1] || "", groups = new Map();
  const land = Object.fromEntries(areas.filter((name) => codeOf(name).length === 2 && codeOf(name) !== "PL").map((name) => [codeOf(name), name.replace(/^województwo | \(\d+\)$/g, "")]));
  for (const name of areas) {
    const code = codeOf(name), title = code === "PL" ? "Kraj" : code.length === 2 ? "Województwa" : land[code.slice(0, 2)] || "Inne";
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(name);
  }
  return groups;
};

// places i switches tylko przy nowych zasadach: [{ teryt, name }] z integracji i przełączniki jednostek nadrzędnych
// { el, config, at, channels: [{ net, name, open }], areas: [nazwa], regions: [{ value, label }], save(config), close() }
export function editor({ el, config, at, channels, areas, regions, save, close, others = null, places = null, switches = null, start = null, addArea = null }) {
  const rows = inputsOf(config)?.pary || [], old = at === null ? {} : rows[at];
  const row = { obszar: old.obszar || "", siec: netOf(old), kanal: old.kanal || "", poziomy: LEVELS.filter((level) => (old.poziomy || ["P1"]).includes(level)), wysylanie: old.wysylanie || "pytaj", minuty: Number(old.minuty) || 2 };
  const codeOf = (name) => /(PL|\d{2,7})\)?\s*$/.exec(name || "")?.[1] || "";
  if (places) for (const name of ["powiat", "wojewodztwo", "kraj", "czesc"]) if (name in old) row[name] = old[name];
  const key = ({ siec, kanal }) => `${siec}|${low(kanal)}`, known = channels.map((item) => ({ ...item, key: key({ siec: item.net, kanal: item.name }) }));
  let region = regionOf(config, row.kanal), sure = false;
  const why = el("div", { className: "why", role: "alert" });
  // Każda zmiana kasuje powód odmowy, bo mógł przestać być prawdziwy
  const fresh = () => { why.textContent = ""; };

  const own = el("input", { type: "text", ariaLabel: "Kod obszaru", placeholder: "kod TERYT, np. 3010032", hidden: true, oninput: () => { row.obszar = own.value.trim(); fresh(); } });
  // Przy nowych zasadach tylko obszary dodane w integracji
  const mine = (places || []).map((place) => ({ ...place, value: `${place.name} (${place.teryt})` }));
  const now = mine.find((item) => item.teryt === codeOf(row.obszar)), above = el("div", { className: "f" });
  const drawAbove = () => {
    const place = places && mine.find((item) => item.value === area.value);
    above.replaceChildren(...(place ? switches(row, place, (name, value) => { row[name] = value; fresh(); }) : []));
    above.hidden = !above.childNodes.length;
  };
  const area = places ? el("select", { ariaLabel: "Obszar", onchange: () => {
    if (area.value === "+") { area.value = now && row.obszar ? now.value : row.obszar; addArea(); return; }
    const place = mine.find((item) => item.value === area.value);
    for (const name of ["powiat", "wojewodztwo", "kraj", "czesc"]) delete row[name];
    row.obszar = place?.value || ""; if (place) Object.assign(row, start(place));
    fresh(); drawAbove();
  } },
    el("option", { value: "" }, "wybierz"), ...mine.map((item) => el("option", { value: item.value }, item.name)),
    row.obszar && !now ? el("option", { value: row.obszar }, `${row.obszar}, nie ma go w integracji`) : null,
    el("option", { value: "+" }, "inny, dodam go w integracji…")) : el("select", { ariaLabel: "Obszar", onchange: () => { own.hidden = area.value !== "?"; row.obszar = own.hidden ? area.value : own.value.trim(); fresh(); } },
    el("option", { value: "" }, "wybierz"),
    ...[...grouped(areas)].map(([label, names]) => el("optgroup", { label }, ...names.map((name) => el("option", { value: name }, name.replace(/ \((PL|\d+)\)$/, ""))))),
    row.obszar && !areas.includes(row.obszar) ? el("option", { value: row.obszar }, row.obszar) : null,
    el("option", { value: "?" }, "gmina, wpiszę kod…"));
  area.value = now ? now.value : row.obszar;
  drawAbove();

  const channel = el("select", { ariaLabel: "Kanał", onchange: () => {
    const found = known.find((item) => item.key === channel.value);
    if (found) Object.assign(row, { siec: found.net, kanal: found.name });
    region = regionOf(config, row.kanal); fresh(); draw();
  } },
    row.kanal ? null : el("option", { value: "" }, "wybierz"),
    ...known.map((item) => el("option", { value: item.key }, known.some((other) => other.net !== item.net) ? `${item.name} · ${NET_NAMES[item.net]}` : item.name)),
    row.kanal && !known.some((item) => item.key === key(row)) ? el("option", { value: key(row) }, `${row.kanal} (węzeł go teraz nie podaje)`) : null);
  channel.value = row.kanal ? key(row) : "";

  const levels = el("div", { className: "four" }, ...LEVELS.map((level) => el("button", { className: "b", type: "button", ariaPressed: String(row.poziomy.includes(level)), onclick: (ev) => {
    row.poziomy = LEVELS.filter((item) => (item === level) !== row.poziomy.includes(item));
    ev.currentTarget.ariaPressed = String(row.poziomy.includes(level)); fresh(); draw();
  } }, level)));
  const how = el("div", { className: "f", role: "radiogroup", ariaLabel: "Wysyłanie" }), place = el("div", { className: "f" });

  const isOpen = () => known.find((item) => item.key === key(row))?.open ?? (/^(#|public$)/i.test(row.kanal) || row.siec === "meshtastic");
  const draw = () => {
    const open = isOpen(), first = row.poziomy.includes("P1");
    if ((open && row.wysylanie === "od razu") || (!first && row.wysylanie === "samo")) row.wysylanie = "pytaj";
    const after = el("span", {}, `Zapytaj, a P1 bez odpowiedzi wyślij samo po ${row.minuty} min`);
    const option = (value, name, off, ...more) => el("label", { className: `how${off ? " off" : ""}` },
      el("input", { type: "radio", name: "wysylanie", value, checked: row.wysylanie === value, disabled: Boolean(off), onchange: () => { row.wysylanie = value; fresh(); draw(); how.querySelector("input:checked")?.focus(); } }),
      el("span", {}, name, off ? el("div", { className: "muted" }, off) : null, ...more));
    how.replaceChildren(el("span", {}, "Wysyłanie"),
      option("pytaj", "Zapytaj na telefonie", ""),
      option("samo", after, first ? "" : "Tylko dla P1, a ten poziom nie jest wybrany.", row.wysylanie === "samo" ? el("input", { type: "range", min: 1, max: 30, step: 1, value: row.minuty, ariaLabel: "Po ilu minutach", oninput: (ev) => { row.minuty = Number(ev.target.value); after.textContent = `Zapytaj, a P1 bez odpowiedzi wyślij samo po ${row.minuty} min`; } }) : null),
      option("od razu", "Od razu", open ? (row.kanal ? "Tylko na kanale prywatnym, a ten może czytać każdy." : "Tylko na kanale prywatnym.") : ""));
    const none = row.siec !== "meshcore" || !row.kanal || WITHOUT_REGION.includes(low(row.kanal));
    place.hidden = none;
    if (none) return;
    const typed = el("input", { type: "text", ariaLabel: "Nazwa regionu", placeholder: "np. pl-wp", maxLength: 29, hidden: true, oninput: () => { region = typed.value; fresh(); } });
    const pick = el("select", { ariaLabel: "Region", onchange: () => { typed.hidden = pick.value !== "?"; region = typed.hidden ? pick.value : typed.value; fresh(); } },
      el("option", { value: "" }, "bez regionu, cała sieć"), ...regions.map(({ value, label }) => el("option", { value }, label)),
      region && !regions.some(({ value }) => value === region) ? el("option", { value: region }, region) : null, el("option", { value: "?" }, "inny, wpiszę…"));
    pick.value = region;
    const many = rows.filter((item, index) => index !== at && low(item.kanal) === low(row.kanal) && netOf(item) === "meshcore").length;
    place.replaceChildren(el("span", {}, "Region"), pick, typed, el("div", { className: "muted" }, `Jak daleko niesie się wiadomość.${many ? ` Wspólny dla wszystkich wierszy z ${row.kanal}.` : ""}`));
  };

  const act = async (button, next) => {
    button.disabled = true;
    try { await save(next); } catch (err) { why.textContent = err.message || "Nie udało się zapisać."; button.disabled = false; }
  };
  draw();
  return el("div", { className: "kedit" }, el("style", {}, CSS),
    others, el("div", { className: "f" }, el("span", {}, "Obszar"), area, places ? null : own), above, el("div", { className: "f" }, el("span", {}, "Kanał"), channel),
    el("div", { className: "f" }, el("span", {}, "Poziomy"), levels), how, place, why,
    el("div", { className: "end" },
      el("button", { className: "b save", type: "button", onclick: (ev) => {
        const asked = region.trim().replace(/^#/, "");
        why.textContent = problemOf(row, rows, at) || (!place.hidden && asked && !/^[a-z0-9-]{1,28}$/i.test(asked) ? BAD_REGION : "");
        if (!why.textContent) act(ev.currentTarget, changed(config, at, { ...row }, place.hidden ? null : region));
      } }, "Zapisz"),
      el("button", { className: "b", type: "button", onclick: close }, "Anuluj"),
      at === null ? null : el("button", { className: "b drop", type: "button", onclick: (ev) => {
        if (sure) { act(ev.currentTarget, changed(config, at, null)); return; }
        sure = true; ev.currentTarget.textContent = rows.length === 1 ? "Na pewno? To ostatni wiersz" : "Na pewno usunąć?";
      } }, "Usuń wiersz")));
}
