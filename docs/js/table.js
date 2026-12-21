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
export function createTable(table, pager, sortButton, { territories, loadEvidence, readURL = () => null }) {
  const tbody = table.querySelector("tbody");
  const status = el("span", "page-status");
  status.setAttribute("aria-live", "polite");
  const prev = el("button", null, "Previous");
  const next = el("button", null, "Next");
  prev.setAttribute("aria-label", "Previous page");
  next.setAttribute("aria-label", "Next page");
  prev.type = "button";
  next.type = "button";
  pager.replaceChildren(prev, status, next);
  let data = null;
  let rows = [];
  let page = 0;
  let newestFirst = false;

  prev.addEventListener("click", () => {
    if (page > 0) { page -= 1; draw(); scrollToTable(); }
  });
  next.addEventListener("click", () => {
    if ((page + 1) * PAGE_SIZE < rows.length) { page += 1; draw(); scrollToTable(); }
  });
  sortButton.addEventListener("click", () => {
    newestFirst = !newestFirst;
    sortButton.textContent = newestFirst ? "Newest first" : "Oldest first";
    sortButton.setAttribute("aria-pressed", String(newestFirst));
    page = 0;
    draw();
  });

  function scrollToTable() {
    if (table.getBoundingClientRect().top < 0) table.scrollIntoView({ block: "start" });
  }

  function territoryCell(i) {
    const t = data.terr[i];
    return t === -1 ? el("td", "printed", data.terrPrinted[i] || "") : el("td", null, territories[t].label);
  }

  function fillDetail(body, i, ev) {
    body.replaceChildren();
    body.removeAttribute("role");
    if (!ev) {
      body.setAttribute("role", "status");
      body.textContent = "No Gazette text was found for this record.";
      return;
    }
    body.append(el("blockquote", "evidence", ev.evidence || ""));
    const facts = [
      data.codes.basis[data.basis[i]] === "dateline"
        ? `Date from the notice's dateline: ${data.date[i]}.`
        : `The notice has no dateline; ${data.date[i]} is the issue date.`,
    ];
    if (ev.predecessor) facts.push(`In succession to ${ev.predecessor}.`);
    if (ev.period) facts.push(`Territory at this date: ${ev.period}.`);
    for (const f of facts) body.append(el("p", "facts", f));
    const source = el("p", "facts", `Notice ${ev.notice_id} · `);
    const a = el("a", null, `Issue ${ev.issue} on thegazette.co.uk (PDF)`);
    a.title = "Opens the issue as a PDF on thegazette.co.uk";
    a.href = issueURL(ev.issue);
    a.target = "_blank";
    a.rel = "noopener";
    source.append(a);
    const readHref = readURL(ev.issue);
    if (readHref) {
      const read = el("a", null, "Read the issue");
      read.href = readHref;
      read.title = "Opens the issue's reading page";
      source.append(" · ", read);
    }
    body.append(source);
  }

  function toggleLabel(i, expanded) {
    const who = data.name[i] || data.office[i] || "record";
    return `${data.date[i]}, ${who}: ${expanded ? "hide" : "show"} Gazette text`;
  }

  function toggle(tr, button, i) {
    if (button.getAttribute("aria-expanded") === "true") {
      tr.nextElementSibling?.remove();
      button.setAttribute("aria-expanded", "false");
      button.setAttribute("aria-label", toggleLabel(i, false));
      return;
    }
    if (getSelection().toString() && button !== document.activeElement) return;
    button.setAttribute("aria-expanded", "true");
    button.setAttribute("aria-label", toggleLabel(i, true));
    const detail = el("tr", "detail");
    detail.id = `detail-${i}`;
    button.setAttribute("aria-controls", detail.id);
    const cell = el("td");
    const body = el("div", "detail-body", "Loading the Gazette text…");
    body.setAttribute("role", "status");
    cell.colSpan = 6;
    cell.append(body);
    detail.append(cell);
    tr.after(detail);
    loadEvidence(decadeOf(data.year[i]))
      .then((ev) => fillDetail(body, i, ev[data.id[i]]))
      .catch((e) => {
        body.textContent = `${e.message}. Close this row and open it again to retry.`;
        body.setAttribute("role", "status");
        body.classList.add("error");
      });
  }

  function rowFor(i) {
    const tr = el("tr", "rec");
    const toggleButton = el("button", "row-toggle", data.date[i]);
    toggleButton.type = "button";
    toggleButton.setAttribute("aria-expanded", "false");
    toggleButton.setAttribute("aria-label", toggleLabel(i, false));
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
      if (!e.target.closest("button, a") && !getSelection().toString()) toggle(tr, toggleButton, i); // mouse convenience; the button is the keyboard route
    });
    return tr;
  }

  function draw() {
    const at = (k) => rows[newestFirst ? rows.length - 1 - k : k];
    const start = page * PAGE_SIZE;
    const end = Math.min(rows.length, start + PAGE_SIZE);
    const shown = [];
    for (let k = start; k < end; k++) shown.push(rowFor(at(k)));
    tbody.replaceChildren(...shown);
    status.textContent = rows.length
      ? `${(start + 1).toLocaleString()}–${end.toLocaleString()} of ${rows.length.toLocaleString()}`
      : "No records match these filters.";
    const focused = document.activeElement;
    const prevOff = page === 0;
    const nextOff = end >= rows.length;
    // Enable first, so focus can move to the other button before the focused one is disabled.
    if (!prevOff) prev.disabled = false;
    if (!nextOff) next.disabled = false;
    if (focused === prev && prevOff && !nextOff) next.focus();
    else if (focused === next && nextOff && !prevOff) prev.focus();
    prev.disabled = prevOff;
    next.disabled = nextOff;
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
