import { test } from "node:test";
import assert from "node:assert/strict";
import { decodeIssues, issueYears, issuesInYear, monthRuns, findIssue, longDate } from "../../docs/js/archive-data.js";

const raw = {
  issue: [14, 15, 16, 21000, 21001],
  date: ["1665-12-28", "1665-01-01", "1666-01-04", "1850-03-09", "1850-04-02"],
  pages: [2, 2, 2, 400, 410],
  n: [0, 0, 1, 3, 0],
};

test("decodeIssues adds printed years and rejects ragged columns", () => {
  assert.deepEqual(decodeIssues(raw).year, [1665, 1665, 1666, 1850, 1850]);
  assert.throws(() => decodeIssues({ ...raw, n: [0] }), /bad column n/);
});

test("years, issues in a year and month runs follow the printed dates in issue order", () => {
  const issues = decodeIssues(raw);
  assert.deepEqual(issueYears(issues), [1665, 1666, 1850]);
  const in1665 = issuesInYear(issues, 1665);
  assert.deepEqual(in1665, [0, 1]);
  assert.deepEqual(monthRuns(issues, in1665), [{ month: "December", indices: [0] }, { month: "January", indices: [1] }]);
  assert.deepEqual(monthRuns(issues, issuesInYear(issues, 1850)).map((r) => r.month), ["March", "April"]);
});

test("findIssue finds by number and returns -1 when absent", () => {
  const issues = decodeIssues(raw);
  assert.equal(findIssue(issues, 21000), 3);
  assert.equal(findIssue(issues, 14), 0);
  assert.equal(findIssue(issues, 17), -1);
});

test("longDate", () => {
  assert.equal(longDate("1850-03-09"), "9 March 1850");
});
