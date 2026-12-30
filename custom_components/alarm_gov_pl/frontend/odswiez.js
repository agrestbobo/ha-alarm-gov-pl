// Po aktualizacji integracji otwarta strona działa dalej na starym kodzie. Pokaż pasek z przyciskiem „Odśwież”.
// Strona nigdy nie odświeża się sama: ten skrypt działa też na dashboardach, które nie mają z nami nic wspólnego.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski” i „Mesh Radio Chat + Bot”.
(() => {
  const address = new URL(import.meta.url), mine = address.searchParams.get("v");
  const domain = /alarm_gov_pl|mesh_radio_chat/.exec(address.pathname)?.[0];
  let turn = 0;

  const home = () => document.querySelector("home-assistant");
  const polish = () => (home()?.hass?.language || navigator.language || "").startsWith("pl");
  // Home Assistant trzyma swoją stronę startową w przeglądarce, a w niej są stare numery wersji
  const refresh = async () => {
    try { await caches.delete("navigation-cache"); } catch (err) { /* bez pamięci podręcznej */ }
    location.reload();
  };
  window.swiezaStrona ||= refresh;
  // Obie integracje mają jeden pasek. Lista jest wspólna dla całej strony
  const news = (window.noweWersje ||= new Map());

  const banner = () => {
    const pl = polish(), names = { alarm_gov_pl: "Ostrzeżenia dla Polski", mesh_radio_chat: "Mesh Radio Chat" };
    document.getElementById("nowa-wersja")?.remove(); // plansza alarmowa jest i tak nad paskiem
    const box = Object.assign(document.createElement("div"), { id: "nowa-wersja" }), text = document.createElement("div"), title = document.createElement("b");
    box.setAttribute("role", "status");
    box.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:9999;display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;box-sizing:border-box;width:max-content;max-width:calc(100vw - 24px);padding:12px 12px 12px 18px;border-radius:12px;font:15px/1.4 Roboto,sans-serif;background:#263238;color:#fff;box-shadow:0 4px 16px rgba(0,0,0,.4)";
    text.style.cssText = "flex:1 1 240px";
    title.textContent = pl ? "Jest nowa wersja" : "A new version is ready";
    text.append(title, ...[...news].map(([id, { now, own }]) => Object.assign(document.createElement("div"), { textContent: `${names[id]} ${now}, ${pl ? "ta strona działa na" : "this page runs"} ${own}` })));
    const button = (label, run, main) => {
      const made = Object.assign(document.createElement("button"), { type: "button", textContent: label, onclick: run });
      made.style.cssText = `flex:none;min-height:44px;padding:0 18px;border-radius:8px;font:inherit;font-weight:500;cursor:pointer;${main ? "border:0;background:#fff;color:#263238" : "border:1px solid #78909c;background:none;color:#fff"}`;
      return made;
    };
    box.append(text, button(pl ? "Odśwież" : "Refresh", refresh, true), button(pl ? "Później" : "Later", () => box.remove()));
    document.body.append(box);
  };

  // Integracje wstają później niż połączenie, a niepełna strona byłaby bez części kart
  const check = async (conn, now, left = 100) => {
    if (now !== turn) return;
    try {
      const { state } = await conn.sendMessagePromise({ type: "get_config" });
      if (state === "RUNNING") {
        const { version } = await conn.sendMessagePromise({ type: `${domain}/version` });
        if (version !== mine && now === turn && news.get(domain)?.now !== version) { news.set(domain, { now: version, own: mine }); banner(); }
        return;
      }
    } catch (err) { /* jeszcze nie działa */ }
    if (left) setTimeout(() => check(conn, now, left - 1), 3000);
  };

  const start = async () => {
    for (let i = 0; i < 120 && !window.hassConnection; i++) await new Promise((next) => setTimeout(next, 500));
    if (!window.hassConnection || !mine || !domain) return;
    const { conn } = await window.hassConnection;
    conn.addEventListener("ready", () => check(conn, ++turn));
    check(conn, turn);
  };
  start().catch(() => {});
})();
