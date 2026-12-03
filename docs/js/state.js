import { normalizeText } from "./data.js";

// Filter state and counting over the columnar records. No DOM, so it can be tested with node --test.
// territory: null = all, -1 = records without a territory, else an index into territories.json.
// kind: null = all, else an index into codes.kind. from/to: inclusive years, or null.

export function initialState() {
  return { imperial: true, consular: false, territory: null, kind: null, text: "", from: null, to: null };
}

export function makeFilter(data, state, { ignoreYears = false, ignoreTerritory = false } = {}) {
  const allowed = new Set();
  if (state.imperial) allowed.add(data.codes.subtype.indexOf("imperial"));
  if (state.consular) allowed.add(data.codes.subtype.indexOf("foreign_consular"));
  const text = normalizeText(state.text.trim());
  const territory = ignoreTerritory ? null : state.territory;
  const from = ignoreYears ? null : state.from;
  const to = ignoreYears ? null : state.to;
  return (i) =>
    allowed.has(data.subtype[i]) &&
    (territory === null || data.terr[i] === territory) &&
    (state.kind === null || data.kind[i] === state.kind) &&
    (from === null || data.year[i] >= from) &&
    (to === null || data.year[i] <= to) &&
    (text === "" || data.search[i].includes(text));
}

export function filterIndices(data, state, options) {
  const keep = makeFilter(data, state, options);
  const out = [];
  for (let i = 0; i < data.n; i++) if (keep(i)) out.push(i);
  return out;
}

export function countBy(column, idx) {
  const counts = new Map();
  for (const i of idx) counts.set(column[i], (counts.get(column[i]) || 0) + 1);
  return counts;
}

export function topTerritories(counts, k) {
  return [...counts]
    .filter(([terr]) => terr !== -1)
    .sort((a, b) => b[1] - a[1] || a[0] - b[0])
    .slice(0, k)
    .map(([terr, count]) => ({ terr, count }));
}
