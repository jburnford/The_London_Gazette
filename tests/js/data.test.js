import test from "node:test";
import assert from "node:assert/strict";
import { decadeOf, issueURL, fetchJSON, loadEvidence, decodeRecords } from "../../docs/js/data.js";
import { makeData } from "./fixture.js";

const realFetch = globalThis.fetch;
test.afterEach(() => {
  globalThis.fetch = realFetch;
});

test("decodeRecords keeps the columns and adds a lower-case, accent-free search column", () => {
  const data = makeData();
  assert.equal(data.n, 4);
  assert.equal(data.terrPrinted[1], "Liverpool");
  assert.equal(data.search[1], "senor don pedro ruiz consul of spain");
});

test("decadeOf", () => {
  assert.equal(decadeOf(1859), 1850);
  assert.equal(decadeOf(1860), 1860);
});

test("issueURL", () => {
  assert.equal(issueURL(24837), "https://www.thegazette.co.uk/London/issue/24837");
});

test("fetchJSON names the file when it fails", async () => {
  globalThis.fetch = async () => ({ ok: false, status: 404 });
  await assert.rejects(fetchJSON("data/records.json"), /Couldn't load data\/records\.json \(HTTP 404\)/);
});

test("loadEvidence caches results and retries after a failure", async () => {
  let calls = 0;
  globalThis.fetch = async () => {
    calls += 1;
    if (calls === 1) return { ok: false, status: 500 };
    return { ok: true, json: async () => ({ "a#0": { evidence: "x" } }) };
  };
  await assert.rejects(loadEvidence(1850, "t/"), /Couldn't load t\/evidence_1850\.json \(HTTP 500\)/);
  assert.deepEqual(await loadEvidence(1850, "t/"), { "a#0": { evidence: "x" } });
  await loadEvidence(1850, "t/");
  assert.equal(calls, 2);
});

test("fetchJSON reports a body that is not JSON", async () => {
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => {
      throw new SyntaxError("Unexpected token <");
    },
  });
  await assert.rejects(fetchJSON("data/x.json"), /Couldn't read data\/x\.json: Unexpected token </);
});

test("decodeRecords rejects mismatched column lengths and missing subtype codes", () => {
  const raw = () => ({
    codes: { subtype: ["imperial", "foreign_consular"], kind: [], basis: [], link: [] },
    id: ["a"], date: ["1850-01-01"], year: [1850], basis: [0], subtype: [0], kind: [0], terr: [0],
    terr_printed: ["x"], name: ["n"], office: ["o"], link: [0],
  });
  assert.equal(decodeRecords(raw()).n, 1);
  const short = raw();
  short.year = [];
  assert.throws(() => decodeRecords(short), /column "year" has 0 values, expected 1/);
  const noCode = raw();
  noCode.codes.subtype = ["imperial"];
  assert.throws(() => decodeRecords(noCode), /lacks "foreign_consular"/);
});
