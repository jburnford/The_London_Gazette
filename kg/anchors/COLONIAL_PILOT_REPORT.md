# London Gazette colonial appointments — pilot report

2026-11-30 pilot; 2026-12-01 independent review and v1.0 rebuild (parser v1.0, linker v2.2, merge v1.1).

**Aim:** extract dated appointment anchors (person → office → territory → date) from the Gazette, ground the
territories in the British Empire territorial-evolution graph, and link the people to the Imperial Careers KG
(Colonial Office List 1862–1966, India Office List 1886–1947). The Gazette also takes this back before 1862.

**How accuracy was measured.** Every gold set in this report was annotated by Claude subagents working from a
written guide, never shown the code: automated, single pass, with no human check and no inter-annotator
agreement measured. They are a consistent yardstick, not a human gold standard. A human spot check of a sample
would be the next step before publication.

## December 3 audit branch

The appointment archive on this branch uses parser v1.1 and linker v2.3. A full parser run over all 31 notice shards on Spark reproduced the local rebuild byte-for-byte. Both the Spark output and the decompressed branch archive have SHA-256 `03426efd96ecdab720bfb1af32dad545df55c0c1e2a65ed970bbfafdfa470ba7`. The pilot tables following this audit describe the earlier release.

| Audit | Result |
|---|---|
| Source evidence | All 33,893 records retain their IDs. Each excerpt equals its character range in one of 16,151 original OCR notices. 5,837 excerpts changed, including reconstructed list entries and excerpts previously cut at 600 characters. |
| Territory periods | 714 assignments changed. The resolver uses exact normalised names or a matching QID. Nine consular postings in the US state of Georgia now retain their printed place without a colonial assignment. |
| Person links | The local graph reproduced the complete v2.2 link file byte-for-byte. Linker v2.3 changed 102 record statuses. Each link row records the producer version. |
| Graph merge | Of 4,128 direct record-to-person links, 2,526 attest existing KG events and 1,602 produce new career facts. Every attestation matched an existing person and event sequence, and each target received one outcome. |
| Evaluation | The 200-notice parser sample gives imperial F1 0.93 and strict F1 0.76. On the existing 120-record linker sample, 67 strong links were correct, with strong recall 0.78 and strong-plus-possible recall 0.94. These are repeat evaluations on the earlier samples. |

The following commands reproduce the branch outputs on Spark, starting from the existing notice shards. Set `GAZ_ANCHOR_DIR` and `GAZ_MERGE_DIR` to fresh directories for an independent run. The scripts use Spark's original notice, KG and territory-manifest locations by default. Other installations can set `GAZ_NOTICE_DIR`, `GAZ_KG_DIR` and `GAZ_TERRITORY_MANIFEST`.

```sh
export GAZ_ANCHOR_DIR="$(mktemp -d)"
export GAZ_MERGE_DIR="$(mktemp -d)"
python3 kg/anchors/run_colonial.py
python3 kg/anchors/link_ickg.py
python3 kg/anchors/merge_into_ickg.py
```

For archived links produced before v2.3, pass their documented version to the merger using `--legacy-linker-version v2.2`. The published Neo4j layer is maintained in the separate Imperial Careers repository.

## Pipeline (all in this folder)

| step | file | output (in `/mnt/data/gazette/`) |
|---|---|---|
| Split all 32,278 issues into 5.06M typed notices | `split_corpus.py` (uses `../step0/segment.py`, `classify.py`) | `kg_notices/notices_<decade>.jsonl.gz` |
| Parse appointment records | `parse_colonial.py` (v1.0), `run_colonial.py` | `kg_anchors/colonial_appointments.jsonl` |
| Territory → KG colony label / QID | `territories.py` | fields `territory_norm`, `territory_qid` |
| Territory → dated entity in the territorial-evolution graph | `resolve_territory.py` (reads `~/Documents/ceylon/empire-evolution/data/qid_manifest.tsv`) | field `territory_period` |
| Link appointees to the Imperial Careers KG | `link_ickg.py` (v2.2; reads `col_matching/data/{kg,iol}/graph_stage3`) | `kg_anchors/ickg_links.jsonl`, `review_date_check.csv`, `review_kg_duplicates.csv` |
| Merge into the KG as a Gazette layer | `merge_into_ickg.py` (v1.1); loader `col_matching/kg_load_gazette_neo4j.py` | `~/Documents/ceylon/col_matching/data/gazette/` |
| Parser evaluation | `eval/` (guide, samplers, gold, `score.py`) | `eval/test4_score_v1.0.txt` and earlier |
| Link evaluation | `eval_link/` (guide, samplers, gold, `score_links.py`); `eval_merge/` (cluster check) | `eval_link/test2_score_v2.2.txt` |

Frozen copies of each evaluated version are kept beside the live code: `parse_colonial.frozen_v0.9.py` (with
`territories_frozen_v0_9.py`), `parse_colonial.frozen_v1.0.py` (with `territories_frozen_v1_0.py`),
`link_ickg.frozen_v2.1.py` (v0.9 gazetteer), `link_ickg.frozen_v2.2.py` (v1.0 gazetteer),
`merge_into_ickg.frozen_v1.py` (with linker v2.1), `run_colonial.frozen_v0.9.py` (with parser v0.9). Since
2026-12-03 each frozen copy imports its own gazetteer, linker or parser rather than the live one, and `score.py`
labels gold territories with the scored parser's own gazetteer. The v0.9 score files were written before the
v1.0 scorer's stricter territory rule. Re-scoring v0.9 now reproduces their record counts exactly, but their
territory field accuracy comes out lower (test3: 0.80, not 0.86).

Each record keeps `notice_id` (issue + character offset), `pub_date`, the dateline date and the verbatim
`evidence` span. Names, offices and places stay as printed, with normalised forms added alongside.

## What the Gazette yields

33,893 appointment records (parser v1.0):

| Subtype | Records | Notes |
|---|---|---|
| Imperial | **11,966** | colonies, dominions, India, the colonial service |
| Consular | 21,048 | British consuls abroad; foreign consuls approved for British and colonial ports |
| Honours in orders of chivalry | 793 | not evaluated: too few in the samples, and the dev ones were all missed |
| Diplomatic | 86 | |

By decade (all subtypes): 11 records in 1680–1709; 10–100 per decade in the 1710s–1780s; 170–450 in the
1790s–1830s; about 1,000 in the 1840s; 1,800–2,400 in the 1850s–1880s; 2,600–3,900 in the 1890s–1950s; 356 in
1960.

**Territory grounding.** 17,272 records resolve to a dated entity whose period contains the appointment date
(e.g. Quebec 1786 → *Province of Quebec (British) 1763–1791*). 2,096 resolve only to the nearest period
(**date mismatch**). These are review items for either graph (e.g. Minorca 1760 falls in the French occupation).

## Parser accuracy

Notices were sampled without using the parser, so its misses count. Lenient scoring counts a record as found
when its subtype and surname match. Strict scoring also requires the right name, territory and dateline.
Territory is compared against the gazetteer, or as text when the gazetteer cannot label the gold territory.

**Held-out results, in order.** Each test set was drawn after the parser version was frozen.

| Version | Held-out set | Imperial gold | Imperial P / R / F1 (lenient) | strict | Notes |
|---|---|---|---|---|---|
| v0.7 | test (100 notices) | 32 | 0.74 / 0.62 / 0.68 | | |
| v0.9 | test2 + test3 (300) | 116 | 0.99 / 0.78 / 0.87 | | |
| **v1.0** | **test4 (200)** | **74** | **0.98 / 0.88 / 0.93** | **0.80 / 0.72 / 0.76** | consular F1 0.98 |

The test sets:
- **test2** (`make_sample_test2.py`): 100 random notices with "pleased/appointed/appointment" (as dev/test) plus 100
  that also contain an imperial word, weighted to before 1862.
- **test3** (`make_sample_test3.py`): 100 notices typed `state_appointment` by the step-0 classifier, with an
  imperial word.
- **test4** (`make_sample_test4.py`): 100 random notices with "pleas/appoint" plus 100 dense ones as test3. Seed
  2028; excludes every earlier sample.

**v1.0 on test4 in detail.**
- All records: P 0.99, R 0.92 (121 found, 1 false, 11 missed).
- By era, recall is 0.94 (1800–61), 1.00 (1862–1913) and 0.98 (1914–60).
- **1700–99: recall 0.11.** Seven of the 9 imperial misses are a single 1711 notice appointing the Commissioners
  for Trade and Plantations. The annotator called it borderline imperial. Without it, imperial recall is 65 of
  67.
- The random half of test4 held only 2 records in 100 notices. Most "pleased" notices are not appointments, so
  random samples cannot measure recall on their own.
- **Field accuracy on matched records:** name 0.98, office 0.90, territory 0.88, dateline 0.97, predecessor 0.93.
- **Strict scores** are lower mainly because names and offices are printed in many forms. Peers' styles,
  "Esqrs." and "Her Majesty's" are kept or dropped inconsistently by annotators and parser alike.

**Changes in v1.0.** The v0.9 held-out misses (test2, test3) and the review drove these, so test2 and test3 are
no longer held out.
- **Territory:** the first territory named is the post's own, not the last (New South Wales, not the Commonwealth
  of Australia).
- **Borrowed territory:** an item borrows a territory from elsewhere in the notice only from the same list, or
  for a colonial post in an imperial-office notice, and never when it names an unknown place.
- **Peerages:** places inside peerage titles ("Earl of St. Vincent") are ignored.
- **Gazetteer:** "Island of Vancouver" and lowercase "colony of Victoria" are added. "United Provinces of the Rio
  de la Plata" is no longer read as India.
- **Abbreviations:** a full stop after "St." no longer ends the office phrase. This fixed the 10 St Vincent
  council members.
- **Names:** comma-separated posts, services, orders and peerage styles attach to the preceding name as prior
  posts instead of becoming appointees. "Indian Civil Service" was 40 "people".
- **Second office:** split off when it begins with an office head ("…of Natal, and High Commissioner for South
  Eastern Africa").
- **New forms:** the Board of Control's "Commissioners for the Affairs of India" (comma lists, letters patent "…,
  appointing X, Commissioner") and India Office lists ("The following appointments have been made").
- **Datelines:** each record takes the nearest dateline above it, not the notice's first. The imperial check
  uses that record's own office.
- **Corpus run:** the pre-filter now catches "pleaſed" and "pleas'd", and lets pre-1870 "to be" notices reach
  the fallback.

Dev (tuned on) is unchanged at imperial P 0.98 / R 0.86.

## Linking to the Imperial Careers KG (linker v2.2)

`link_ickg.py` links an imperial record to a KG person when the surname agrees and the forenames agree position by
position. Initials, full names, OCR variants and abbreviations such as Wm or St. all count. It then needs
evidence from the career:
- the same post (a canonical role key) in the same territory within 3 years; or
- the notice's prior post found in the KG career; or
- a same-territory event within 2 years plus a full forename, or plus the same role within 3 years; or
- for a unique candidate, two full forenames or three initials, a career containing the role or territory, and
  no conflict with the KG span (at most 5 years before it) or the birth year.

Candidates are rejected when the KG career span rules them out: more than 5 years before it (20 if the territory
matches), or 10 after. They are also rejected when the birth year gives an age under 18 or over 85 (under 25 for
senior posts). A birth year contradicted by the person's own career is ignored, except for name-only links.

**Changes in v2.2:**
- **Complements:** "of/to the Governor (-General, Viceroy, Commander-in-Chief)" no longer gives the role.
  "Member of the Council of the Governor-General" is a council member.
- **Subordinate posts:** these are their own roles. "Assistant Colonial Secretary" and "Private Secretary to the
  Governor" no longer match colonial secretary or governor.
- **Surnames:** "jun.", "sen." and "II" are not surnames, and "D." is no longer a particle.
- **KG duplicates:** a pair must share a career event (same territory, year within 1, compatible role). Sir
  Anthony Musgrave is no longer linked to his son, nor Edward Laborde to Edward Daniel Laborde.

**Evaluation.** Records were sampled without using the linker. Each was shown with every KG person sharing its
surname and first initial. Annotators decided which candidate, if any, was the same person.

The guide asks annotators to weigh the same evidence the linker uses, so the score measures agreement on that
evidence. A relatives line was added to the guide for test2.

| | dev (tuned on) | old test (scored for v2.0, v2.1, v2.2) | **test2, held out** |
|---|---|---|---|
| Sample | 1840+, seed 7 | 1840+, seed 7 | **all years, seed 11, 120 records; excludes dev/test notices** |
| Strong links correct | 78 / 78 | 71 / 71 (+1 the annotator marked unsure) | **67 / 67** |
| Strong recall | 0.89 | 0.82 | **0.78** |
| Strong-or-possible recall | 0.98 | 0.93 | **0.94** |
| Possible links that are the right person | 8 / 8 | 10 / 11 | 14 / 15 |

0 errors in 67 still allows up to about 4.5% wrong strong links (95% upper bound). The test2 misses are
mostly:
- thin KG careers (a single "medical officer" line);
- names reordered or styled differently (Ratu Sir Lala Sukuna; forenames in another order);
- posts the KG tags to a combined colony ("Trinidad and Tobago" for Tobago).

**Corpus-wide (11,966 imperial records):**

| Link status | Records | Meaning |
|---|---|---|
| strong | 3,980 | merged |
| strong-kgdup | 48 | merged to both persons; the KG has the person twice (`review_kg_duplicates.csv`, 40 pairs) |
| strong-ambiguous | 15 | not merged |
| possible | 807 | not merged; the top candidate was right 14 of 15 times in test2 |
| unlinked | 7,116 | people the KG does not have (especially before 1862), plus KG people the linker missed |

## Merge: the Gazette layer of the KG (merge v1.1)

`merge_into_ickg.py` writes a separate layer to `~/Documents/ceylon/col_matching/data/gazette/`. `graph_stage3` is
not modified. Every imperial record appears exactly once: 4,028 linked, 172 attached through a Gazette cluster,
and 7,766 in Gazette-only persons.

| File | Rows | Content |
|---|---|---|
| `gazette_notices.jsonl` | 11,966 | the anchors: appointee as printed, office, role keys and KG role node, territory (KG label/QID, territorial-evolution colony_id), dates, notice id, evidence |
| `gazette_person_links.jsonl` | 4,077 | record → CO/IOL person (2,464 persons: 1,908 CO, 556 IOL) |
| `gazette_attestations.jsonl` | 2,499 rows (2,457 records) | the Gazette confirms an existing KG career fact (`person_id`, `seq`) and dates it; 77 of these date a KG post that had no year |
| `gazette_career_facts.jsonl` | 1,578 rows (1,571 records) | new career facts for KG persons, in the `career_facts` schema plus dates and `notice_id` |
| `gazette_cluster_links.jsonl` | 178 rows (172 records) | further records of a linked person found by name within the Gazette (career-span checked) |
| `gazette_persons.jsonl` | 6,132 | people from unlinked records, clustered within the Gazette (966 with 2+ appointments). 556 carry `possible_kg_persons`, so they may be KG people the linker did not confirm |
| `review_*` | | possible or ambiguous links (822), date conflicts (220), KG duplicate pairs (40) |

**Merge rules added in v1.1:**
- **Acting vs substantive:** an acting appointment does not attest a substantive KG post, nor the reverse (89
  cases).
- **One attestation per KG event:** the nearest-dated record attests it, and other records for the same event
  become new facts (64).
- **Undated KG posts:** a KG post with no year is attested, which gives it a date, instead of being duplicated as
  a new fact (77).
- **Cluster attachments:** records are attached to two KG persons only when those two are a confirmed duplicate
  pair (2 clusters held back).

**Dates.**
- **`date_start`:**
  - the "with effect from" date where printed (40 records);
  - else the notice dateline (9,012), which is when the appointment was announced;
  - else the issue date (2,914), an upper bound.

  `date_basis` says which.
- **`date_announced` / `date_published`:** kept alongside.

**Date check (Gazette as authority).** Where the KG has the same post:
- same year 1,675; one year apart 302;
- two or more years apart 197 (review file: 220 rows). Some of these are re-appointments rather than KG errors.
- The Gazette adds a post the KG lacks for 971 linked appointments.

**Cluster check (v0.9 layer; not repeated for v1.1).** An annotator judged 70 sampled groups:
- 25 of 30 attachments to KG persons were judged the same person.
- 38 of 40 multi-record new persons were judged the same person.

The errors found were a 45-year span and parser fragments. Both are now guarded against, and the review's
father/son cases are fixed.

**Neo4j.** `col_matching/kg_load_gazette_neo4j.py` loads the layer on top of the CO and IOL corpora:
- **Notices:** `GazetteNotice` nodes, with `NAMES_PERSON` edges to their person.
- **Existing facts:** `ATTESTS` edges to the career events they confirm.
- **New facts:** new `CareerEvent` nodes with `SOURCE` edges to their notice.
- **Territory:** `IN_TERRITORY` goes to the CO place node, or the IOL one where the CO List lacks it.

Everything it creates has `ICKG_corpus='gazette'`, so a reload never touches CO or IOL nodes. Reloading a CO or IOL
corpus does remove the Gazette's edges to it, so reload the Gazette afterwards. At the end the loader compares
every edge count with its plan and reports any shortfall. It needs `KG_NEO4J_PASSWORD`; `--dry-run` prints the
plan.

## Independent review (2026-12-01) and what was done

A separate Claude (Fable) review of the code, data and report never saw the held-out sets. Its main examples were
re-checked before any fixes.

| Finding | Status |
|---|---|
| "KG duplicate" links joined different people (Musgrave and son; Laborde) | **Fixed**: a shared career event is required; 40 pairs remain, all same-career double entries on inspection of the top 12 |
| Territory: last hit wins (268 records); borrowed territory (up to 596); peerage places; "colony of Victoria" | **Fixed** as listed under parser v1.0; the review's examples (Chelmsford, Pemberton, Admiralty, Tokio) now come out right or are dropped |
| Posts and fragments parsed as people (~335) | **Mostly fixed**: attached as prior posts; junk forms filtered. About 30 remaining post-like names are surnames (Branch, Court) |
| jun./sen./II as surnames; "D." glued to surnames | **Fixed** |
| Role nodes wrong for subordinate or compound offices | **Fixed** (682 notices now carry subordinate keys; no KG role node is assigned for these) |
| Acting/substantive pairing; one KG event attested twice; first dateline used for all; undated KG posts duplicated | **Fixed** (merge v1.1, parser v1.0) |
| Name-only links up to 20 years before the KG span; contradicted birth years | **Fixed** for name-only links (5 years; birth year respected). The Ayres 1856 case is now a possible link |
| "New persons" not all new; peers under their title (Gordon / STANMORE) | **Partly**: 556 Gazette persons carry their possible KG candidates. Title matching is not done |
| Lenient scoring; circular territory scoring | **Fixed**: strict scores are reported; territory compared as text when the gazetteer has no label |
| Corpus run differed from scoring (pre-filters) | **Fixed** (pleaſed, pleas'd, pre-1870 "to be") |
| Link test reused across versions; sample 1840+ only | **Fixed**: fresh link test2 over all years for v2.2 |
| No sampler for the original dev/test; no corpus-wide precision check; automated annotation | **Open** (stated above) |

## Known issues / next fixes

- **Linker v2.3.** The audit branch includes three linker bugs found on 2026-12-03:
  - The initial "A." was dropped as a title. This changes the parsed forenames of 135 imperial records. Before
    the fix, records with an "A." initial got a strong link 4% of the time, against 33% for the rest.
  - A subordinate post after "as" or "|" in KG career text was read as the main post (Hull, 1891).
  - Dormant commissions took role keys from their conditional clause. This affects 6 Gazette records.

  The December 3 audit above gives the v2.3 results. The earlier link tables use the frozen v2.2 linker.
- **Human check.** All gold is automated. A human spot check of perhaps 50 records and 50 links would show whether
  the subagent annotators are reliable.
- **Before 1800.** Lists of commissioners and boards (Trade and Plantations) and 18th-century wording are still
  weak.
- **Honours.** Orders of chivalry are not parsed reliably (793 records, unevaluated).
- **Gazette-only persons.** These are clustered on name alone. 556 have a possible KG match waiting for review,
  and peers listed in the KG under their title are not matched.
- **Territories.** Bishoprics (sees named by city), Indian districts and cities, and lesser posts need a fuller
  gazetteer.
- **Consular records.** They have no territory gazetteer for foreign places and are kept separate.
- **Anchor families.** Deceased estates, partnerships, companies and bankruptcy use the same anchor schema
  (`SCHEMA.md`) and the same notice base. Their parsers are not yet built.

## Sharing the data (copyright check, 2026-12-01)

From a source check of the CDPA 1988, The Gazette's terms and the IPO guidance. This is not legal advice.
- **Crown copyright** in published works lasts 50 years from publication. Everything published in 1975 or earlier
  is out of copyright, so the whole 1665–1960 corpus is.
- **The Gazette's licence:** it publishes its content under the Open Government Licence v3.0 in any case.
- **Your scans and OCR:** faithful scans and OCR create no new copyright. The segmentation, typing and extracted
  records are this project's own work and can carry any licence.
- **The real limit is personal data, not copyright.** The OGL excludes personal data, and UK GDPR covers living
  people.
  - Colonial appointments to 1960 (public officials, officially published) are low risk.
  - Name-indexed structured data on private individuals from about 1926 onward is higher risk: bankruptcy,
    insolvency, deeds poll. The Gazette itself hides personal insolvency notices from search engines after 15
    months.
  - A takedown contact is advisable.
- **Attribution:** "Source: The London Gazette (thegazette.co.uk). Contains public sector information licensed
  under the Open Government Licence v3.0." Do not use the Gazette logo or imply endorsement.
