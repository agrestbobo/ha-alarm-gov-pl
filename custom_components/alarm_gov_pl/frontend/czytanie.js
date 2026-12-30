// Karta „Czytanie na głos”: jedno tempo i przerwa dla telefonów i głośników.
const el = (tag, props = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) if (key === "style" || key.startsWith("aria-") || key === "role") node.setAttribute(key, value); else node[key] = value;
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
};
const box = (title, ...nodes) => el("section", { className: "st-box" }, el("h3", { className: "st-bar" }, title), ...nodes.filter(Boolean));
const MUTED = "color:var(--secondary-text-color);font-size:14px", BTNS = "display:flex;flex-wrap:wrap;gap:8px", TALL = "min-height:44px;padding:8px 18px";
const number = (value) => value.toLocaleString("pl", { maximumFractionDigits: 1 });
export const lasted = (sec) => (sec < 60 ? `${Math.round(sec)} s` : `${Math.floor(Math.round(sec) / 60)} min ${Math.round(sec) % 60} s`);
const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
const MODES = [["full", "Pełna treść, słowo w słowo"], ["short", "Skrócona, do ok. 300 znaków instrukcji"], ["title", "Tytuł i obszar"], ["own", "Własna treść"]];
const FIELDS = ["{poziom}", "{tytuł}", "{obszar}", "{instrukcja}", "{do kiedy}"];

export const card = ({ call, toast, onstate = () => {} }) => {
  const root = el("div", { style: "display:grid;gap:16px" });
  let state = null, voice = "", text = "przyklad", trial = null, result = "", asked = 0;

  const send = async (data) => {
    try { state = { ...state, ...await call(data) }; return true; } catch (err) { toast(err.message || "Nie udało się"); return false; }
  };
  const stop = () => { clearInterval(trial?.timer); trial = null; };

  const slider = (name, key, min, max, step, show, ends) => {
    const value = el("b", {}, show(state[key]));
    const input = el("input", { type: "range", min, max, step, value: state[key], "aria-label": name, style: "width:100%;min-height:32px;accent-color:var(--primary-color)" });
    input.oninput = () => { value.textContent = show(Number(input.value)); state[key] = Number(input.value); total.textContent = whole(); };
    input.onchange = async () => { if (await send({ action: "set", [key]: Number(input.value) })) toast("Zapisane"); draw(); };
    return el("div", { style: "margin-top:12px" }, el("div", { style: "display:flex;justify-content:space-between;gap:12px" }, el("span", {}, name), value), input,
      ends && el("div", { style: `display:flex;justify-content:space-between;${MUTED}` }, el("span", {}, "wolniej"), el("span", {}, "szybciej")));
  };
  const whole = () => (state.preview ? lasted(12 + state.preview.length / state.speed + 1 + state.pause) : "…");
  const shown = el("div", { style: "white-space:pre-line;max-height:200px;overflow:auto;padding:10px 12px;border-radius:8px;background:var(--secondary-background-color)" });
  // Podgląd liczy serwer, dokładnie tak jak przy prawdziwym ostrzeżeniu
  const preview = async () => {
    const mine = ++asked;
    try {
      const { preview: found } = await call({ action: "preview", identifier: text, mode: state.mode, own: state.own });
      if (mine !== asked) return;
      state.preview = found;
      shown.textContent = found;
    } catch (err) { if (mine === asked) shown.textContent = `Nie udało się wczytać podglądu: ${err.message}`; }
    total.textContent = whole();
  };
  const save = async (change, redraw = true) => { Object.assign(state, change); if (await send({ action: "set", ...change })) toast("Zapisane"); if (redraw) draw(); preview(); };
  const own = () => {
    const field = el("textarea", { value: state.own, rows: 3, maxLength: 500, placeholder: "Uwaga domownicy! {tytuł}. {obszar}. Zejdźcie do piwnicy.", "aria-label": "Własna treść", style: "width:100%;box-sizing:border-box;font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px 12px" });
    let wait;
    field.oninput = () => { state.own = field.value; clearTimeout(wait); wait = setTimeout(preview, 500); };
    field.onchange = () => { clearTimeout(wait); save({ own: field.value }, false); };
    const chips = FIELDS.map((name) => el("button", { className: "b", type: "button", style: "min-height:40px;padding:6px 12px", onmousedown: (ev) => ev.preventDefault(), onclick: () => {
      field.setRangeText(name, field.selectionStart, field.selectionEnd, "end");
      field.focus();
      save({ own: field.value }, false);
    } }, name));
    return el("div", { style: "display:grid;gap:8px;margin-top:12px" }, field, el("div", { style: BTNS }, ...chips), el("div", { style: MUTED }, "Dotknij, żeby wstawić. Puste pole = pełna treść."));
  };
  let total = el("b");

  const pick = (name, value, options, change) => {
    const select = el("select", { style: "width:100%;min-height:44px", disabled: !!trial, "aria-label": name }, ...options.map(([id, label]) => el("option", { value: id, selected: id === value }, label)));
    select.onchange = () => change(select.value);
    return el("label", { style: "display:grid;gap:4px;margin-top:12px" }, el("span", { style: MUTED }, name), select);
  };

  const start = async (times) => {
    result = "";
    trial = { waiting: true };
    draw();
    if (!await send({ action: "try", voice, identifier: text, times })) { stop(); draw(); return; }
    const from = Date.now(), end = state.seconds;
    const time = el("div", { style: "font-size:40px;text-align:center;font-variant-numeric:tabular-nums" }, "0:00");
    trial = { from, time, measure: times === 1, timer: setInterval(() => {
      const now = (Date.now() - from) / 1000;
      time.textContent = clock(now);
      if (!root.isConnected || now > (times === 1 ? 600 : end)) { stop(); if (root.isConnected) draw(); }
    }, 250) };
    draw();
  };
  const finish = async () => {
    const seconds = (Date.now() - trial.from) / 1000, before = state.characters;
    stop();
    if (await send({ action: "measure", voice, characters: before, seconds })) result = `Zmierzone: ${number(before / seconds)} znaków na sekundę. Ustawione z zapasem: ${number(state.speed)}.`;
    draw();
  };
  const cancel = async () => { stop(); draw(); await send({ action: "stop" }); };

  const running = () => (trial.waiting ? [el("p", { style: MUTED }, "Wysyłam…")] : [trial.time,
    el("div", { style: `text-align:center;${MUTED}` }, trial.measure ? "Dotknij, gdy głos skończy" : "Posłuchaj, czy drugie czytanie zaczyna się po przerwie"),
    el("div", { style: `${BTNS};justify-content:center;margin-top:12px` }, trial.measure && el("button", { className: "b", type: "button", style: `${TALL};background:var(--primary-color);color:var(--st-on-primary,var(--text-primary-color))`, onclick: finish }, "Skończył"),
      el("button", { className: "b", type: "button", style: TALL, onclick: cancel }, "Przerwij"))]);

  const draw = () => {
    const modes = { full: "pełna treść", short: "skrócona treść", title: "tytuł i obszar", own: "własna treść" };
    const done = Object.keys(state.measured).length > 0;
    onstate(state.voices.length ? `${modes[state.mode]}, przerwa ${number(state.pause)} s${done ? "" : ", tempo niezmierzone"}` : "nikt nie czyta na głos", done ? "ok" : "");
    if (!state.voices.some(({ id }) => id === voice)) voice = state.voices[0]?.id || "";
    if (text !== "przyklad" && !state.texts.some((row) => row.identifier === text)) text = "przyklad";
    total = el("b", {}, whole());
    // Pomiar wybranego urządzenia, a obok ten, od którego zależy wspólne tempo
    const known = state.voices.filter(({ id }) => state.measured[id]).sort((a, b) => state.measured[a.id] - state.measured[b.id]);
    const mine = state.measured[voice], first = known[0];
    const measured = `${mine ? `Zmierzone: ${number(mine)} znaków na sekundę.` : "Jeszcze niezmierzone. Kliknij „Zmierz tempo”, a powtórki dopasują się do tego głosu."}${first && first.id !== voice ? ` Wspólne tempo wyznacza najwolniejszy: ${first.name}, ${number(state.measured[first.id])}.` : mine && known.length > 1 ? " To najwolniejszy głos, więc wyznacza wspólne tempo." : ""}`;
    const texts = [...state.texts.map((row) => [row.identifier, `${row.priority} ${new Date(row.sent).toLocaleString("pl", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })} ${row.headline}${row.area ? `, ${row.area.split(" (")[0].slice(0, 60)}` : ""}`]), ["przyklad", "Tekst przykładowy"]];
    root.replaceChildren(...[box("Czytanie na głos",
      el("div", { style: MUTED }, "Jedno ustawienie dla telefonów i głośników. Każdy głos czyta trochę szybciej lub wolniej, więc zmierz swój, a powtórki nie będą się nakładać. Liczy się najwolniejszy."),
      pick("Co czytać", state.mode, MODES, (mode) => save({ mode })),
      state.mode === "own" && own(),
      pick("Na przykładzie", text, texts, (value) => { text = value; preview(); }),
      el("div", { style: `${MUTED};margin:12px 0 4px` }, "Tak zabrzmi:"), shown,
      el("div", { style: `${MUTED};margin-top:4px` }, "Na początku zawsze jest „Próba”, „Ćwiczenie” albo „Zmiana ostrzeżenia”, jeśli tak jest. Na ekranie zawsze widać pełną treść."),
      slider("Tempo czytania", "speed", 5, 20, 0.1, (value) => `${number(value)} znaków na sekundę`, true),
      slider("Przerwa po czytaniu", "pause", 1, 15, 1, (value) => `${number(value)} s`),
      el("div", { style: "display:flex;justify-content:space-between;gap:12px;margin-top:12px;padding-top:12px;border-top:1px solid var(--divider-color)" }, el("span", { style: MUTED }, "Jeden raz: sygnał, treść i przerwa"), total)),
      ...(state.voices.length ? [
        box("Pomiar i odsłuch",
        pick("Kto czyta", voice, state.voices.map(({ id, name }) => [id, name]), (value) => { voice = value; result = ""; draw(); }),
        el("div", { style: "margin-top:8px" }, measured),
        el("div", { style: `${MUTED};margin:8px 0 12px` }, "Bez syreny i świateł. Zaczyna się od słów „Próba. Nie ma zagrożenia.” Pomiar czyta zawsze pełną treść. Telefon czyta z głośnością multimediów, głośniki z obecną."),
        ...(trial ? running() : [el("div", { style: BTNS }, el("button", { className: "b", type: "button", style: TALL, onclick: () => start(1) }, "Zmierz tempo"), el("button", { className: "b", type: "button", style: TALL, onclick: () => start(2) }, "Posłuchaj 2 razy z przerwą"))]),
        result && el("div", { role: "status" }, result)),
      ] : [el("p", { style: MUTED }, "Nie widzę telefonu z Androidem ani głośników z czytaniem w alarmie w domu.")])].filter(Boolean));
  };
  call({}).then((found) => { state = found; draw(); preview(); }, (err) => root.replaceChildren(box("Czytanie na głos", el("p", { style: MUTED }, `Nie udało się wczytać: ${err.message}`))));
  return root;
};
