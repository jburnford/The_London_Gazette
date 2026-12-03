import test from "node:test";
import assert from "node:assert/strict";
import { decadeOf, issueURL, fetchJSON, loadEvidence } from "../../docs/js/data.js";
import { makeData } from "./fixture.js";

test("decodeRecords keeps the columns and adds a lower-case search column", () => {
  const data = makeData();
  assert.equal(data.n, 4);
  assert.equal(data.terrPrinted[1], "Liverpool");
  assert.equal(data.search[1], "señor don pedro ruiz consul of spain");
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
  await assert.rejects(loadEvidence(1850, "t/"));
  assert.deepEqual(await loadEvidence(1850, "t/"), { "a#0": { evidence: "x" } });
  await loadEvidence(1850, "t/");
  assert.equal(calls, 2);
});
