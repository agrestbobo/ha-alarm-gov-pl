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
const { collect, filter, ringing, paint, extent } = await load("mapa");
const { nearby, badge } = await load("menu");
const { SHAPES, VIEW } = await load("wojewodztwa");

const logic = readFileSync(new URL("../custom_components/alarm_gov_pl/logic.py", import.meta.url), "utf8");
const names = Object.fromEntries([.../VOIVODESHIPS = \{(.*?)\}/s.exec(logic)[1].matchAll(/"(\d\d)": "([^"]+)"/g)].map((m) => [m[1], m[2]]));
assert.strictEqual(Object.keys(names).length, 16);
assert.deepStrictEqual(Object.fromEntries(Object.entries(SHAPES).map(([code, shape]) => [code, shape[0]])), names);
const [, , width, height] = VIEW.split(" ").map(Number);
for (const [, path, x, y] of Object.values(SHAPES)) {
  assert.match(path, /^(M[\d.]+ [\d.]+(l-?[\d.]+ -?[\d.]+)+z)+$/);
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

// Granice powiatów: wszystkie powiaty z listy i miasta na prawach powiatu
const { powiaty } = JSON.parse(readFileSync(new URL("../custom_components/alarm_gov_pl/frontend/powiaty.json", import.meta.url), "utf8"));
const listed = JSON.parse(readFileSync(new URL("../custom_components/alarm_gov_pl/powiaty.json", import.meta.url), "utf8"));
const cities = [.../CITY_COUNTIES = \{(.*?)\n\}/s.exec(logic)[1].matchAll(/"(\d{4})"/g)].map((m) => m[1]);
assert.deepStrictEqual(Object.keys(powiaty).sort(), [...Object.keys(listed), ...cities].sort());
assert.ok(Object.values(powiaty).every(([name, x, y, rings]) => name && x > 0 && x < width && y > 0 && y < height && rings.every((ring) => ring.length >= 6 && !(ring.length % 2))));

const on = (priority, counties, whole = []) => ({ priority, county_codes: counties, whole_codes: whole, voivodeship_codes: [...new Set([...counties, ...whole].map((c) => c.slice(0, 2)))] });
assert.deepStrictEqual(paint([on("P3", ["1201"])], "12", powiaty), { whole: "", level: { 1201: "P3" } });
assert.deepStrictEqual(paint([on("P3", ["1201"]), on("P2", ["1201", "1261"])], "12", powiaty), { whole: "", level: { 1201: "P2", 1261: "P2" } });
assert.deepStrictEqual(paint([on("P3", [], ["12"]), on("P2", ["1201"]), on("P4", ["1202"])], "12", powiaty), { whole: "P3", level: { 1201: "P2" } });
assert.deepStrictEqual(paint([on("P3", Object.keys(powiaty).filter((c) => c.startsWith("12")))], "12", powiaty), { whole: "P3", level: {} });
assert.deepStrictEqual(paint([{ priority: "P1", voivodeship_codes: ["12"] }], "12", powiaty), { whole: "P1", level: {} }); // wpis ze starszej wersji
assert.deepStrictEqual(paint([on("P3", ["1201"])], "30", powiaty), { whole: "", level: {} });
assert.deepStrictEqual(paint([on("P3", ["1201"])], "12", {}), { whole: "P3", level: {} }); // granic nie udało się wczytać

// Liczba w menu
area("a", "30", [entry("2", "P3", ["30"]), entry("c", "P1", ["30"], "", { exercise: true })], []);
area("b", "3064", [entry("2", "P3", ["30"]), entry("9", "P2", ["30"])], []);
area("pl", "PL", [entry("8", "P1", ["06"])], []);
assert.deepStrictEqual(nearby(hass, ["30", "3064"]).map((x) => x.identifier), ["9", "2"]);
const mine = { areas: ["30", "3064"], level: "P4", badge: true };
assert.deepStrictEqual(badge(hass, mine), { text: "2", color: "#fb8c00", ink: "#000" });
assert.strictEqual(badge(hass, { ...mine, level: "P2" }).text, "1");
assert.strictEqual(badge(hass, { ...mine, areas: ["PL"] }).color, "#e53935");
assert.strictEqual(badge(hass, { ...mine, level: "P1" }), null);
assert.strictEqual(badge(hass, { ...mine, badge: false }), null);
assert.strictEqual(badge(hass, null), null);

// Obszar wpisu: całe województwo, same powiaty albo jedno i drugie
const shapesOf = JSON.parse(readFileSync(new URL("../custom_components/alarm_gov_pl/frontend/powiaty.json", import.meta.url), "utf8")).powiaty;
assert.deepStrictEqual(extent({ priority: "P2", voivodeship_codes: ["18", "12"], county_codes: ["1817", "1821"], whole_codes: ["12"] }, shapesOf), { whole: ["12"], parts: ["1817", "1821"] });
assert.deepStrictEqual(extent({ priority: "P3", voivodeship_codes: ["30"] }, shapesOf), { whole: ["30"], parts: [] });
assert.deepStrictEqual(extent({ priority: "P3" }, shapesOf), { whole: [], parts: [] });

// Obszar z kodów tylko wtedy, gdy opis nadawcy się z nimi nie zgadza
const { placesOf } = await load("mapa");
const wind = { priority: "P3", area: "powiat (miasto) Jelenia Góra, powiat kamiennogórski", voivodeship_codes: ["02", "18"], county_codes: ["0261", "0207", "1801", "1821"], whole_codes: [] };
assert.strictEqual(placesOf(wind, shapesOf, SHAPES).short, "4 powiaty w 2 województwach");
assert.match(placesOf(wind, shapesOf, SHAPES).full, /podkarpackie: bieszczadzki, leski\nNadawca wpisał: powiat \(miasto\)/);
assert.strictEqual(placesOf({ ...wind, area: "obszar", voivodeship_codes: ["18"], county_codes: ["1801"] }, shapesOf, SHAPES).short, "powiat bieszczadzki");
for (const same of [
  { ...wind, voivodeship_codes: ["02"], county_codes: ["0261", "0207"] },
  { area: "Dla powiatu żywieckiego", voivodeship_codes: ["24"], county_codes: ["2417"] },
  { area: "gmina Mosina", voivodeship_codes: ["30"], county_codes: ["3021"], partial_codes: ["3021"] },
  { area: "województwo podkarpackie", voivodeship_codes: ["18"], whole_codes: ["18"], county_codes: [] },
  { area: "", voivodeship_codes: ["18"], whole_codes: ["18"], county_codes: [] },
]) assert.strictEqual(placesOf({ priority: "P3", ...same }, shapesOf, SHAPES), null, same.area);
