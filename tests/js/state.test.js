import test from "node:test";
import assert from "node:assert/strict";
import { initialState, filterIndices, countBy, topTerritories } from "../../docs/js/state.js";
import { makeData } from "./fixture.js";

const data = makeData();
const st = (patch) => ({ ...initialState(), ...patch });

test("default shows imperial records only", () => {
  assert.deepEqual(filterIndices(data, st({})), [0, 2, 3]);
});

test("consular toggle adds consular records", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true })), [0, 1, 2, 3]);
});

test("no subtype selected matches nothing", () => {
  assert.deepEqual(filterIndices(data, st({ imperial: false })), []);
});

test("territory filter, including no territory", () => {
  assert.deepEqual(filterIndices(data, st({ territory: 0 })), [0, 2]);
  assert.deepEqual(filterIndices(data, st({ consular: true, territory: -1 })), [1]);
});

test("kind filter", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true, kind: 1 })), [1]);
});

test("text search is trimmed and case-insensitive over name and office", () => {
  assert.deepEqual(filterIndices(data, st({ text: "  colley " })), [2]);
  assert.deepEqual(filterIndices(data, st({ text: "SECRETARY" })), [3]);
});

test("kind 0 is a real filter, not 'all'", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true, kind: 0 })), [0, 2, 3]);
});

test("text search ignores diacritics in the data and the query", () => {
  assert.deepEqual(filterIndices(data, st({ consular: true, text: "senor" })), [1]);
  assert.deepEqual(filterIndices(data, st({ consular: true, text: "SEÑOR" })), [1]);
});

test("year range is inclusive", () => {
  assert.deepEqual(filterIndices(data, st({ from: 1850, to: 1861 })), [0, 2]);
});

test("ignoreYears and ignoreTerritory drop only their own filter", () => {
  const s = st({ territory: 1, from: 1850, to: 1860 });
  assert.deepEqual(filterIndices(data, s), []);
  assert.deepEqual(filterIndices(data, s, { ignoreYears: true }), [3]);
  assert.deepEqual(filterIndices(data, s, { ignoreTerritory: true }), [0]);
});

test("countBy and topTerritories", () => {
  const counts = countBy(data.terr, [0, 1, 2, 3]);
  assert.deepEqual([...counts], [[0, 2], [-1, 1], [1, 1]]);
  assert.deepEqual(topTerritories(counts, 15), [{ terr: 0, count: 2 }, { terr: 1, count: 1 }]);
  assert.deepEqual(topTerritories(counts, 1), [{ terr: 0, count: 2 }]);
});
