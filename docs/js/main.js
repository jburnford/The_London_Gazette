import { loadAll, loadEvidence, decadeOf, fetchJSON } from "./data.js";
import { decodeIssues, findIssue, readingURL } from "./archive-data.js";
import { initialState, filterIndices } from "./state.js";
import { createTimeline } from "./timeline.js";
import { createMap } from "./map.js";
import { createRanking } from "./ranking.js";
import { createTable } from "./table.js";
import { buildCSV, CSV_BOM } from "./csv.js";

const $ = (id) => document.getElementById(id);
const views = [];
let ctx = null;
let textTimer = null;
let current = []; // indices matching every filter, as last rendered

function showError(message) {
  const p = $("error");
  p.textContent = p.hidden ? message : `${p.textContent} ${message}`;
  p.hidden = false;
}

function fillSelect(select, options) {
  select.replaceChildren(
    ...options.map(([value, label]) => {
      const o = document.createElement("option");
      o.value = value;
      o.textContent = label;
      return o;
    }),
  );
}

const toIndex = (value) => (value === "" ? null : Number(value));

function syncControls() {
  const s = ctx.state;
  $("f-imperial").checked = s.imperial;
  $("f-consular").checked = s.consular;
  $("f-territory").value = s.territory === null ? "" : String(s.territory);
  $("f-kind").value = s.kind === null ? "" : String(s.kind);
  if ($("f-text").value !== s.text) $("f-text").value = s.text;
  $("f-from").value = s.from ?? "";
  $("f-to").value = s.to ?? "";
}

function render() {
  const { data, state, meta } = ctx;
  const idx = filterIndices(data, state);
  const idxNoYears = filterIndices(data, state, { ignoreYears: true });
  const idxNoTerritory = filterIndices(data, state, { ignoreTerritory: true });
  current = idx;
  const [lo, hi] = meta.years;
  $("summary").textContent =
    `${idx.length.toLocaleString()} of ${data.n.toLocaleString()} records · ${state.from ?? lo}–${state.to ?? hi}`;
  // Views report changes only through their callbacks; they must not mutate state.
  const view = { ...ctx, state: Object.freeze({ ...state }), idx, idxNoYears, idxNoTerritory };
  for (const v of views) v.update(view);
}

function setState(patch) {
  Object.assign(ctx.state, patch);
  syncControls();
  render();
}

function readYear(input) {
  if (input.value === "") return null;
  const [lo, hi] = ctx.meta.years;
  return Math.min(hi, Math.max(lo, Math.round(Number(input.value))));
}

// Apply a pending text search now. Anything reading `current` (e.g. the CSV download) must call this first.
function flushText() {
  clearTimeout(textTimer);
  const text = $("f-text").value;
  if (text !== ctx.state.text) setState({ text });
}

function bindControls() {
  $("f-imperial").addEventListener("change", (e) => setState({ imperial: e.target.checked }));
  $("f-consular").addEventListener("change", (e) => setState({ consular: e.target.checked }));
  $("f-territory").addEventListener("change", (e) => setState({ territory: toIndex(e.target.value) }));
  $("f-kind").addEventListener("change", (e) => setState({ kind: toIndex(e.target.value) }));
  $("f-text").addEventListener("input", () => {
    clearTimeout(textTimer);
    textTimer = setTimeout(flushText, 150);
  });
  $("f-text").addEventListener("change", flushText); // blur or Enter
  const years = () => {
    let from = readYear($("f-from"));
    let to = readYear($("f-to"));
    if (from !== null && to !== null && from > to) [from, to] = [to, from];
    setState({ from, to });
  };
  $("f-from").addEventListener("change", years);
  $("f-to").addEventListener("change", years);
  $("f-reset").addEventListener("click", () => {
    clearTimeout(textTimer);
    setState(initialState());
  });
}

async function downloadCSV() {
  flushText(); // include a search typed within the debounce window
  const button = $("download");
  const status = $("download-status");
  const label = button.textContent;
  const idx = current;
  button.disabled = true;
  button.textContent = "Preparing CSV…";
  button.setAttribute("aria-busy", "true");
  status.textContent = "";
  try {
    const decades = [...new Set(idx.map((i) => decadeOf(ctx.data.year[i])))];
    const failed = [];
    const loaded = await Promise.all(decades.map((d) =>
      loadEvidence(d).then((ev) => [d, ev], () => { failed.push(`evidence_${d}.json`); return [d, {}]; })));
    const csv = buildCSV(ctx.data, ctx.territories, idx, new Map(loaded));
    const url = URL.createObjectURL(new Blob([CSV_BOM, csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `gazette-appointments-${new Date().toISOString().slice(0, 10)}-${idx.length}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    if (failed.length) {
      status.textContent = `Couldn't load ${failed.sort().join(", ")}, so the evidence columns are blank for those decades.`;
    }
  } catch (e) {
    showError(e.message);
  } finally {
    button.disabled = false;
    button.textContent = label;
    button.removeAttribute("aria-busy");
  }
}

function createViews() {
  // Each view is { update(view) }; see render() for the fields of `view`.
  const selectTerritory = (i) => setState({ territory: ctx.state.territory === i ? null : i });
  const makers = [
    ["timeline", () => createTimeline($("timeline"), {
      minYear: ctx.meta.years[0],
      maxYear: ctx.meta.years[1],
      onBrush: (from, to) => setState({ from, to }),
    })],
    ["map", () => createMap($("map"), { land: ctx.land, territories: ctx.territories, onSelect: selectTerritory })],
    ["ranking", () => createRanking($("ranking"), { territories: ctx.territories, onSelect: selectTerritory })],
    ["table", () => createTable($("records"), $("pager"), $("sort-dir"), { territories: ctx.territories, loadEvidence, readURL })],
  ];
  for (const [name, make] of makers) {
    try {
      views.push(make());
    } catch (e) {
      showError(`Couldn't show the ${name}: ${e.message}`);
    }
  }
  $("download").addEventListener("click", downloadCSV);
}

// The reading edition is optional: if reading.json or issues.json fail to load there are no "Read the issue" links.
let reading = null;
let issueIndex = null;
const readURL = (issue) => {
  const i = issueIndex ? findIssue(issueIndex, Number(issue)) : -1;
  return i < 0 ? null : readingURL(issue, issueIndex.year[i], reading);
};

async function start() {
  for (const [global, file] of [["d3", "vendor/d3.min.js"], ["topojson", "vendor/topojson-client.min.js"]]) {
    if (!window[global]) {
      $("summary").textContent = "";
      showError(`Couldn't load ${file}`);
      return;
    }
  }
  try {
    ctx = await loadAll();
  } catch (e) {
    $("summary").textContent = "";
    showError(e.message);
    return;
  }
  if (ctx.landError) showError(ctx.landError);
  try {
    [reading, issueIndex] = await Promise.all([fetchJSON("data/reading.json"), fetchJSON("data/issues.json").then(decodeIssues)]);
  } catch {
    reading = issueIndex = null;
  }
  ctx.state = initialState();
  fillSelect($("f-territory"), [
    ["", "All territories"],
    ["-1", "No territory"],
    ...ctx.territories.map((t, i) => [String(i), t.label]),
  ]);
  fillSelect($("f-kind"), [["", "All kinds"], ...ctx.data.codes.kind.map((k, i) => [String(i), k])]);
  const [lo, hi] = ctx.meta.years;
  const heading = `Colonial appointments in the London Gazette, ${lo}–${hi}`;
  document.title = heading;
  document.querySelector("h1").textContent = heading;
  for (const id of ["f-from", "f-to"]) {
    $(id).min = lo;
    $(id).max = hi;
  }
  $("versions").textContent =
    `Parser ${ctx.meta.parser_versions.join(", ")}, linker ${ctx.meta.linker_version}, built ${ctx.meta.built}.`;
  try {
    bindControls();
    createViews();
    syncControls();
    render();
  } catch (e) {
    $("summary").textContent = "";
    showError(e.message);
  }
}

start();
