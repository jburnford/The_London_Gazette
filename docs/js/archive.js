import { fetchJSON, issueURL } from "./data.js";
import { decodeIssues, issueYears, issuesInYear, monthRuns, findIssue, longDate, readingURL } from "./archive-data.js";

const $ = (id) => document.getElementById(id);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function showError(message) {
  const box = $("error");
  box.textContent = message;
  box.hidden = false;
}

let issues;
let reading = null;
let years;

function showYear(year, highlight = -1) {
  const list = $("issues");
  const indices = issuesInYear(issues, year);
  $("year").value = String(year);
  const pos = years.indexOf(year);
  $("prev-year").disabled = pos <= 0;
  $("next-year").disabled = pos >= years.length - 1;
  const records = indices.reduce((sum, i) => sum + issues.n[i], 0);
  $("year-summary").textContent = `${year}: ${indices.length.toLocaleString()} ${indices.length === 1 ? "issue" : "issues"}`
    + (records ? `, ${records.toLocaleString()} appointment ${records === 1 ? "record" : "records"} in the explorer` : "");

  const parts = [];
  for (const run of monthRuns(issues, indices)) {
    const section = el("section", undefined, "month");
    section.append(el("h3", run.month));
    const table = el("table");
    const head = el("tr");
    for (const name of ["Date", "Issue", "Last page", "Records"]) {
      const th = el("th", name);
      th.scope = "col";
      head.append(th);
    }
    table.append(el("thead"), el("tbody"));
    table.tHead.append(head);
    for (const i of run.indices) {
      const tr = el("tr");
      tr.id = `issue-${issues.issue[i]}`;
      if (i === highlight) tr.className = "highlight";
      const link = el("a", `${issues.issue[i]} (PDF)`);
      link.href = issueURL(issues.issue[i]);
      link.setAttribute("aria-label", `Issue ${issues.issue[i]}, PDF on thegazette.co.uk`);
      link.target = "_blank";
      link.rel = "noopener";
      const issueCell = el("td", undefined, "nowrap");
      issueCell.append(link);
      const readHref = readingURL(issues.issue[i], issues.year[i], reading);
      if (readHref) {
        const read = el("a", "Read");
        read.href = readHref;
        read.className = "read-link";
        read.setAttribute("aria-label", `Read issue ${issues.issue[i]}`);
        issueCell.append(" · ", read);
      }
      tr.append(el("td", longDate(issues.date[i]), "nowrap"), issueCell,
        el("td", issues.pages[i].toLocaleString(), "num"),
        el("td", issues.n[i] ? issues.n[i].toLocaleString() : "—", issues.n[i] ? "num" : "num muted"));
      table.tBodies[0].append(tr);
    }
    section.append(table);
    parts.push(section);
  }
  list.replaceChildren(...parts);
}

function go(year, highlight = -1) {
  $("find-status").textContent = "";
  showYear(year, highlight);
  const hash = highlight >= 0 ? `#issue-${issues.issue[highlight]}` : `#${year}`;
  if (location.hash !== hash) history.replaceState(null, "", hash);
  if (highlight >= 0) $(`issue-${issues.issue[highlight]}`).scrollIntoView({ block: "center" });
}

// "#1850" opens a year; "#issue-21059" opens its year and highlights the issue.
function fromHash() {
  const m = location.hash.match(/^#(?:issue-(\d+)|(\d{4}))$/);
  if (m?.[1]) {
    const i = findIssue(issues, Number(m[1]));
    if (i >= 0) return go(issues.year[i], i);
  }
  if (m?.[2] && years.includes(Number(m[2]))) return go(Number(m[2]));
  return go(years[0]);
}

function bind() {
  const select = $("year");
  for (const y of years) select.append(new Option(String(y), String(y)));
  select.addEventListener("change", () => go(Number(select.value)));
  $("prev-year").addEventListener("click", () => go(years[years.indexOf(Number(select.value)) - 1]));
  $("next-year").addEventListener("click", () => go(years[years.indexOf(Number(select.value)) + 1]));
  $("find").addEventListener("submit", (e) => {
    e.preventDefault();
    const n = Number($("find-issue").value);
    const i = Number.isInteger(n) ? findIssue(issues, n) : -1;
    if (i >= 0) go(issues.year[i], i);
    else $("find-status").textContent = `There is no issue ${$("find-issue").value} in the archive.`;
  });
  window.addEventListener("hashchange", fromHash);
}

async function start() {
  try {
    issues = decodeIssues(await fetchJSON("data/issues.json"));
  } catch (e) {
    showError(e.message);
    return;
  }
  // The reading edition is optional: without reading.json the archive just has no Read links.
  reading = await fetchJSON("data/reading.json").catch(() => null);
  years = issueYears(issues);
  $("summary").textContent = `${issues.issue.length.toLocaleString()} issues, ${years[0]}–${years.at(-1)}`;
  bind();
  fromHash();
}

start();
