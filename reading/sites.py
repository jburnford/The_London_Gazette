"""Manifest loading, periods, addresses and issue neighbours for the reading edition."""
import csv
from pathlib import Path

PERIODS = [(1665, 1799), (1800, 1839), (1840, 1859), (1860, 1869), (1870, 1879),
           (1880, 1889), (1890, 1899), (1900, 1909), (1910, 1925)]
LAST_YEAR = 1925
HUB = "The_London_Gazette"
SITE_PREFIX = "the_london_gazette"
SEARCH_SUFFIX = "_search"

_INT_FIELDS = ("issue", "year", "scan_pages", "last_printed_page", "md_bytes")


def period_site(year):
    for start, end in PERIODS:
        if start <= year <= end:
            return f"{SITE_PREFIX}_{start}_{end}"
    raise ValueError(f"year {year} is outside every period")


def issue_url(issue, year):
    return f"/{period_site(year)}/issues/{issue}.html"


def load_manifest(ocr_root):
    path = Path(ocr_root) / "manifest" / "issues.tsv"
    rows, seen = [], set()
    with open(path, newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f, delimiter="\t"):
            row = dict(raw)
            for k in _INT_FIELDS:
                row[k] = int(row[k])
            if row["year"] > LAST_YEAR:
                continue
            if row["issue"] in seen:
                raise ValueError(f"issue {row['issue']} appears more than once")
            seen.add(row["issue"])
            try:
                row["site"] = period_site(row["year"])
            except ValueError as e:
                raise ValueError(f"issue {row['issue']}: {e}") from None
            row["url"] = issue_url(row["issue"], row["year"])
            rows.append(row)
    rows.sort(key=lambda r: r["issue"])
    return rows


def neighbours(rows):
    """Map issue number -> (previous row or None, next row or None), by issue number."""
    ordered = sorted(rows, key=lambda r: r["issue"])
    out = {}
    for i, r in enumerate(ordered):
        out[r["issue"]] = (ordered[i - 1] if i else None,
                           ordered[i + 1] if i + 1 < len(ordered) else None)
    return out


def period_rows(rows):
    """Group rows by site, in period order; every period is present."""
    groups = {period_site(s): [] for s, _ in PERIODS}
    for r in rows:
        groups[r["site"]].append(r)
    return groups
