import { decadeOf, issueURL } from "./data.js";

const PAGE_SIZE = 50;
const LINK_LABELS = { linked: "Linked", possible: "Possible", unlinked: "Unlinked" };

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

// Paged table of the filtered records (records.json is already in date order). Selecting a row opens a detail
// row with the verbatim Gazette text, loaded per decade on demand.
export function createTable(table, pager, sortButton, { territories, loadEvidence }) {
  const tbody = table.querySelector("tbody");
  const status = el("span", "page-status");
  const prev = el("button", null, "Previous");
  const next = el("button", null, "Next");
  prev.type = "button";
  next.type = "button";
  pager.replaceChildren(prev, status, next);
  let data = null;
  let rows = [];
  let page = 0;
  let newestFirst = false;

  prev.addEventListener("click", () => {
    if (page > 0) { page -= 1; draw(); }
  });
  next.addEventListener("click", () => {
    if ((page + 1) * PAGE_SIZE < rows.length) { page += 1; draw(); }
  });
  sortButton.addEventListener("click", () => {
    newestFirst = !newestFirst;
    sortButton.textContent = newestFirst ? "Newest first" : "Oldest first";
    sortButton.setAttribute("aria-pressed", String(newestFirst));
    page = 0;
    draw();
  });

  function territoryCell(i) {
    const t = data.terr[i];
    return t === -1 ? el("td", "printed", data.terrPrinted[i] || "") : el("td", null, territories[t].label);
  }

  function fillDetail(td, i, ev) {
    td.replaceChildren();
    if (!ev) {
      td.textContent = "No Gazette text was found for this record.";
      return;
    }
    td.append(el("blockquote", "evidence", ev.evidence || ""));
    const facts = [
      data.codes.basis[data.basis[i]] === "dateline"
        ? `Date from the notice's dateline: ${data.date[i]}.`
        : `The notice has no dateline; ${data.date[i]} is the issue date.`,
    ];
    if (ev.predecessor) facts.push(`In succession to ${ev.predecessor}.`);
    if (ev.period) facts.push(`Territory at this date: ${ev.period}.`);
    for (const f of facts) td.append(el("p", "facts", f));
    const source = el("p", "facts", `Issue ${ev.issue} · notice ${ev.notice_id} · `);
    const a = el("a", null, "View the issue on thegazette.co.uk");
    a.href = issueURL(ev.issue);
    a.target = "_blank";
    a.rel = "noopener";
    source.append(a);
    td.append(source);
  }

  function toggle(tr, button, i) {
    if (button.getAttribute("aria-expanded") === "true") {
      tr.nextElementSibling?.remove();
      button.setAttribute("aria-expanded", "false");
      return;
    }
    button.setAttribute("aria-expanded", "true");
    const detail = el("tr", "detail");
    const td = el("td", null, "Loading the Gazette text…");
    td.colSpan = 6;
    detail.append(td);
    tr.after(detail);
    loadEvidence(decadeOf(data.year[i]))
      .then((ev) => fillDetail(td, i, ev[data.id[i]]))
      .catch((e) => {
        td.textContent = `${e.message}. Close this row and open it again to retry.`;
        td.classList.add("error");
      });
  }

  function rowFor(i) {
    const tr = el("tr", "rec");
    const toggleButton = el("button", "row-toggle", data.date[i]);
    toggleButton.type = "button";
    toggleButton.setAttribute("aria-expanded", "false");
    const dateCell = el("td", "date");
    dateCell.append(toggleButton);
    const link = data.link[i] === -1 ? "—" : LINK_LABELS[data.codes.link[data.link[i]]];
    tr.append(
      dateCell,
      el("td", null, data.name[i]),
      el("td", null, data.office[i]),
      territoryCell(i),
      el("td", null, data.codes.kind[data.kind[i]]),
      el("td", null, link),
    );
    toggleButton.addEventListener("click", () => toggle(tr, toggleButton, i));
    tr.addEventListener("click", (e) => {
      if (!e.target.closest("button")) toggle(tr, toggleButton, i); // mouse convenience; the button is the keyboard route
    });
    return tr;
  }

  function draw() {
    const ordered = newestFirst ? [...rows].reverse() : rows;
    const start = page * PAGE_SIZE;
    const end = Math.min(rows.length, start + PAGE_SIZE);
    tbody.replaceChildren(...ordered.slice(start, end).map(rowFor));
    status.textContent = rows.length
      ? `${(start + 1).toLocaleString()}–${end.toLocaleString()} of ${rows.length.toLocaleString()}`
      : "No records match these filters.";
    prev.disabled = page === 0;
    next.disabled = end >= rows.length;
  }

  return {
    update(view) {
      data = view.data;
      rows = view.idx;
      page = 0;
      draw();
    },
  };
}
