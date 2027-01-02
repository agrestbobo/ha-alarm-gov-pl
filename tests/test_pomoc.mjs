// Czy pomoc się wczytuje i czy przykłady dostają encje użytkownika.
import assert from "node:assert";
import { readdirSync, readFileSync } from "node:fs";

const base = new URL("../custom_components/alarm_gov_pl/frontend/", import.meta.url);
// Moduł wczytany z pamięci nie ma adresu, a z niego bierze numer wersji
const load = (name) => import(`data:text/javascript;base64,${Buffer.from(readFileSync(new URL(name, base), "utf8").replace("new URL(import.meta.url).search", '""')).toString("base64")}`);
globalThis.document = { createElement: (tag) => ({ tag, children: [], append(...nodes) { this.children.push(...nodes); } }) };
const { future, personalize, placeholders } = await load("pomoc.js");
const { allowed, inline, parse, plain } = await load("podrecznik.js");
const read = (name) => parse(readFileSync(new URL(`pomoc/${name}`, base), "utf8"));

const help = read("pomoc.md");
assert.deepStrictEqual(help.map((part) => part.id).toSorted(), ["about", "cards", "history", "levels", "map", "notice", "settings", "start", "trouble"]);
assert.strictEqual(help[0].id, "about");
assert.strictEqual(help.at(-1).id, "trouble");
for (const part of help) assert.ok(part.sub, `dział bez podpisu: ${part.title}`);

// Zwykłe konto nie widzi opisów dla administratora
const seen = JSON.stringify(allowed(help, false));
for (const text of ["Zmieniona ręcznie", "Zakończ pytanie", "Marketplace"]) assert.ok(!seen.includes(text) && JSON.stringify(help).includes(text), text);
assert.ok(seen.includes("alarm_stream") && seen.includes("Alerty krytyczne") && seen.includes("Jestem bezpieczny") && seen.includes("Wycisz alarm w domu"));

// Każdy przycisk ma opis. Nowy bez opisu zatrzymuje wydanie
const OBVIOUS = ["Anuluj", "Kopiuj", "Dodaj obszar", "Menu", "Zamknij ustawienia", "Na pewno? To ostatni wiersz", "Na pewno usunąć?", "Dodaj wiersz"];
const clean = (text) => plain(text.replace(/[*`„”+]/g, ""));
const everything = clean(readFileSync(new URL("pomoc/pomoc.md", base), "utf8"));
for (const file of readdirSync(base).filter((name) => name.endsWith(".js") && !["podrecznik.js", "sekcje.js"].includes(name))) {
  const source = readFileSync(new URL(file, base), "utf8");
  for (const { index } of source.matchAll(/(?:\bel|\bbutton|\bwide|\blist)\((?="|\{)/g)) {
    if (source.startsWith('el("', index) && !source.startsWith('el("button"', index)) continue;
    let depth = 0, end = index;
    do { depth += { "(": 1, ")": -1 }[source[end]] || 0; end++; } while (depth || !source.slice(index, end).includes("("));
    for (const [, text] of source.slice(index, end).matchAll(/[ (]"((?:\+ |← )?[A-ZŁŚŻ][a-ząćęłńóśźż]+[^"]*)"(?=\)|,| :)/g)) {
      const label = text.replace(/ \(.*\)$/, "").trim();
      if (/Nie udało|Nie wysłano|^Ucisza|^Wysłan|^Wyciszon|wysłana$|^Schematy|^Zapisane |^Listy z|\? U|[…✓]$/.test(label) || OBVIOUS.includes(label)) continue;
      assert.ok(everything.includes(clean(label).trim()), `brak opisu w pomocy: „${label}” (${file})`);
    }
  }
}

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

const docs = "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/docs/";
assert.deepStrictEqual(inline("[zły](javascript:alert)", { docs }), ["zły"]);
assert.strictEqual(inline("[x](../README.md#a)", { docs })[0].href, "https://github.com/agrestbobo/ha-alarm-gov-pl/blob/main/README.md#a");
for (const part of [...help, examples]) for (const item of part.items) assert.ok(item.group || item.blocks.length, item.title);
console.log("OK");
