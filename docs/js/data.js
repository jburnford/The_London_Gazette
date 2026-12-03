// Loading and decoding the explorer's data files. No DOM, so it can be tested with node --test.

// Lower-case and strip diacritics, so "senor" finds "Señor". Used for both the search column and the query.
export const normalizeText = (s) => s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");

const COLUMNS = ["date", "year", "basis", "subtype", "kind", "terr", "terr_printed", "name", "office", "link"];

export function decodeRecords(raw) {
  const n = raw.id.length;
  for (const c of COLUMNS) {
    if (!Array.isArray(raw[c]) || raw[c].length !== n) {
      throw new Error(`Couldn't read the records: column "${c}" has ${raw[c]?.length} values, expected ${n}`);
    }
  }
  for (const v of ["imperial", "foreign_consular"]) {
    if (!raw.codes?.subtype?.includes(v)) throw new Error(`Couldn't read the records: codes.subtype lacks "${v}"`);
  }
  const search = new Array(n);
  for (let i = 0; i < n; i++) search[i] = normalizeText(`${raw.name[i]} ${raw.office[i]}`);
  return {
    n,
    codes: raw.codes,
    id: raw.id,
    date: raw.date,
    year: raw.year,
    basis: raw.basis,
    subtype: raw.subtype,
    kind: raw.kind,
    terr: raw.terr,
    terrPrinted: raw.terr_printed,
    name: raw.name,
    office: raw.office,
    link: raw.link,
    search,
  };
}

export const recordsLabel = (n) => `${n.toLocaleString()} ${n === 1 ? "record" : "records"}`;

export const decadeOf = (year) => Math.floor(year / 10) * 10;

export const issueURL = (issue) => `https://www.thegazette.co.uk/London/issue/${encodeURIComponent(issue)}`;

export async function fetchJSON(url) {
  let response;
  try {
    response = await fetch(url);
  } catch (e) {
    throw new Error(`Couldn't load ${url}: ${e.message}`);
  }
  if (!response.ok) throw new Error(`Couldn't load ${url} (HTTP ${response.status})`);
  try {
    return await response.json();
  } catch (e) {
    throw new Error(`Couldn't read ${url}: ${e.message}`);
  }
}

export async function loadAll(base = "data/") {
  let landError = null;
  const [raw, territories, meta, land] = await Promise.all([
    fetchJSON(`${base}records.json`),
    fetchJSON(`${base}territories.json`),
    fetchJSON(`${base}meta.json`),
    fetchJSON("vendor/land-110m.json").catch((e) => {
      landError = `${e.message}. The land outline is missing, so the map shows circles without it.`;
      return null;
    }),
  ]);
  return { data: decodeRecords(raw), territories, meta, land, landError };
}

const evidenceCache = new Map();

export function loadEvidence(decade, base = "data/") {
  const key = `${base}${decade}`;
  if (!evidenceCache.has(key)) {
    const p = fetchJSON(`${base}evidence_${decade}.json`).catch((e) => {
      evidenceCache.delete(key);
      throw e;
    });
    evidenceCache.set(key, p);
  }
  return evidenceCache.get(key);
}
