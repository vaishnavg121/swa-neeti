import assert from "node:assert/strict";
import { beforeEach, mock, test } from "node:test";
import { KEEP_TRYING_FOR, pauseBefore, serverWait } from "../lib/server-wait.ts";

beforeEach(() => { mock.timers.reset(); mock.timers.enable({ apis: ["setTimeout", "Date"] }); });

const settle = async () => { for (let i = 0; i < 10; i += 1) await Promise.resolve(); };
/** Moves the clock in small steps, so that each answer is handled at its own time. */
async function pass(ms) {
  for (let done = 0; done < ms; done += 500) { mock.timers.tick(500); await settle(); }
}
function setUp(answer) {
  const seen = { at: [], phases: [], values: [] };
  const wait = serverWait({
    load: () => { seen.at.push(Date.now()); return answer(seen.at.length); },
    onLoaded: (value) => seen.values.push(value),
    onPhase: (phase) => seen.phases.push(phase),
    reason: (error) => error.message,
  });
  return { wait, seen };
}
const fails = (why) => async () => { throw new Error(why); };
const never = () => new Promise(() => {});

test("pauses start at 5 seconds and never exceed 15", () => {
  assert.deepEqual([0, 1, 2, 3, 20].map(pauseBefore), [5000, 7500, 11250, 15000, 15000]);
});

test("keeps trying for up to 4 minutes, then stops with an error", async () => {
  const { wait, seen } = setUp(fails("asleep"));
  await wait.start();
  await pass(KEEP_TRYING_FOR - 20_000);
  assert.equal(seen.phases.at(-1), "waking");
  await pass(20_000);
  assert.equal(seen.phases.at(-1), "failed");
  assert.deepEqual(seen.at.slice(0, 4), [0, 5000, 12500, 24000]); // 23750, seen at the next half second
  assert.ok(seen.at.at(-1) > KEEP_TRYING_FOR - 20_000 && seen.at.at(-1) <= KEEP_TRYING_FOR);
  const total = seen.at.length;
  await pass(120_000);
  assert.equal(seen.at.length, total);

  await wait.start(); // the Retry button allows the full time again
  assert.equal(seen.phases.at(-1), "waking");
  await pass(60_000);
  assert.ok(seen.at.length > total + 4);
});

test("recovers by itself when the server wakes", async () => {
  const { wait, seen } = setUp(async (n) => { if (n < 4) throw new Error("asleep"); return "hello"; });
  await wait.start();
  await pass(30_000);
  assert.deepEqual(seen.values, ["hello"]);
  assert.equal(seen.phases.at(-1), "ready");
  wait.nudge();
  await pass(60_000);
  assert.equal(seen.at.length, 4); // nothing more to ask
});

test("a refusal is not repeated, also not when the page is shown again", async () => {
  const { wait, seen } = setUp(fails("refused"));
  await wait.start();
  await pass(60_000);
  wait.nudge();
  await settle();
  assert.deepEqual([seen.at.length, seen.phases], [1, ["failed"]]);
});

test("showing the page again asks at once, also after it gave up", async () => {
  const { wait, seen } = setUp(fails("asleep"));
  await wait.start();
  await pass(1000);
  wait.nudge();
  await settle();
  assert.deepEqual(seen.at, [0, 1000]);
  await pass(KEEP_TRYING_FOR + 1000);
  assert.equal(seen.phases.at(-1), "failed");
  const total = seen.at.length;
  wait.nudge();
  await settle();
  assert.equal(seen.at.length, total + 1);
  assert.equal(seen.phases.at(-1), "waking");
});

test("without a network it waits, and asks when the network is back", async () => {
  let online = false;
  const { wait, seen } = setUp(async () => { if (!online) throw new Error("offline"); return "hello"; });
  await wait.start();
  await pass(60_000);
  assert.equal(seen.at.length, 1);
  online = true;
  wait.nudge();
  await settle();
  assert.deepEqual([seen.values, seen.phases.at(-1)], [["hello"], "ready"]);
});

test("a request the phone dropped is sent again, a fresh one is left alone", async () => {
  const { wait, seen } = setUp((n) => (n === 1 ? never() : Promise.resolve("hello")));
  void wait.start();
  await pass(2000);
  wait.nudge();
  assert.equal(seen.at.length, 1);
  await pass(1500);
  assert.deepEqual(seen.phases, ["waking"]); // slow, so explained
  await pass(5000);
  wait.nudge();
  await settle();
  assert.deepEqual([seen.at.length, seen.values], [2, ["hello"]]);
});

test("nothing happens after the page is left", async () => {
  const { wait, seen } = setUp(fails("asleep"));
  await wait.start();
  wait.stop();
  wait.nudge();
  await pass(60_000);
  assert.equal(seen.at.length, 1);
});
