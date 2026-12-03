"""Date-aware grounding of Gazette territories to the British Empire territorial-evolution graph
(empire-evolution/data/qid_manifest.tsv: period-specific colony_id with established_year / end_date / QID).

resolve(printed, label, qid, iso_date) -> {"colony_id", "ee_name", "ee_qid", "ee_years"} or None

Candidates are manifest rows whose name or canonical name matches the printed territory or the
KG label (normalised), or whose QID equals the KG QID; the row whose date range contains the
appointment date wins (ties -> narrowest range). If no row's range contains the date, the nearest
range is returned with "date_mismatch": True, so it can be reviewed rather than silently dropped.
"""
import csv, os, re
MANIFEST = os.environ.get("GAZ_TERRITORY_MANIFEST", os.path.expanduser("~/Documents/ceylon/empire-evolution/data/qid_manifest.tsv"))

def _n(s):
    s = (s or "").lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b(?:the|colony|colonies|of|island|islands|province|settlement|settlements|protectorate|territory|presidency|crown|british|and|dominion|company|state)\b", " ", s)
    s = s.replace("barbadoes", "barbados").replace("diemens", "diemen")
    return re.sub(r"[^a-z]+", " ", s).strip()

ROWS = []
if os.path.exists(MANIFEST):
    for r in csv.DictReader(open(MANIFEST), delimiter="\t"):
        try: y0 = int(r["established_year"]) if r["established_year"] else None
        except ValueError: y0 = None
        m = re.match(r"(\d{4})", r.get("end_date") or "")
        y1 = int(m.group(1)) if m else None
        if y0 is None:  # fall back to the years encoded in colony_id, e.g. minorca_first_1708_1756
            ys = re.findall(r"(\d{4})", r["colony_id"])
            if len(ys) >= 2: y0, y1 = int(ys[-2]), int(ys[-1])
        if y1 is None:
            ys = re.findall(r"(\d{4})", r["colony_id"])
            if len(ys) >= 2: y1 = int(ys[-1])
        ROWS.append({"id": r["colony_id"], "names": {_n(r["name"]), _n(r["canonical_name"])} - {""},
                     "qid": r["wikidata_id"] or None, "y0": y0, "y1": y1, "type": r["colony_type"],
                     "label": r["canonical_name"] or r["name"]})


def resolve(printed, label, qid, iso_date):
    if not ROWS or not (printed or label):
        return None
    year = int(iso_date[:4]) if iso_date else None
    keys = {_n(printed), _n(label)} - {""}
    by_name = [r for r in ROWS if keys & r["names"]]
    cands = by_name or [r for r in ROWS if qid and r["qid"] == qid]
    return choose_period(cands, keys, year, exact=True)


def resolve_legacy(printed, label, qid, iso_date):
    """Historical candidate selection used by frozen parsers through v1.0."""
    if not ROWS or not (printed or label):
        return None
    keys = {_n(printed), _n(label)} - {""}
    year = int(iso_date[:4]) if iso_date else None
    cands = [r for r in ROWS if (keys & r["names"]) or (qid and r["qid"] == qid)
             or any(k and any(k == nm or (len(k) > 5 and (k in nm.split(" ") or nm.startswith(k + " "))) for nm in r["names"]) for k in keys)]
    return choose_period(cands, keys, year, exact=False)


def choose_period(cands, keys, year, exact):
    if r_ := [r for r in cands if r["type"] != "Princely State"]:
        cands = r_
    if not cands:
        return None
    def inside(r):
        return year is not None and (r["y0"] is None or r["y0"] <= year) and (r["y1"] is None or year <= r["y1"])
    ins = [r for r in cands if inside(r)]
    if ins:
        def rank(r):
            return ((r["y1"] or 2100) - (r["y0"] or 1500), 0 if keys & r["names"] else 1)
        best = min(ins, key=rank)
        if exact and sum(rank(r) == rank(best) for r in ins) > 1:
            return None
        mismatch = False
    elif year is not None:
        best = min(cands, key=lambda r: min(abs(year - (r["y0"] or year)), abs(year - (r["y1"] or year))))
        mismatch = True
    else:
        best, mismatch = cands[0], False
    return {"colony_id": best["id"], "ee_name": best["label"], "ee_qid": best["qid"],
            "ee_years": f"{best['y0']}-{best['y1']}", "date_mismatch": mismatch}


if __name__ == "__main__":
    for t in [("Minorca", "Minorca", None, "1760-03-01"), ("Minorca", "Minorca", None, "1800-01-01"),
              ("Island of Jamaica", "Jamaica", "Q2526023", "1848-12-01"), ("Quebec", "Quebec", "Q176", "1786-05-05"),
              ("Van Diemen's Land", "Tasmania", "Q5148519", "1830-01-01"), ("Lower Canada", "Lower Canada", None, "1820-01-01"),
              ("Cape of Good Hope", "Cape Colony", "Q370736", "1848-12-01"), ("Gold Coast", "British Gold Coast", "Q503623", "1848-12-01"),
              ("Massachusets Bay", "Massachusetts Bay", None, "1760-01-01"), ("Straits Settlements", "Straits Settlements", "Q376178", "1897-05-22")]:
        print(t[0], t[3][:4], "->", resolve(*t))
