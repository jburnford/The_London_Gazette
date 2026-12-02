# London Gazette KG — Step 0: notice segmentation and type census (2026-11-30)

**Goal:** find out how much of the Gazette (1665–1960, Chandra 2 OCR) is formulaic notices that can be parsed
into people / organisations / places, and which notice types to build parsers for first.

## What was built (this folder)

| File | What it does |
|---|---|
| `segment.py` | Splits one issue's markdown into notices. Cues: headings, capitalised or bold first words ("NOTICE is hereby given", "WHEREAS", "THE Commissioners"), italic, bold or plain datelines, captions ("Re JOHN SMITH, Deceased.", "X Limited. (In Voluntary Liquidation.)", "COUNCIL*Order title*"), court headers ("In the Matter of …", "PRESENT, …", "At the Court at …"), numbered records ("No. 88. COURIAN, W. E., …"). Lead lines are merged into the notice that follows them. Signatures, solicitors' sign-offs and "NOTE.—" lines attach to the notice above. Running heads and mastheads are stripped as furniture. Tables are separate units. Each notice keeps `(issue, start, end)` character offsets into the source md, for provenance. |
| `classify.py` | Ordered regex rules for 46 notice types in 8 families. The notice's own first 600 characters decide the type. The running section heading is only a fallback, and generic legal notices cannot fall back to a non-legal heading (headings leak across pages). Short continuation segments of multi-part notices (despatch letters, lists) inherit the previous type. |
| `run_census.py` | Runs both over the sample and writes `notices.jsonl.gz`, `coverage_family.csv`, `coverage_type.csv` and `unclassified_sample.txt` to `/mnt/data/gazette/kg_step0/`. Runtime is 18 s. |
| `extrapolate.py` | Scales sample counts to the whole corpus by markdown volume per decade and writes `corpus_estimates.csv`. |
| `sample_issues.json` | The stratified sample: 8 random issues per decade, 1665–1960, 248 issues in total. |
| `eval_sample.txt`, `eval_judgements.tsv` | An independent evaluation of 80 random segments (20 per era), judged by a separate reviewer. |

## Results

**Volume.** The sample gives 40,000 notices and tables. Scaled to the corpus (5.9 GB of markdown), that is **about 5.1 million notices**.

**Coverage.** 94% of notice text gets a type. The untyped share is 5–8% in every era, and about half of it is boundary fragments (see below).

**Estimated corpus-wide counts of the biggest types:**

| Type | Est. notices | Main era | Entities in fixed slots |
|---|---|---|---|
| Bankruptcy, all stages (commission, meetings, dividends, receiving orders, adjudications, discharge) | ~1.8M | 1700–1960 | debtor name, address, occupation, court, trustee/assignee, solicitor, dates |
| Deceased estates (Trustee Act / Law of Property) | ~520k | 1860–1960 | deceased, address, occupation, date of death, executors, solicitor |
| Companies (winding-up, meetings, resolutions) | ~540k | 1850–1960 | company, registered office, liquidator, dates |
| Partnership dissolutions | ~340k | 1780–1960 | partners, trade, premises, firm name |
| Military commissions (lists count as one) | ~285k | 1700–1960 | person, rank, unit, date, "vice" predecessor |
| News dispatches | ~160k | 1665–1800 | dateline place and date, people and places in free text |
| Chancery decrees and sales | ~90k | 1700–1880 | parties, deceased, estates, property |
| Insolvent debtors | ~90k | 1720–1860 | prisoner, prison, former addresses, occupations |
| Others (bills, transport orders, returns, appointments, honours, tenders, prize, mariners…) | ~1.2M | | |

**Shape over time** (share of each decade's text; full table in `coverage_family.csv`):
- **News:** 77–86% of the text in the 1660s–80s, about 30% by the 1750s, under 1% after 1840.
- **Legal notices about people** (bankruptcy, insolvency, estates, creditors): 30–66% of the text from the 1760s to 1960.
- **Company notices:** grow from under 5% before 1870 to about 24% by the 1930s–50s.
- **Property and local** (railway bills, road orders): spikes in the 1840s (30%) and 1900s (36%).
- **Economic tables** (corn returns, bank returns): 16–22% in the 1820s–50s.

## Accuracy (independent review of 80 random segments, before the last round of fixes)

| | 1665–1759 | 1760–1849 | 1850–1913 | 1914–1960 | All |
|---|---|---|---|---|---|
| Start correct | 16/20 | 15/20 | 16/20 | 16/20 | 79% |
| End correct | 18 | 19 | 17 | 18 | 90% |
| Exactly one notice | 20 | 19 | 20 | 19 | 98% |
| **Boundaries all correct** | 16 | 15 | 14 | 14 | **74%** (±10) |
| **Type correct** (strict / lenient on bankruptcy subtype) | 14 | 14 | 11 / 13 | 14 / 17 | **66% / 73%** |

Notices are almost never merged (98% contain exactly one). The errors are lines on the wrong side of a boundary:
1. **Sign-offs not saying "Solicitor"** ("Parliamentary Agents", "Attorney for", "Trustees") became their own fragments. This is the largest single error.
2. **Captions and title lines** ("To the King's most Excellent Majesty / The humble Address of…", "At a Court of…", "Re X Limited…", "No. 110.—UNITED STATES") stayed with the previous notice.
3. **Headings were split from the tables they introduce.**

Type errors came from surface phrases: "Petition for adjudication" gave adjudication, "Bank" gave bank_return, and in early issues an italic dateline gave news. Twentieth-century bankruptcy list entries were not typed by their field labels.

**Fixed after the review, not yet re-measured:**
- sign-off patterns (agents, attorneys, trustees, liquidators, secretaries, registrars);
- address, meeting and court captions, notice-to-mariners numbers, Edinburgh Gazette extract tags;
- field-label typing for bankruptcy list entries (Amount per £ → dividend, Date of Release → release, Date of Filing Petition → receiving order, …);
- narrower adjudication and bank-return rules.

These target the review's patterns but were not tested on a fresh sample.

## What this means for extraction

- **Splitting is good enough to build on for the formulaic families.** Boundary errors mostly move one lead or sign-off line, so a type-specific parser would usually still find its fields. For 1914–1960 bankruptcy and company material, the notices are field-labelled records ("Court—", "No. of Matter—", "Name of Trustee and Address—"), and those parse almost deterministically.
- **The type rules are a bootstrap, not the final classifier.** 66–73% is fine for choosing parser targets. For production, use the rules to label data and train a small classifier, or let each type's parser decide whether it accepts a notice. Parser acceptance is a stronger signal than keywords.
- **Free text is a small part of the volume.** News dispatches, despatches, proclamations and addresses are under 10% of notices after 1760. That's where LLM extraction is needed.

## Suggested next steps

1. **Re-measure** on a fresh 80-segment sample after the fixes, with the same reviewer protocol.
2. **Pilot parsers** on the three largest, most formulaic families. For each, build a ~100-notice gold set, then an LLM-written parser per era (the Colonial Office List approach), and measure field-level precision and recall:
   - (a) bankruptcy 1770–1869 (Commission of Bankrupt notices: debtor, place, occupation, dates, assignees);
   - (b) deceased estates and partnership dissolutions 1880–1960;
   - (c) field-labelled bankruptcy and company records 1914–1960.
3. **Run the segmenter over the full corpus.** It needs only CPUs: about 18 s per 248 issues, so roughly 40 minutes for all 32k issues single-threaded. Store notices with offsets as the base layer for everything else.
