// Co pokazuje karta: łączenie obszarów, poziomy i brak danych.
import assert from "node:assert";
import { readFileSync } from "node:fs";

globalThis.HTMLElement = class {};
globalThis.window = {};
const defined = {};
globalThis.customElements = { get: (name) => defined[name], define: (name, type) => { defined[name] = type; } };
const code = readFileSync(new URL("../custom_components/alarm_gov_pl/frontend/karta.js", import.meta.url), "utf8");
const { readable, running, summarize, waiting } = await import(`data:text/javascript;base64,${Buffer.from(code).toString("base64")}`);

const alert = (identifier, priority) => ({ identifier, priority, sent: "2026-12-23T18:00:00Z" });
const hass = { entities: {}, devices: {}, states: {} };
const area = (id, name, teryt, alerts) => {
  hass.devices[id] = { name: `Ostrzeżenia ${name}` };
  for (const key of ["active", "connection"]) {
    hass.entities[`${id}_${key}`] = { entity_id: `${id}_${key}`, platform: "alarm_gov_pl", device_id: id, translation_key: key };
  }
  hass.states[`${id}_active`] = { attributes: alerts ? { alerts } : {} };
  hass.states[`${id}_connection`] = { attributes: { teryt } };
};
area("a", "Kraków", "1261", [alert("1", "P3")]);
area("b", "powiat krakowski", "1206", [alert("1", "P3"), alert("2", "P1"), alert("3", "NOWY")]);
area("c", "Gdynia", "2262", null);
area("pl", "cała Polska", "PL", []);
const config = { devices: [], levels: ["P1", "P2", "P3", "P4"] };
const ids = (data) => data.alerts.map((item) => item.identifier);

assert.deepStrictEqual(ids(summarize(hass, { ...config, devices: ["a", "b"] })), ["3", "2", "1"]);
assert.deepStrictEqual(ids(summarize(hass, { ...config, devices: ["a", "b"], levels: ["P1"] })), ["3", "2"]);
for (const levels of [[], undefined]) {
  assert.deepStrictEqual(ids(summarize(hass, { devices: ["a", "b"], levels })), ["3", "2", "1"]);
}
assert.deepStrictEqual(summarize(hass, config).missing, ["Gdynia"]);
assert.deepStrictEqual(summarize(hass, { ...config, devices: ["pl"] }), { areas: ["cała Polska"], missing: [], alerts: [] });
assert.deepStrictEqual(summarize(hass, { ...config, devices: ["usunięty"] }).areas, []);
hass.devices.a.name_by_user = "Dom";
assert.deepStrictEqual(summarize(hass, { ...config, devices: ["a"] }).areas, ["Dom"]);
assert.deepStrictEqual(defined["alarm-gov-pl-card"].getStubConfig(hass).devices, ["a", "c", "b"]);
const Card = defined["alarm-gov-pl-card"];
const fields = Card.getConfigForm().schema.map((field) => field.name);
assert.deepStrictEqual(Object.keys(Card.getStubConfig(hass)).sort(), [...fields].sort());
assert.strictEqual(window.customCards.length, 1);
assert.deepStrictEqual([1, 2, 5, 12, 22].map(running), ["1 trwa", "2 trwają", "5 trwa", "12 trwa", "22 trwają"]);
assert.deepStrictEqual(["#fbc02d", "#e53935"].map(readable), ["#000", "#fff"]);
// Karta z pamięci przeglądarki: Home Assistant wstaje, integracja jeszcze nie albo wcale
const at = (state, components, data) => waiting({ config: { state, components } }, data);
const none = { areas: [], missing: [], alerts: [] }, silent = { areas: ["a"], missing: ["a"], alerts: [] };
const fine = { areas: ["a"], missing: [], alerts: [] }, alarm = { ...silent, alerts: [{}] };
assert.deepStrictEqual([at("STARTING", [], none), at("RUNNING", [], none)], ["start", "broken"]);
assert.deepStrictEqual([none, silent, fine, alarm].map((data) => at("STARTING", ["alarm_gov_pl"], data)), ["start", "start", "", ""]);
assert.deepStrictEqual([none, silent].map((data) => at("RUNNING", ["alarm_gov_pl"], data)), ["", ""]);
assert.strictEqual(waiting({}, none), "");
console.log("OK");
