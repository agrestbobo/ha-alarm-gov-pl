// Mapa Polski: skąd bierze dane, co filtruje i czy ma wszystkie województwa.
import assert from "node:assert";
import { readFileSync } from "node:fs";

globalThis.HTMLElement = class {};
globalThis.window = {};
const defined = {};
globalThis.customElements = { get: (name) => defined[name], define: (name, type) => { defined[name] = type; } };
const load = (name) => {
  const code = readFileSync(new URL(`../custom_components/alarm_gov_pl/frontend/${name}.js`, import.meta.url), "utf8");
  return import(`data:text/javascript;base64,${Buffer.from(code).toString("base64")}`);
};
const { collect, filter, ringing } = await load("mapa");
const { SHAPES, VIEW } = await load("wojewodztwa");

const logic = readFileSync(new URL("../custom_components/alarm_gov_pl/logic.py", import.meta.url), "utf8");
const names = Object.fromEntries([.../VOIVODESHIPS = \{(.*?)\}/s.exec(logic)[1].matchAll(/"(\d\d)": "([^"]+)"/g)].map((m) => [m[1], m[2]]));
assert.strictEqual(Object.keys(names).length, 16);
assert.deepStrictEqual(Object.fromEntries(Object.entries(SHAPES).map(([code, shape]) => [code, shape[0]])), names);
const [, , width, height] = VIEW.split(" ").map(Number);
for (const [, path, x, y] of Object.values(SHAPES)) {
  assert.match(path, /^M[\d.]+ [\d.]+(l-?[\d.]+[ -][\d.]+)+z$/);
  assert.ok(x > 0 && x < width && y > 0 && y < height);
}

const now = Date.parse("2026-12-24T12:00:00Z");
const entry = (identifier, priority, codes, sent, more = {}) => ({ identifier, priority, voivodeship_codes: codes, sent, ...more });
const hass = { entities: {}, states: {} };
const area = (id, teryt, alerts, history) => {
  const values = { active: alerts ? { alerts } : {}, history: { history }, connection: { teryt } };
  for (const [key, attributes] of Object.entries(values)) {
    hass.entities[`${id}_${key}`] = { entity_id: `${id}_${key}`, platform: "alarm_gov_pl", device_id: id, translation_key: key };
    hass.states[`${id}_${key}`] = { attributes };
  }
};
const live = entry("1", "P3", ["08"], "2026-12-24T06:00:00Z");
area("a", "30", [entry("2", "P1", ["30"], "2026-12-24T07:00:00Z")], []);
assert.strictEqual(collect(hass).whole, false);
assert.deepStrictEqual(collect(hass).active.map((x) => x.identifier), ["2"]);
area("pl", "PL", [live, entry("3", "NOWY", ["14"], "2026-12-24T05:00:00Z")], [
  { ...live, status: "active" },
  entry("4", "P1", ["06", "14"], "2026-12-23T06:00:00Z", { status: "expired" }),
  entry("5", "P4", ["30"], "2026-12-10T06:00:00Z", { status: "expired", exercise: true }),
]);
const data = collect(hass);
assert.ok(data.whole && !data.missing);
assert.deepStrictEqual(data.active.map((x) => x.identifier), ["3", "1"]); // nieznany poziom na górze
assert.deepStrictEqual(data.past.map((x) => x.identifier), ["4", "5"]); // trwające nie powtarza się w historii
const all = { levels: ["P1", "P2", "P3", "P4"], days: 30, exercises: true, region: "" };
const ids = (change) => { const r = filter(data, { ...all, ...change }, now); return [r.active, r.past].map((l) => l.map((x) => x.identifier).join()); };
assert.deepStrictEqual(ids({}), ["3,1", "4,5"]);
assert.deepStrictEqual(ids({ days: 7 }), ["3,1", "4"]);
assert.deepStrictEqual(ids({ exercises: false }), ["3,1", "4"]);
assert.deepStrictEqual(ids({ region: "14" }), ["3", "4"]);
assert.deepStrictEqual(ids({ levels: ["P3"] }), ["1", ""]);
area("pl", "PL", null, []);
assert.ok(collect(hass).missing);
const Card = defined["alarm-gov-pl-kraj"];
assert.deepStrictEqual(Object.keys(Card.getStubConfig()).sort(), Card.getConfigForm().schema.map((field) => field.name).sort());
assert.ok(!Object.keys(defined).some((name) => name.includes("-map"))); // patrz TYPE w mapa.js
assert.strictEqual(window.customCards.length, 1);
const alarm = { allowed: true, board: false, automations: ["automation.dom"] };
const runs = (current) => ({ "automation.dom": { attributes: { current } } });
assert.ok(!ringing(null, {}) && !ringing(alarm, {}) && !ringing(alarm, runs(0)));
assert.ok(ringing(alarm, runs(1)) && ringing({ ...alarm, board: true }, {}));
assert.ok(!ringing({ ...alarm, allowed: false, board: true }, runs(1)));
console.log("OK");
