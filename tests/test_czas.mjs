// Daty ostrzeżeń: zawsze z dniem i tak samo w każdym widoku.
import assert from "node:assert";
import { readFileSync } from "node:fs";

const code = (name) => readFileSync(new URL(`../custom_components/alarm_gov_pl/frontend/${name}.js`, import.meta.url), "utf8").replace(/^ +/gm, "");
const part = (text, name) => new RegExp(`const ${name} = \\([\\s\\S]*?\\n};\\n`).exec(text)[0];
const source = code("mapa");
for (const name of ["karta", "plansza", "panel"]) assert.strictEqual(part(code(name), "when"), part(source, "when"), name);
for (const name of ["karta", "plansza"]) assert.strictEqual(part(code(name), "until"), part(source, "until"), name);

const { when, until } = new Function(`${part(source, "when")}${part(source, "until")}return { when, until };`)();
const at = (days, hour = 22) => { const date = new Date(); date.setDate(date.getDate() + days); date.setHours(hour, 45, 0, 0); return date; };
const day = (days) => at(days).toLocaleDateString("pl", { day: "2-digit", month: "2-digit" });
const iso = (days, hour) => at(days, hour).toISOString();
assert.strictEqual(when(iso(-1)), `wczoraj, ${day(-1)}, 22:45`);
assert.strictEqual(when(iso(0, 0)), `dziś, ${day(0)}, 00:45`);
assert.strictEqual(when(iso(1, 23)), `jutro, ${day(1)}, 23:45`);
assert.strictEqual(when(iso(2)), `${day(2)}, 22:45`);
assert.strictEqual(until({}), "do odwołania");
assert.strictEqual(until({ expires: iso(0) }), `do dziś, ${day(0)}, 22:45`);
assert.strictEqual(until({ expires: iso(0), previous_expires: iso(0) }), `do dziś, ${day(0)}, 22:45`);
assert.strictEqual(until({ expires: iso(0), previous_expires: iso(-1) }), `przedłużone do dziś, ${day(0)}, 22:45 (było do wczoraj, ${day(-1)}, 22:45)`);
assert.strictEqual(until({ expires: iso(1) }), `do jutra, ${day(1)}, 22:45`);
assert.match(until({ expires: iso(0), previous_expires: iso(1) }), /^skrócone do dziś/);
console.log("OK");
