// Karta „Czas czytania na głos”: jedno tempo i przerwa dla telefonów i głośników.
const el = (tag, props = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) if (key === "style" || key.startsWith("aria-") || key === "role") node.setAttribute(key, value); else node[key] = value;
  node.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return node;
};
const MUTED = "color:var(--secondary-text-color);font-size:14px", BTNS = "display:flex;flex-wrap:wrap;gap:8px", TALL = "min-height:44px;padding:8px 18px";
const number = (value) => value.toLocaleString("pl", { maximumFractionDigits: 1 });
export const lasted = (sec) => (sec < 60 ? `${Math.round(sec)} s` : `${Math.floor(Math.round(sec) / 60)} min ${Math.round(sec) % 60} s`);
const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
const LONG = 620; // tyle znaków miał razem najdłuższy komunikat P1 z grudnia 2026

export const card = ({ call, toast }) => {
  const root = el("section", { className: "card" });
  let state = null, voice = "", text = "przyklad", trial = null, result = "";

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
  const whole = () => lasted(12 + LONG / state.speed + 1 + state.pause);
  let total = el("b");

  const pick = (name, value, options, change) => {
    const select = el("select", { style: "width:100%;min-height:44px", disabled: !!trial }, ...options.map(([id, label]) => el("option", { value: id, selected: id === value }, label)));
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
    el("div", { style: `${BTNS};justify-content:center;margin-top:12px` }, trial.measure && el("button", { className: "b", type: "button", style: `${TALL};background:var(--primary-color);color:var(--text-primary-color)`, onclick: finish }, "Skończył"),
      el("button", { className: "b", type: "button", style: TALL, onclick: cancel }, "Przerwij"))]);

  const draw = () => {
    const measured = state.voices.filter(({ id }) => state.measured[id]).map(({ id, name }) => `${name}: ${number(state.measured[id])}`).join(", ");
    if (!state.voices.some(({ id }) => id === voice)) voice = state.voices[0]?.id || "";
    if (text !== "przyklad" && !state.texts.some((row) => row.identifier === text)) text = "przyklad";
    total = el("b", {}, whole());
    const texts = [...state.texts.map((row) => [row.identifier, `${row.priority} ${new Date(row.sent).toLocaleString("pl", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })} ${row.headline}`]), ["przyklad", "Tekst przykładowy"]];
    root.replaceChildren(el("h2", {}, "Czas czytania na głos"),
      el("div", { style: MUTED }, "Każdy głos czyta trochę szybciej lub wolniej. Zmierz swój, a powtórki nie będą się nakładać. Tempo jest jedno dla telefonów i głośników, liczy się najwolniejszy."),
      slider("Tempo czytania", "speed", 5, 20, 0.5, (value) => `${number(value)} znaków na sekundę`, true),
      slider("Przerwa po czytaniu", "pause", 1, 15, 1, (value) => `${number(value)} s`),
      el("div", { style: "display:flex;justify-content:space-between;gap:12px;margin-top:12px;padding-top:12px;border-top:1px solid var(--divider-color)" }, el("span", { style: MUTED }, "Długi alarm P1, sygnał i cała treść"), total),
      measured && el("div", { style: `${MUTED};margin-top:4px` }, `Zmierzone, znaków na sekundę: ${measured}`),
      ...(state.voices.length ? [
        pick("Kto czyta", voice, state.voices.map(({ id, name }) => [id, name]), (value) => { voice = value; }),
        pick("Co czyta", text, texts, (value) => { text = value; }),
        el("div", { style: `${MUTED};margin:8px 0 12px` }, "Bez syreny i świateł. Zaczyna się od słów „Próba. Nie ma zagrożenia.” Telefon czyta z głośnością multimediów, głośniki z obecną."),
        ...(trial ? running() : [el("div", { style: BTNS }, el("button", { className: "b", type: "button", style: TALL, onclick: () => start(1) }, "Zmierz tempo"), el("button", { className: "b", type: "button", style: TALL, onclick: () => start(2) }, "Posłuchaj 2 razy z przerwą"))]),
        result && el("div", { role: "status", style: "margin-top:12px" }, result),
      ] : [el("p", { style: MUTED }, "Nie widzę telefonu z Androidem ani głośników z czytaniem w alarmie w domu.")]));
  };
  call({}).then((found) => { state = found; draw(); }, (err) => root.replaceChildren(el("h2", {}, "Czas czytania na głos"), el("p", { style: MUTED }, `Nie udało się wczytać: ${err.message}`)));
  return root;
};
