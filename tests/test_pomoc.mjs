// Czy pomoc się wczytuje i czy przykłady dostają encje użytkownika.
import assert from "node:assert";
import { readFileSync } from "node:fs";

const base = new URL("../custom_components/alarm_gov_pl/frontend/", import.meta.url);
const code = readFileSync(new URL("pomoc.js", base), "utf8");
const { future, inline, parse, personalize, placeholders } = await import(`data:text/javascript;base64,${Buffer.from(code).toString("base64")}`);
const read = (name) => parse(readFileSync(new URL(`pomoc/${name}`, base), "utf8"));

const help = read("pomoc.md");
assert.deepStrictEqual(help.map((part) => part.title), ["Pierwsze kroki", "Co oznaczają poziomy", "Coś nie działa?"]);
const [examples] = read("automatyzacje.md");
const codes = examples.items.flatMap((item) => item.blocks).filter((block) => block.type === "code").map((block) => block.text);
assert.strictEqual(codes.length, 9);
assert.ok(!JSON.stringify(examples).includes("W przykładach jest Kraków"));

const keys = { danger: "binary_sensor", connection: "binary_sensor", alert: "event", active: "sensor", level: "sensor", latest: "sensor", history: "sensor" };
const area = { teryt: "2262", entities: Object.fromEntries(Object.entries(keys).map(([key, domain]) => [key, `${domain}.moje_${key}`])) };
const own = codes.map((text) => personalize(text, area));
for (const text of own) assert.ok(!/ostrzezenia_(krakow|powiat)|"1261"/.test(text), text);
assert.ok(own.some((text) => text.includes('"2262"')));
assert.ok(own.some((text) => text.includes("state_attr('sensor.moje_active', 'alerts')")));
assert.deepStrictEqual(placeholders(own[0], { "binary_sensor.moje_danger": {} }), ["cover.rolety_salon"]);

assert.strictEqual(future("bez kodu"), null);
const county = future("powiat średzki, wielkopolskie (3025)");
assert.deepStrictEqual([county.name, county.teryt], ["powiat średzki", "3025"]);
assert.strictEqual(county.entities.danger, "binary_sensor.ostrzezenia_powiat_sredzki_pilne_ostrzezenie");
assert.strictEqual(future("województwo łódzkie (10)").entities.active, "sensor.ostrzezenia_wojewodztwo_lodzkie_aktywne_ostrzezenia");
assert.strictEqual(future("cała Polska (PL)").entities.alert, "event.ostrzezenia_cala_polska_zmiana_ostrzezenia");

const el = (tag, props, ...children) => ({ tag, ...props, children });
assert.deepStrictEqual(inline(el, "[zły](javascript:alert)"), ["zły"]);
assert.strictEqual(inline(el, "[x](../README.md#a)")[0].href, "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/README.md#a");
for (const part of [...help, examples]) for (const item of part.items) assert.ok(item.blocks.length, item.title);
console.log("OK");
