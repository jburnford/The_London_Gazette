import { countBy } from "./state.js";
import { recordsLabel } from "./data.js";

// One circle per territory that has coordinates and records under every filter except territory.
// Circle area is proportional to the count. Circles are focusable; Enter or Space selects.
// Several territories share a capital, so circles are drawn largest first and the small ones sit on top.
export function createMap(el, { land, territories, onSelect }) {
  const d3 = window.d3;
  const width = 640;
  const height = 330;
  const maxR = 18;
  const pad = maxR + 2; // keep the largest circle inside the viewBox at the map's edges
  const projection = d3.geoEqualEarth().fitExtent([[pad, pad], [width - pad, height - pad]], { type: "Sphere" });
  const path = d3.geoPath(projection);
  const svg = d3.select(el).append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "group")
    .attr("aria-label", "Map of territories; each circle is sized by its number of records. Tab to the circles, then use the arrow keys, Home and End to move between them");
  svg.append("path").attr("class", "sphere").attr("d", path({ type: "Sphere" }));
  if (land) svg.append("path").attr("class", "land").attr("d", path(window.topojson.feature(land, land.objects.land)));
  const placed = territories
    .map((t, i) => ({ ...t, i }))
    .filter((t) => t.lat !== null && t.lon !== null)
    .map((t) => ({ ...t, xy: projection([t.lon, t.lat]) }));
  const radius = d3.scaleSqrt().range([0, maxR]);
  const dots = svg.append("g").attr("class", "dots");
  // A ring drawn above every circle marks keyboard focus. Moving the focused circle itself in the DOM
  // would drop focus, so this overlay stands in for raising it.
  const ring = svg.append("circle").attr("class", "focus-ring").attr("aria-hidden", "true").attr("display", "none");
  let order = []; // shown territories by count, largest first (arrow-key order)
  let stop = null; // territory holding the single tab stop
  let focused = null; // territory whose circle has focus
  const moveRing = (t, r) => ring.attr("display", null).attr("cx", t.xy[0]).attr("cy", t.xy[1]).attr("r", r + 3);
  const label = (t, n) => `${t.label}: ${recordsLabel(n)}`;

  return {
    update({ data, idxNoTerritory, state }) {
      const counts = countBy(data.terr, idxNoTerritory);
      radius.domain([0, d3.max(placed, (t) => counts.get(t.i) || 0) || 1]);
      const shown = placed
        .filter((t) => counts.get(t.i))
        // small circles drawn last, on top; the selected one last of all. order() reorders in place,
        // so a focused circle keeps keyboard focus.
        .sort((a, b) => (state.territory === a.i) - (state.territory === b.i) || counts.get(b.i) - counts.get(a.i));
      order = shown.map((t) => t.i).sort((a, b) => counts.get(b) - counts.get(a) || a - b);
      const present = (i) => shown.some((t) => t.i === i);
      stop = present(state.territory) ? state.territory : present(stop) ? stop : order[0] ?? null;
      dots.selectAll("circle")
        .data(shown, (t) => t.i)
        .join((enter) => enter.append("circle")
          .attr("role", "button")
          .on("click", (_, t) => onSelect(t.i))
          .on("focus", function (_, t) {
            focused = stop = t.i;
            dots.selectAll("circle").attr("tabindex", (d) => (d.i === stop ? 0 : -1));
            moveRing(t, +this.getAttribute("r"));
          })
          .on("blur", () => {
            focused = null;
            ring.attr("display", "none");
          })
          .on("keydown", function (event, t) {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault(); // Space would otherwise scroll the page
              onSelect(t.i); // same toggle as a click
              return;
            }
            const at = order.indexOf(t.i);
            const to = { ArrowRight: at + 1, ArrowDown: at + 1, ArrowLeft: at - 1, ArrowUp: at - 1, Home: 0, End: order.length - 1 }[event.key];
            if (to === undefined) return;
            event.preventDefault();
            const next = order[Math.max(0, Math.min(order.length - 1, to))];
            dots.selectAll("circle").filter((d) => d.i === next).node().focus();
          })
          .call((c) => c.append("title")))
        .order()
        .attr("cx", (t) => t.xy[0])
        .attr("cy", (t) => t.xy[1])
        .attr("tabindex", (t) => (t.i === stop ? 0 : -1)) // roving tabindex: one tab stop for the whole map
        .attr("r", (t) => Math.max(2, radius(counts.get(t.i)))) // minimum radius keeps one-record circles visible
        .classed("selected", (t) => state.territory === t.i)
        .attr("aria-pressed", (t) => String(state.territory === t.i))
        .attr("aria-label", (t) => label(t, counts.get(t.i)))
        .select("title")
        .text((t) => label(t, counts.get(t.i)));
      const f = shown.find((t) => t.i === focused);
      if (f) moveRing(f, Math.max(2, radius(counts.get(f.i))));
      else ring.attr("display", "none");
    },
  };
}
