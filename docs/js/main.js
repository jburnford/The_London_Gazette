import { loadAll, loadEvidence } from "./data.js";
import { initialState, filterIndices } from "./state.js";
// view imports: later tasks add one line each below this line
import { createTimeline } from "./timeline.js";
import { createMap } from "./map.js";
import { createRanking } from "./ranking.js";
import { createTable } from "./table.js";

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

function createViews() {
  // Each view is { update(view) }; see render() for the fields of `view`.
  // views: later tasks add their views below this line
  views.push(createTimeline($("timeline"), {
    minYear: ctx.meta.years[0],
    maxYear: ctx.meta.years[1],
    onBrush: (from, to) => setState({ from, to }),
  }));
  const selectTerritory = (i) => setState({ territory: ctx.state.territory === i ? null : i });
  views.push(createMap($("map"), { land: ctx.land, territories: ctx.territories, onSelect: selectTerritory }));
  views.push(createRanking($("ranking"), { territories: ctx.territories, onSelect: selectTerritory }));
  views.push(createTable($("records"), $("pager"), $("sort-dir"), { territories: ctx.territories, loadEvidence }));
}

async function start() {
  try {
    ctx = await loadAll();
  } catch (e) {
    $("summary").textContent = "";
    showError(e.message);
    return;
  }
  if (ctx.landError) showError(ctx.landError);
  ctx.state = initialState();
  fillSelect($("f-territory"), [
    ["", "All territories"],
    ["-1", "No territory"],
    ...ctx.territories.map((t, i) => [String(i), t.label]),
  ]);
  fillSelect($("f-kind"), [["", "All kinds"], ...ctx.data.codes.kind.map((k, i) => [String(i), k])]);
  const [lo, hi] = ctx.meta.years;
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
