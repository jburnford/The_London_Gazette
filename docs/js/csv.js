import { decadeOf } from "./data.js";

export const CSV_COLUMNS = [
  "record_id", "date", "date_basis", "year", "subtype", "kind", "appointee", "office", "territory",
  "territory_printed", "kg_link", "issue", "notice_id", "predecessor", "territory_period", "evidence",
];

// Prepended to the file so Excel reads it as UTF-8 (accented names).
export const CSV_BOM = "﻿";

// RFC 4180 quoting, plus a leading ' on text that a spreadsheet would run as a formula.
// Numbers are written as they are, so a negative number stays a number.
export function csvCell(value) {
  if (value === null || value === undefined) return "";
  let s = String(value);
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

// evidenceByDecade: Map from decade to that decade's evidence file contents. A missing decade gives blanks.
export function buildCSV(data, territories, idx, evidenceByDecade) {
  const lines = [CSV_COLUMNS.join(",")];
  for (const i of idx) {
    const ev = evidenceByDecade.get(decadeOf(data.year[i]))?.[data.id[i]] ?? {};
    const t = data.terr[i];
    const row = [
      data.id[i], data.date[i], data.codes.basis[data.basis[i]], data.year[i],
      data.codes.subtype[data.subtype[i]], data.codes.kind[data.kind[i]], data.name[i], data.office[i],
      t === -1 ? "" : territories[t].label, data.terrPrinted[i],
      data.link[i] === -1 ? "" : data.codes.link[data.link[i]],
      ev.issue, ev.notice_id, ev.predecessor, ev.period, ev.evidence,
    ];
    lines.push(row.map(csvCell).join(","));
  }
  return `${lines.join("\r\n")}\r\n`;
}
