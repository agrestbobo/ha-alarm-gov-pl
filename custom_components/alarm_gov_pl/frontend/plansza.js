// Plansza na cały ekran. Działa na każdej stronie Home Assistanta, na kontach wybranych w widoku Alerty.
(() => {
  if (window.alarmGovPlPlansza) return;
  window.alarmGovPlPlansza = true;
  const NAMES = { P1: "ALARM", P2: "OSTRZEŻENIE", P3: "UWAGA", P4: "INFORMACJA" };
  let conn, host, current, hidden, user;

  const el = (tag, style, text) => {
    const node = document.createElement(tag);
    node.style.cssText = style;
    if (text) node.textContent = text;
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

  const close = () => { host?.remove(); host = null; };

  const button = (text, ink, back, action) => {
    const node = el("button", `font-family:inherit;font-weight:700;line-height:1.2;font-size:clamp(20px,4vmin,38px);padding:.7em 1.4em;border-radius:14px;border:3px solid ${ink};background:${back};cursor:pointer`, text);
    node.style.color = back === "transparent" ? ink : ink === "#ffffff" ? "#000000" : "#ffffff";
    node.addEventListener("click", action);
    return node;
  };

  const show = (board) => {
    close();
    const ink = board.ink;
    host = el("div", `position:fixed;inset:0;width:100vw;height:100vh;max-width:none;max-height:none;margin:0;border:0;box-sizing:border-box;z-index:2147483647;display:flex;flex-direction:column;gap:2.2vmin;padding:max(4vmin,env(safe-area-inset-top)) 5vmin max(4vmin,env(safe-area-inset-bottom));background:${board.color};color:${ink};font-family:Roboto,system-ui,sans-serif;overflow:hidden`);
    host.setAttribute("role", "alertdialog");
    host.setAttribute("aria-label", board.headline || "Ostrzeżenie");
    if (board.test || board.exercise) {
      host.append(el("div", `align-self:flex-start;border:3px solid ${ink};border-radius:10px;padding:.2em .7em;font-weight:700;font-size:clamp(18px,4vmin,40px)`, board.test ? "TO JEST PRÓBA" : "ĆWICZENIE"));
    }
    host.append(
      el("div", "font-weight:800;line-height:1.05;font-size:clamp(34px,10vmin,110px)", `${board.priority || ""} ${NAMES[board.priority] || "ALARM"}`.trim()),
      el("div", "font-weight:700;line-height:1.15;font-size:clamp(24px,6vmin,64px)", (board.headline || "").replace(/^TEST: /, "")));
    const text = el("div", "flex:1 1 0;min-height:0;overflow:auto;white-space:pre-line;line-height:1.35;font-size:clamp(18px,3.4vmin,36px)");
    text.append(el("div", "font-weight:600", board.area || ""));
    if (board.instruction) text.append(el("div", "margin-top:.7em", board.instruction));
    text.append(el("div", "margin-top:.7em;font-size:.75em", [
      `Obowiązuje ${until(board)}`,
      board.sender ? `Nadawca: ${board.sender}` : ""].filter(Boolean).join(" · ")));
    const confirm = button("Potwierdzam", ink, ink, async () => {
      confirm.disabled = true;
      confirm.textContent = "Potwierdzam…";
      try {
        await conn.sendMessagePromise({ type: "call_service", domain: "alarm_gov_pl", service: "potwierdz", service_data: { identyfikator: board.identifier, kto: user || "ekran" } });
      } catch (err) {
        confirm.disabled = false;
        confirm.textContent = "Nie udało się, spróbuj ponownie";
      }
    });
    const row = el("div", "display:flex;flex-wrap:wrap;gap:16px;flex:none");
    row.append(confirm, button("Ukryj tylko tutaj", ink, "transparent", () => { hidden = board.identifier; close(); }));
    host.append(text, row);
    document.body.append(host);
    // Nad oknami dialogowymi, które przeglądarka rysuje w osobnej warstwie
    try { host.popover = "manual"; host.showPopover(); } catch (err) { /* starsza przeglądarka */ }
  };

  const update = (message) => {
    user = message.user;
    current = message.board;
    window.alarmGovPlTrwa = !!current; // w czasie alarmu strona nie odświeża się sama
    if (!current) { hidden = null; close(); } else if (current.identifier !== hidden) show(current);
  };

  const start = async () => {
    for (let i = 0; i < 120 && !window.hassConnection; i++) await new Promise((next) => setTimeout(next, 500));
    if (!window.hassConnection) return;
    ({ conn } = await window.hassConnection);
    // Po restarcie HA strona łączy się, zanim integracja wstanie. Samo wznowienie
    // subskrypcji wtedy przepada, więc po każdym połączeniu próbujemy do skutku.
    let attempt = 0;
    const subscribe = async (mine) => {
      if (mine !== attempt) return;
      try {
        await conn.subscribeMessage(update, { type: "alarm_gov_pl/board" }, { resubscribe: false });
      } catch (err) {
        setTimeout(() => subscribe(mine), 5000);
      }
    };
    conn.addEventListener("ready", () => subscribe(++attempt));
    subscribe(attempt);
  };
  start();
})();
