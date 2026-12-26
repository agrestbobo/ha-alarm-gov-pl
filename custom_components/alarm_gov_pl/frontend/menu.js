// Liczba ostrzeżeń z „Mojej okolicy” przy nazwie „Alerty” w menu bocznym, w kolorze najwyższego poziomu.
// Home Assistant nie ma na to miejsca dla integracji, więc używamy jego stylu z „Powiadomień”.
// Gdy menu się zmieni, liczba zniknie i nic więcej.
const PANEL = "alarm-gov-pl";
const LEVELS = ["P1", "P2", "P3", "P4"];
const COLORS = { P1: "#e53935", P2: "#fb8c00", P3: "#fbc02d", P4: "#1e88e5" };
const rank = (level) => LEVELS.indexOf(level) + 1 || 1; // nieznany poziom traktuj jak pilny

// Trwające ostrzeżenia z wybranych obszarów, każde raz, bez ćwiczeń, od najpilniejszego
export function nearby(hass, areas) {
  const devices = {}, found = new Map();
  for (const entity of Object.values(hass.entities)) {
    if (entity.platform !== "alarm_gov_pl" || !entity.device_id) continue;
    const attributes = hass.states[entity.entity_id]?.attributes || {}, area = (devices[entity.device_id] ??= {});
    if (attributes.alerts) area.alerts = attributes.alerts;
    if (attributes.teryt) area.teryt = attributes.teryt;
  }
  for (const area of Object.values(devices)) {
    if (areas.includes(area.teryt)) for (const alert of area.alerts || []) if (!alert.exercise) found.set(alert.identifier, alert);
  }
  return [...found.values()].sort((a, b) => rank(a.priority) - rank(b.priority));
}

export function badge(hass, me, colors = COLORS) {
  const alerts = me?.badge ? nearby(hass, me.areas).filter((alert) => rank(alert.priority) <= rank(me.level)) : [];
  if (!alerts.length) return null;
  const color = colors[LEVELS[rank(alerts[0].priority) - 1]];
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  return { text: alerts.length > 99 ? "99+" : String(alerts.length), color, ink: r * 299 + g * 587 + b * 114 > 150000 ? "#000" : "#fff" };
}

let me, colors, watched, draw = () => {};
const home = () => document.querySelector("home-assistant");
const put = (item, slot, shown) => {
  let mark = item.querySelector(`:scope > .badge.agp[slot=${slot}]`);
  if (!shown) { mark?.remove(); return; }
  if (!mark) {
    mark = Object.assign(document.createElement("span"), { className: "badge agp", slot });
    if (slot === "start") mark.style.cssText = "position:absolute;top:4px;left:26px;font-size:.65em;line-height:2;padding:0 4px;border-radius:8px";
    else mark.setAttribute("aria-hidden", "true");
    item.append(mark);
  }
  if (mark.textContent !== shown.text) mark.textContent = shown.text;
  if (mark.dataset.color !== shown.color) Object.assign(mark.style, { backgroundColor: shown.color, color: shown.ink }), (mark.dataset.color = shown.color);
};
const load = async () => {
  const { hass } = home();
  me = await hass.callWS({ type: "alarm_gov_pl/mine" });
  colors = { ...COLORS, ...await hass.callWS({ type: "alarm_gov_pl/colors" }) };
  draw();
};
const begin = async () => {
  if (!home()?.hass?.panels?.[PANEL]) { setTimeout(begin, 3000); return; }
  const watcher = new MutationObserver(() => draw());
  draw = () => {
    const root = home()?.shadowRoot?.querySelector("home-assistant-main")?.shadowRoot?.querySelector("ha-sidebar")?.shadowRoot;
    if (!root || !me) return;
    if (watched !== root) { watcher.disconnect(); watcher.observe(root, { childList: true, subtree: true, attributeFilter: ["id", "href", "data-panel"] }); watched = root; }
    const item = root.querySelector(`#sidebar-panel-${PANEL}, [data-panel="${PANEL}"], a[href="/${PANEL}"]`);
    // Podczas startu Home Assistant potrafi oddać naszą pozycję innemu widokowi, razem z liczbą
    for (const mark of root.querySelectorAll(".badge.agp")) if (mark.parentElement !== item) mark.remove();
    if (!item) return;
    const shown = badge(home().hass, me, colors);
    put(item, "start", shown);
    put(item, "end", shown);
  };
  const again = () => load().catch(() => {});
  for (const name of ["alarm-gov-pl-moje", "alarm-gov-pl-kolory"]) window.addEventListener(name, again);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) again(); });
  setInterval(() => (me ? draw() : again()), 5000);
  await again();
};
if (typeof document !== "undefined") begin();
