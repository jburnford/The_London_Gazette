"""Draw a denser held-out supplement ("test3") for parser v0.9, without using the parser.

test2 (make_sample_test2.py) gave only 29 imperial records in 200 notices. test3 samples notices the step-0
classifier typed state_appointment (independent of the parser) that contain a generic imperial word, 25 per
era, excluding dev, test and test2. It measures accuracy where most appointments are; it does not cover
imperial appointments in notices of other types (military lists, honours lists, news), which test2's random
stratum samples.

Filter: kind == "notice", type == "state_appointment", text <= 5,000 characters, "pleased|appointed|appointment",
and a generic imperial word. Seed 2027. Writes eval/test3_notices.json and eval/test3_part{1..4}.txt.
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
SEEN = {n["id"] for s in ("dev", "test", "test2") for n in json.load(open(f"{HERE}/{s}_notices.json"))}


def scan(path):
    out = []
    for l in gzip.open(path, "rt"):
        n = json.loads(l)
        if n["kind"] != "notice" or n.get("type") != "state_appointment" or len(n["text"]) > 5000 or n["id"] in SEEN or not PRE.search(n["text"]):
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
    rng = random.Random(2027)
    pick = {}
    for era in QUOTA_A:
        a = sorted(i for i, e, _ in pop if e == era)
        b = sorted(i for i, e, imp in pop if e == era and imp)
        for i in rng.sample(b, min(25, len(b))): pick[i] = "C"
        print(f"{era}: population {len(a):,} (imperial-word {len(b):,})")
    with Pool(8) as pool:
        got = [n for r in pool.map(fetch, [(f, set(pick)) for f in files]) for n in r]
    notices = [{"id": n["id"], "issue": int(n["issue"]), "date": n["date"], "year": int(n["year"]), "text": n["text"],
                "stratum": pick[n["id"]]} for n in got]
    rng.shuffle(notices)          # strata mixed, so annotators cannot tell which is which
    json.dump(notices, open(f"{HERE}/test3_notices.json", "w"), ensure_ascii=False, indent=0)
    for k in range(4):
        with open(f"{HERE}/test3_part{k + 1}.txt", "w") as fo:
            for n in notices[k::4]:
                fo.write(f"########## NOTICE {n['id']} | published {n['date']}\n{n['text']}\n\n")
    print(len(notices), "notices written")
