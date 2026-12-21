// Pure helpers for the issue archive page (no DOM), so they can be tested with node --test.

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

// issues.json is columnar: {issue: [...], date: ["1850-03-09", ...], pages: [...], n: [...]}, in issue order.
export function decodeIssues(raw) {
  const len = raw.issue?.length;
  for (const key of ["issue", "date", "pages", "n"]) {
    if (!Array.isArray(raw[key]) || raw[key].length !== len) throw new Error(`issues.json: bad column ${key}`);
  }
  return { ...raw, year: raw.date.map((d) => Number(d.slice(0, 4))) };
}

// Years as printed, ascending.
export const issueYears = (issues) => [...new Set(issues.year)].sort((a, b) => a - b);

// Indices of the issues printed in `year`, in issue order.
export function issuesInYear(issues, year) {
  const out = [];
  issues.year.forEach((y, i) => { if (y === year) out.push(i); });
  return out;
}

// Consecutive runs of the same printed month, in issue order. Before 1752 the year began on 25 March, so a
// printed year can run November, December, January, February, March.
export function monthRuns(issues, indices) {
  const runs = [];
  for (const i of indices) {
    const month = MONTHS[Number(issues.date[i].slice(5, 7)) - 1];
    if (runs.length && runs.at(-1).month === month) runs.at(-1).indices.push(i);
    else runs.push({ month, indices: [i] });
  }
  return runs;
}

// Index of issue number `n` (issues are sorted by number), or -1.
export function findIssue(issues, n) {
  let lo = 0;
  let hi = issues.issue.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (issues.issue[mid] === n) return mid;
    if (issues.issue[mid] < n) lo = mid + 1;
    else hi = mid - 1;
  }
  return -1;
}

// "1850-03-09" -> "9 March 1850"
export function longDate(iso) {
  const [y, m, d] = iso.split("-");
  return `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}`;
}

// Reading-edition page for an issue printed in `year`, or null when the year is past reading.last_year or in no
// period. `reading` is the parsed data/reading.json: {last_year, periods: [[start, end], ...], site_prefix}.
export function readingURL(issue, year, reading) {
  if (!reading || !Number.isInteger(year) || year > reading.last_year) return null;
  const period = reading.periods.find(([start, end]) => year >= start && year <= end);
  if (!period) return null;
  return `/${reading.site_prefix}_${period[0]}_${period[1]}/issues/${issue}.html`;
}
