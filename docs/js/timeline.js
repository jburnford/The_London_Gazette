import { countBy } from "./state.js";

// Bar chart of records per year under every filter except the year range. Brushing sets the range;
// double-clicking clears it. update() moves the brush to match the state without calling onBrush.
export function createTimeline(el, { minYear, maxYear, onBrush }) {
  const d3 = window.d3;
  const width = 960;
  const height = 150;
  const m = { top: 8, right: 20, bottom: 22, left: 44 };
  let shown = { from: null, to: null }; // range last drawn, to skip no-op clears
  const clear = () => {
    if (shown.from !== null || shown.to !== null) onBrush(null, null);
  };
  const years = d3.range(minYear, maxYear + 1);
  const x = d3.scaleLinear().domain([minYear, maxYear + 1]).range([m.left, width - m.right]);
  const y = d3.scaleLinear().range([height - m.bottom, m.top]);
  const svg = d3.select(el).append("svg")
    .attr("viewBox", `0 0 ${width} ${height}`)
    .attr("role", "img")
    .attr("aria-label", "Bar chart of records per year");
  const bars = svg.append("g").attr("class", "bars");
  const yAxis = svg.append("g").attr("class", "axis").attr("transform", `translate(${m.left},0)`);
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${height - m.bottom})`)
    .call(d3.axisBottom(x).ticks(el.clientWidth > 0 && el.clientWidth < 600 ? 6 : 14).tickFormat(d3.format("d")));
  const brush = d3.brushX()
    .extent([[m.left, m.top], [width - m.right, height - m.bottom]])
    .on("end", (event) => {
      if (!event.sourceEvent) return; // moved by update(), not by the reader
      if (!event.selection) {
        clear();
        return;
      }
      const [a, b] = event.selection.map(x.invert);
      const from = Math.min(maxYear, Math.max(minYear, Math.round(a)));
      const to = Math.min(maxYear, Math.max(from, Math.round(b) - 1));
      onBrush(from, to);
    });
  const gBrush = svg.append("g").attr("class", "brush").call(brush);
  gBrush.on("dblclick", clear);
  const barWidth = Math.max(1, x(minYear + 1) - x(minYear) - 0.4);

  return {
    update({ data, idxNoYears, state }) {
      shown = { from: state.from, to: state.to };
      const counts = countBy(data.year, idxNoYears);
      const value = (yr) => counts.get(yr) || 0;
      const max = d3.max(years, value) || 1;
      y.domain([0, max]).nice();
      yAxis.call(d3.axisLeft(y).ticks(Math.min(4, max)).tickFormat((v) => (Number.isInteger(v) ? d3.format(",d")(v) : "")));
      bars.selectAll("rect").data(years).join("rect")
        .attr("x", (yr) => x(yr))
        .attr("width", barWidth)
        .attr("y", (yr) => y(value(yr)))
        .attr("height", (yr) => y(0) - y(value(yr)))
        .classed("out", (yr) => (state.from !== null && yr < state.from) || (state.to !== null && yr > state.to));
      const peak = years.reduce((best, yr) => (value(yr) > value(best) ? yr : best), minYear);
      svg.attr("aria-label", value(peak) === 0
        ? `Records per year, ${minYear}–${maxYear}; no records match the filters`
        : `Records per year, ${minYear}–${maxYear}; most in ${peak} (${value(peak).toLocaleString()})`);
      const selection = state.from === null && state.to === null
        ? null
        : [x(state.from ?? minYear), x((state.to ?? maxYear) + 1)];
      gBrush.call(brush.move, selection);
    },
  };
}
