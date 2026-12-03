import { countBy } from "./state.js";

// Bar chart of records per year under every filter except the year range. Brushing sets the range;
// double-clicking clears it. update() moves the brush to match the state without calling onBrush.
export function createTimeline(el, { minYear, maxYear, onBrush }) {
  const d3 = window.d3;
  const width = 960;
  const height = 150;
  const m = { top: 8, right: 8, bottom: 22, left: 44 };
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
    .call(d3.axisBottom(x).ticks(14).tickFormat(d3.format("d")));
  const brush = d3.brushX()
    .extent([[m.left, m.top], [width - m.right, height - m.bottom]])
    .on("end", (event) => {
      if (!event.sourceEvent) return; // moved by update(), not by the reader
      if (!event.selection) {
        onBrush(null, null);
        return;
      }
      const [a, b] = event.selection.map(x.invert);
      const from = Math.max(minYear, Math.round(a));
      const to = Math.min(maxYear, Math.max(from, Math.round(b) - 1));
      onBrush(from, to);
    });
  const gBrush = svg.append("g").attr("class", "brush").call(brush);
  gBrush.on("dblclick", () => onBrush(null, null));
  const barWidth = Math.max(1, x(minYear + 1) - x(minYear) - 0.4);

  return {
    update({ data, idxNoYears, state }) {
      const counts = countBy(data.year, idxNoYears);
      const value = (yr) => counts.get(yr) || 0;
      y.domain([0, d3.max(years, value) || 1]).nice();
      yAxis.call(d3.axisLeft(y).ticks(4).tickFormat(d3.format("~s")));
      bars.selectAll("rect").data(years).join("rect")
        .attr("x", (yr) => x(yr))
        .attr("width", barWidth)
        .attr("y", (yr) => y(value(yr)))
        .attr("height", (yr) => y(0) - y(value(yr)))
        .classed("out", (yr) => (state.from !== null && yr < state.from) || (state.to !== null && yr > state.to));
      const selection = state.from === null && state.to === null
        ? null
        : [x(state.from ?? minYear), x((state.to ?? maxYear) + 1)];
      gBrush.call(brush.move, selection);
    },
  };
}
