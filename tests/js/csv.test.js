import test from "node:test";
import assert from "node:assert/strict";
import { CSV_COLUMNS, CSV_BOM, csvCell, buildCSV } from "../../docs/js/csv.js";
import { makeData, territories } from "./fixture.js";

test("csvCell quotes commas, quotes and newlines", () => {
  assert.equal(csvCell("plain"), "plain");
  assert.equal(csvCell('a "b", c'), '"a ""b"", c"');
  assert.equal(csvCell("a\nb"), '"a\nb"');
  assert.equal(csvCell("a\rb"), '"a\rb"');
  assert.equal(csvCell(null), "");
  assert.equal(csvCell(undefined), "");
  assert.equal(csvCell(1850), "1850");
});

test("csvCell neutralises spreadsheet formulas in text", () => {
  for (const s of ["=SUM(A1)", "+1", "-1+2", "@x", "\tx", "\rx"]) {
    assert.ok(csvCell(s).replace(/^"/, "").startsWith("'"), s);
  }
  assert.equal(csvCell("=1,2"), `"'=1,2"`);
  assert.equal(csvCell("1850-03-04"), "1850-03-04");
  assert.equal(csvCell("A-B"), "A-B");
  assert.equal(csvCell(-5), "-5"); // numbers are not text
});

test("the BOM is a single U+FEFF", () => {
  assert.equal(CSV_BOM, "﻿");
  assert.equal(CSV_BOM.length, 1);
});

test("buildCSV writes a header and one row per record", () => {
  const evidence = new Map([[1850, {
    "a#0": { evidence: "Downing Street, March 4, 1850.", predecessor: "X", issue: 21000, notice_id: "21000-5",
             period: "Colony of Jamaica (1655-1962)" },
  }]]);
  const lines = buildCSV(makeData(), territories, [0, 1], evidence).split("\r\n");
  assert.equal(lines[0], CSV_COLUMNS.join(","));
  assert.equal(lines[1], 'a#0,1850-03-04,dateline,1850,imperial,appoint,John Smith,Governor,Jamaica,Jamaica,linked,21000,21000-5,X,Colony of Jamaica (1655-1962),"Downing Street, March 4, 1850."');
  assert.equal(lines[2], "b#0,1850-06-01,published,1850,foreign_consular,approve,Señor Don Pedro Ruiz,Consul of Spain,,Liverpool,,,,,,");
  assert.equal(lines[3], "");
  assert.equal(lines.length, 4);
});

test("buildCSV writes a null period as an empty cell and tolerates a missing decade", () => {
  const evidence = new Map([[1850, { "a#0": { evidence: "e", predecessor: null, issue: 1, notice_id: "1-1", period: null } }]]);
  const lines = buildCSV(makeData(), territories, [0, 2], evidence).split("\r\n");
  assert.equal(lines[1], "a#0,1850-03-04,dateline,1850,imperial,appoint,John Smith,Governor,Jamaica,Jamaica,linked,1,1-1,,,e");
  assert.equal(lines[2], "c#0,1861-05-01,dateline,1861,imperial,appoint,George Colley,High Commissioner,Jamaica,Jamaica,possible,,,,,");
});
