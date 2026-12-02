"""Draw a fresh held-out test set ("test2") for parser v0.9, without using the parser.

Population: every notice in /mnt/data/gazette/kg_notices with kind == "notice", text <= 5,000 characters,
and "pleased|appointed|appointment" in the text (the same design as the dev and test sets), excluding every
dev and test notice.

Two strata, drawn independently (seed 2026):
  A  random:   25 notices per era, as in dev/test, so the result is comparable with test v0.7.
  B  imperial: notices that also contain a generic imperial word (colony, island, governor, council,
               India, province, protectorate, ...), weighted to the eras where imperial accuracy is weakest:
               30 for 1700-1799, 30 for 1800-1861, 20 for 1862-1913, 20 for 1914-1960.
The word list is not taken from the parser, but it overlaps its vocabulary, so stratum B can miss imperial
notices without those words; stratum A has no such filter.

Writes eval/test2_notices.json and eval/test2_part{1..4}.txt (annotation cards, as dev/test).
"""
import glob, gzip, json, os, random, re
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
PRE = re.compile(r"pleased|appointed|appointment", re.I)
IMP = re.compile(r"\b(?:colony|colonies|colonial|island|islands|settlements?|governor|lieutenant[- ]governor|"
                 r"council|india|indies|province|protectorate|dominion|plantations?)\b", re.I)
ERA = lambda y: "1700-1799" if y < 1800 else "1800-1861" if y < 1862 else "1862-1913" if y < 1914 else "1914-1960"
QUOTA_A = {"1700-1799": 25, "1800-1861": 25, "1862-1913": 25, "1914-1960": 25}
QUOTA_B = {"1700-1799": 30, "1800-1861": 30, "1862-1913": 20, "1914-1960": 20}
SEEN = {n["id"] for s in ("dev", "test") for n in json.load(open(f"{HERE}/{s}_notices.json"))}


def scan(path):
    out = []
    for l in gzip.open(path, "rt"):
        n = json.loads(l)
        if n["kind"] != "notice" or len(n["text"]) > 5000 or n["id"] in SEEN or not PRE.search(n["text"]):
            continue
        y = int(n["year"])
        if 1700 <= y <= 1960:
            out.append((n["id"], ERA(y), bool(IMP.search(n["text"]))))
    return out


def fetch(args):
    path, ids = args
    return [n for n in map(json.loads, gzip.open(path, "rt")) if n["id"] in ids]


if __name__ == "__main__":
    files = sorted(glob.glob("/mnt/data/gazette/kg_notices/notices_*.jsonl.gz"))
    with Pool(8) as pool:
        pop = [x for r in pool.map(scan, files) for x in r]
    rng = random.Random(2026)
    pick = {}
    for era in QUOTA_A:
        a = sorted(i for i, e, _ in pop if e == era)
        for i in rng.sample(a, QUOTA_A[era]): pick[i] = "A"
        b = sorted(i for i, e, imp in pop if e == era and imp and i not in pick)
        for i in rng.sample(b, QUOTA_B[era]): pick[i] = "B"
        print(f"{era}: population {len(a):,} (imperial-word {len(b):,})")
    with Pool(8) as pool:
        got = [n for r in pool.map(fetch, [(f, set(pick)) for f in files]) for n in r]
    notices = [{"id": n["id"], "issue": int(n["issue"]), "date": n["date"], "year": int(n["year"]), "text": n["text"],
                "stratum": pick[n["id"]]} for n in got]
    rng.shuffle(notices)          # strata mixed, so annotators cannot tell which is which
    json.dump(notices, open(f"{HERE}/test2_notices.json", "w"), ensure_ascii=False, indent=0)
    for k in range(4):
        with open(f"{HERE}/test2_part{k + 1}.txt", "w") as fo:
            for n in notices[k::4]:
                fo.write(f"########## NOTICE {n['id']} | published {n['date']}\n{n['text']}\n\n")
    print(len(notices), "notices written")
