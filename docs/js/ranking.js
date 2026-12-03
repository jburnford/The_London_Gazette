import { countBy, topTerritories } from "./state.js";

function span(className, text) {
  const s = document.createElement("span");
  s.className = className;
  if (text !== undefined) s.textContent = text;
  return s;
}

// The top k territories under every filter except territory, a muted "No territory" bar, and the selected
// territory if it is not already listed. Each bar is a button that selects (or clears) its territory.
export function createRanking(el, { territories, onSelect, k = 15 }) {
  return {
    update({ data, idxNoTerritory, state }) {
      const counts = countBy(data.terr, idxNoTerritory);
      const items = topTerritories(counts, k).map(({ terr, count }) => ({ terr, count, label: territories[terr].label }));
      const none = counts.get(-1) || 0;
      if (none) items.push({ terr: -1, count: none, label: "No territory", muted: true });
      const selected = state.territory;
      if (selected !== null && !items.some((it) => it.terr === selected)) {
        items.push({
          terr: selected,
          count: counts.get(selected) || 0,
          label: selected === -1 ? "No territory" : territories[selected].label,
          muted: selected === -1,
        });
      }
      // replaceChildren() below destroys the focused button, so remember it and refocus its replacement.
      const active = el.contains(document.activeElement) ? document.activeElement.closest("button") : null;
      const focusTerr = active ? Number(active.dataset.terr) : null;
      const max = Math.max(1, ...items.filter((it) => it.terr !== -1).map((it) => it.count)); // "No territory" is excluded from the scale
      el.replaceChildren(...items.map((it) => {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.terr = String(it.terr);
        button.className = `rank${it.muted ? " muted" : ""}${it.terr === selected ? " selected" : ""}`;
        button.setAttribute("aria-pressed", String(it.terr === selected));
        button.title = it.label; // the visible label may be truncated
        button.setAttribute("aria-label", `${it.label}: ${it.count.toLocaleString()} ${it.count === 1 ? "record" : "records"}`);
        const track = span("rank-track");
        const bar = span("rank-bar");
        bar.style.width = `${Math.min(100, (100 * it.count) / max)}%`;
        track.append(bar);
        button.append(span("rank-label", it.label), track, span("rank-count", it.count.toLocaleString()));
        button.addEventListener("click", () => onSelect(it.terr));
        const li = document.createElement("li");
        li.append(button);
        return li;
      }));
      if (active) (el.querySelector(`button[data-terr="${focusTerr}"]`) || el.querySelector("button"))?.focus();
    },
  };
}
