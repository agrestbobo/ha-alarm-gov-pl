// Po aktualizacji integracji odśwież stronę, bo inaczej działa dalej na starym kodzie.
// Ten sam plik jest w integracjach „Ostrzeżenia dla Polski” i „Mesh Radio Chat + Bot”.
(() => {
  const address = new URL(import.meta.url), mine = address.searchParams.get("v");
  const domain = /alarm_gov_pl|mesh_radio_chat/.exec(address.pathname)?.[0], KEY = `${domain}-odswiezone`;
  // Tu nikt nie ma niezapisanych zmian. Gdzie indziej (ustawienia, dodatki) tylko pytamy
  const CALM = ["lovelace", "home", "light", "security", "climate", "maintenance", "map", "energy", "history", "logbook"];
  const VIEWS = ["alarm-gov-pl", "mesh-radio-chat"];
  let turn = 0;

  const home = () => document.querySelector("home-assistant");
  // Home Assistant trzyma swoją stronę startową w przeglądarce, a w niej są stare numery wersji
  const refresh = async () => {
    try { await caches.delete("navigation-cache"); } catch (err) { /* bez pamięci podręcznej */ }
    location.reload();
  };
  window.swiezaStrona ||= refresh;

  const writing = () => {
    let node = document.activeElement;
    while (node?.shadowRoot?.activeElement) node = node.shadowRoot.activeElement;
    if (!node) return false;
    return node.tagName === "IFRAME" || node.isContentEditable || (/^(INPUT|TEXTAREA)$/.test(node.tagName) && !!node.value);
  };
  const busy = () => {
    const name = location.pathname.split("/")[1], panel = home()?.hass?.panels?.[name];
    return !!window.alarmGovPlTrwa || writing() || !!(history.state?.dialog && history.state.open)
      || new URLSearchParams(location.search).has("edit")
      || [...(window.meshRadioChat?.drafts?.values() || [])].some((text) => text.trim())
      || !(name === "" || VIEWS.includes(name) || CALM.includes(panel?.component_name));
  };

  const banner = () => {
    if (document.getElementById("nowa-wersja")) return;
    const pl = (home()?.hass?.language || navigator.language || "").startsWith("pl");
    const box = Object.assign(document.createElement("div"), { id: "nowa-wersja" });
    box.setAttribute("role", "status");
    box.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:9999;display:flex;align-items:center;gap:16px;box-sizing:border-box;max-width:calc(100vw - 24px);padding:10px 12px 10px 18px;border-radius:12px;font:15px/1.4 Roboto,sans-serif;background:#263238;color:#fff;box-shadow:0 4px 16px rgba(0,0,0,.4)";
    const button = Object.assign(document.createElement("button"), { type: "button", textContent: pl ? "Odśwież" : "Refresh", onclick: refresh });
    button.style.cssText = "flex:none;min-height:40px;padding:0 16px;border:0;border-radius:8px;font:inherit;font-weight:500;background:#fff;color:#263238;cursor:pointer";
    box.append(pl ? "Jest nowa wersja integracji." : "A new version of the integration is ready.", button);
    document.body.append(box);
  };

  // Najwyżej jedno samoczynne odświeżenie na wersję, żeby strona się nie zapętliła
  const first = (version) => {
    try {
      if (sessionStorage.getItem(KEY) === version) return false;
      sessionStorage.setItem(KEY, version);
      return sessionStorage.getItem(KEY) === version;
    } catch (err) { return false; }
  };
  const tried = (version) => { try { return sessionStorage.getItem(KEY) === version; } catch (err) { return true; } };

  const met = (version, now) => {
    if (now !== turn) return;
    if (!tried(version) && !busy()) { if (first(version)) { refresh(); return; } }
    banner();
    if (!tried(version)) setTimeout(() => met(version, now), 5000);
  };

  // Integracje wstają później niż połączenie, a niepełna strona byłaby bez części kart
  const check = async (conn, now, left = 100) => {
    if (now !== turn) return;
    try {
      const { state } = await conn.sendMessagePromise({ type: "get_config" });
      if (state === "RUNNING") {
        const { version } = await conn.sendMessagePromise({ type: `${domain}/version` });
        if (version !== mine) met(version, now);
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
