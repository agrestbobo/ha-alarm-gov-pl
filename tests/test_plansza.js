// Plansza musi wrócić po restarcie Home Assistanta, gdy integracja wstaje później.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");

const code = fs.readFileSync(path.join(__dirname, "../custom_components/alarm_gov_pl/frontend/plansza.js"), "utf8");
const timers = [];
let ready, working = true;
const calls = [];
const conn = {
  addEventListener: (name, action) => { if (name === "ready") ready = action; },
  subscribeMessage: async (_callback, message, options) => {
    calls.push(working);
    assert.strictEqual(message.type, "alarm_gov_pl/board");
    assert.strictEqual(options.resubscribe, false);
    if (!working) throw new Error("unknown_command");
  },
};
const settle = () => new Promise((next) => setImmediate(next));

(async () => {
  new Function("window", "document", "setTimeout", code)(
    { hassConnection: Promise.resolve({ conn }) }, {}, (action) => timers.push(action));
  await settle();
  assert.deepStrictEqual(calls, [true]);

  working = false; // restart: połączenie jest, integracji jeszcze nie ma
  ready();
  await settle();
  timers.shift()();
  await settle();
  working = true;
  timers.shift()();
  await settle();
  assert.deepStrictEqual(calls, [true, false, false, true]);
  assert.strictEqual(timers.length, 0);

  working = false; // drugie zerwanie w trakcie prób nie może dać dwóch subskrypcji
  ready();
  await settle();
  ready();
  await settle();
  working = true;
  timers.splice(0).forEach((action) => action());
  await settle();
  assert.strictEqual(calls.filter(Boolean).length, 3);
  console.log("OK");
})();
