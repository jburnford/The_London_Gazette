import { countBy } from "./state.js";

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
  if (!land) {
    const note = document.createElement("p");
    note.className = "error";
    note.textContent = "The land outline couldn't be loaded, so the circles are drawn without it.";
    el.append(note);
  }
  const svg = d3.select(el).append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "group")
    .attr("aria-label", "Map of territories; each circle is sized by its number of records");
  svg.append("path").attr("class", "sphere").attr("d", path({ type: "Sphere" }));
  if (land) svg.append("path").attr("class", "land").attr("d", path(window.topojson.feature(land, land.objects.land)));
  const placed = territories
    .map((t, i) => ({ ...t, i }))
    .filter((t) => t.lat !== null && t.lon !== null)
    .map((t) => ({ ...t, xy: projection([t.lon, t.lat]) }));
  const radius = d3.scaleSqrt().range([0, maxR]);
  const dots = svg.append("g").attr("class", "dots");
  const label = (t, n) => `${t.label}: ${n.toLocaleString()} ${n === 1 ? "record" : "records"}`;

  return {
    update({ data, idxNoTerritory, state }) {
      const counts = countBy(data.terr, idxNoTerritory);
      radius.domain([0, d3.max(placed, (t) => counts.get(t.i) || 0) || 1]);
      const shown = placed
        .filter((t) => counts.get(t.i))
        // small circles drawn last, on top; the selected one last of all. order() reorders in place,
        // so a focused circle keeps keyboard focus.
        .sort((a, b) => (state.territory === a.i) - (state.territory === b.i) || counts.get(b.i) - counts.get(a.i));
      dots.selectAll("circle")
        .data(shown, (t) => t.i)
        .join((enter) => enter.append("circle")
          .attr("tabindex", 0)
          .attr("role", "button")
          .on("click", (_, t) => onSelect(t.i))
          .on("keydown", (event, t) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault(); // Space would otherwise scroll the page
              onSelect(t.i); // same toggle as a click
            }
          })
          .call((c) => c.append("title")))
        .order()
        .attr("cx", (t) => t.xy[0])
        .attr("cy", (t) => t.xy[1])
        .attr("r", (t) => Math.max(2, radius(counts.get(t.i))))
        .classed("selected", (t) => state.territory === t.i)
        .attr("aria-pressed", (t) => String(state.territory === t.i))
        .attr("aria-label", (t) => label(t, counts.get(t.i)))
        .select("title")
        .text((t) => label(t, counts.get(t.i)));
    },
  };
}
