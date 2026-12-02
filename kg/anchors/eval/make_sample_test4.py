"""Draw a fresh held-out test set ("test4") for parser v1.0, without using the parser.

Parser v1.0 was frozen first (parse_colonial.frozen_v1.0.py with territories_frozen_v1_0.py). Excludes every
dev, test, test2 and test3 notice. Two strata (seed 2028), mixed together for annotation:
  A  random: 25 notices per era with kind == "notice", text <= 5,000 characters and "pleas|appoint"
     (also catches pleaſed / pleas'd); the unbiased stratum.
  C  dense: 25 per era typed state_appointment by the step-0 classifier and containing a generic imperial
     word, as test3; most appointments are here.
Writes eval/test4_notices.json and eval/test4_part{1..4}.txt.
"""
import glob, gzip, json, os, random, re
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
PRE = re.compile(r"plea[sſ]|appoint", re.I)
IMP = re.compile(r"\b(?:colony|colonies|colonial|island|islands|settlements?|governor|lieutenant[- ]governor|"
                 r"council|india|indies|province|protectorate|dominion|plantations?)\b", re.I)
ERA = lambda y: "1700-1799" if y < 1800 else "1800-1861" if y < 1862 else "1862-1913" if y < 1914 else "1914-1960"
SEEN = {n["id"] for s in ("dev", "test", "test2", "test3") for n in json.load(open(f"{HERE}/{s}_notices.json"))}


def scan(path):
    out = []
    for l in gzip.open(path, "rt"):
        n = json.loads(l)
        if n["kind"] != "notice" or len(n["text"]) > 5000 or n["id"] in SEEN or not PRE.search(n["text"]): continue
        y = int(n["year"])
        if 1700 <= y <= 1960:
            out.append((n["id"], ERA(y), n.get("type") == "state_appointment" and bool(IMP.search(n["text"]))))
    return out


def fetch(args):
    path, ids = args
    return [n for n in map(json.loads, gzip.open(path, "rt")) if n["id"] in ids]


if __name__ == "__main__":
    files = sorted(glob.glob("/mnt/data/gazette/kg_notices/notices_*.jsonl.gz"))
    with Pool(8) as pool:
        pop = [x for r in pool.map(scan, files) for x in r]
    rng = random.Random(2028)
    pick = {}
    for era in ("1700-1799", "1800-1861", "1862-1913", "1914-1960"):
        a = sorted(i for i, e, _ in pop if e == era)
        for i in rng.sample(a, 25): pick[i] = "A"
        c = sorted(i for i, e, d in pop if e == era and d and i not in pick)
        for i in rng.sample(c, 25): pick[i] = "C"
        print(f"{era}: population {len(a):,}, dense {len(c):,}")
    with Pool(8) as pool:
        got = [n for r in pool.map(fetch, [(f, set(pick)) for f in files]) for n in r]
    notices = [{"id": n["id"], "issue": int(n["issue"]), "date": n["date"], "year": int(n["year"]), "text": n["text"],
                "stratum": pick[n["id"]]} for n in got]
    rng.shuffle(notices)
    json.dump(notices, open(f"{HERE}/test4_notices.json", "w"), ensure_ascii=False, indent=0)
    for k in range(4):
        with open(f"{HERE}/test4_part{k + 1}.txt", "w") as fo:
            for n in notices[k::4]:
                fo.write(f"########## NOTICE {n['id']} | published {n['date']}\n{n['text']}\n\n")
    print(len(notices), "notices written")
