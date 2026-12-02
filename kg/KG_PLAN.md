# London Gazette 1665–1960: knowledge graph extraction plan (draft, 2026-11-10)

Source: Chandra 2 OCR, `/mnt/data/gazette/chandra2/<stem>/<stem>.md` (Markdown + HTML tables,
headers and footers kept). There are about 42k issues and roughly 1.4M pages; OCR was about half done on 2026-11-10.

## 1. What the content looks like (from a survey of ~1,500 sampled issues)

The Gazette is a stream of **formulaic notices**. Content types are mostly *added* over time, not replaced.
Issues grow from 2 pages (~15k chars) before 1740 to 8 (1780s), 20–36 (1800–1840s) and 50–80 (1920s+).
Continental news dispatches (Paris, Vienna, the Hague, Hamburg, Venice…) fall from about 7–9 per issue
(1670s–90s) to about 1–3 by the 1780s. Foreign news then gives way to **official war and colonial despatches**
(`Camp before Savannah`, "Sir,"/"My Lord," letters, Fort William, Madras). After 1800 most datelines are
*where a notice was signed* (Whitehall, Navy-Office, East India-House, Edinburgh, provincial towns), not news.
In a 1920s+ sample, 0–13% of issues had any news-style dateline. (Measured on 40–60 issues per period; 1850–1910
not yet OCR'd at the time.) The dominant types by era:

| Era | Dominant content | KG value |
|---|---|---|
| 1665–c.1780 | Foreign/domestic **news dispatches with datelines** (`*Hamburg, July 14.* Our last Letters from *Stockholm*…`), proclamations, Privy Council, assize circuits, sheriffs, short adverts (lost/stolen goods, runaways, quack medicines) | news geography, diplomacy, courts, royal acts |
| c.1750–1850 | **Bankruptcy** (Commission of Bankrupt; First/Second/Third Notice chains), **Insolvent Debtors** court, **corn returns and sugar prices** by county/district (tables), prize money, army contracts | people + trade + place; economic time series |
| c.1850–1914 | Banking returns (Bank of England, private and joint-stock banks), partnerships dissolved, Notices to Mariners, colonial appointments, brevets, casualty lists | firms, banks, maritime geography, empire |
| 1914–1960 | **Military commissions/promotions/awards** (by corps/regiment), honours lists, Receiving Orders / Adjudications / Dividends (name, address, occupation, court, dates), Ministry of Transport and Civil Aviation orders, HM Land Registry, National Parks | careers, units, decorations, debt geography, infrastructure |

Useful properties of the OCR output:
- **Early-modern proper nouns are italicised** in the source, and Chandra keeps the `*...*`. This gives
  place and person names almost for free before 1800.
- Mastheads and page numbers are kept, so every assertion can cite issue, page and date.
- Tables come out as HTML (corn prices, casualty lists, insolvency schedules), which can be parsed directly.
- Known defects: 152 pages hit the token cap with repetition loops (re-OCR them), and early spelling varies
  (`Strasburgh`, `Bonne`, `Mex`).

## 2. Architecture

1. **Issue table:** issue number → publication date(s), regular or supplement, page count, taken from mastheads.
   Everything else depends on it.
2. **Notice segmentation:** split each issue into notices (headings, datelines, `No 3,763.`-style numbering,
   bold name leads, horizontal rules). Notices are the unit of extraction and of provenance.
3. **Notice-type classification:** about 30–50 types (dispatch, proclamation, bankruptcy-commission,
   bankruptcy-dividend, insolvent-debtor, partnership-dissolution, receiving-order, commission/promotion,
   award-citation, honours, appointment-colonial, corn-return, notice-to-mariners, transport-order, naturalisation…).
   Use a small classifier trained on LLM labels, so the LLM isn't run on every notice.
4. **Type-specific extraction:** each notice type gets its own schema. The formulaic types (most of the volume) use rules
   plus an LLM-generated parser per type and era, following the Colonial Office List code-generation approach.
   Free text (dispatches, citations, proclamations) goes to an LLM with a JSON schema.
5. **Resolution and grounding:**
   - Places: Wikidata + GeoNames + World Historical Gazetteer; for Britain, GB1900 / Vision of Britain
     and historic county boundaries. Historical spellings need an alias layer, which the LLM can help build.
   - People: Wikidata, ODNB, History of Parliament, DCB (reuse the grounding pipeline from
     `wpcs-paper-002-grounding-wikidata`). Also the **Colonial Office List and India Office List KGs**:
     a colonial appointment in the Gazette should link to that person's career in the COL/IOL.
   - Organisations: regiments (with unit lineage), ships (RN ship lists), banks, companies, livery companies.
   - Within the corpus: link notice chains (bankruptcy commission → meetings → dividend → certificate;
     officer commission → promotions → awards → retirement or death).
6. **Store:** an event-centric graph in Neo4j, plus Parquet tables for the quantitative series. Every edge points
   to `(issue, page, notice_id, char span)`. Model "Appointment", "Bankruptcy", "Award", "Dispatch" etc.
   as event nodes linking person, organisation, place and time, rather than direct person→place edges.

## 3. Research directions

**Geography over time**
- **News network map (1665–1800):** dateline place × date → where London heard from, year by year
  (Baltic, Low Countries, Mediterranean, Ottoman frontier, then the Atlantic and India).
- **News latency:** publication date minus dateline date gives the speed of communication by route, century by century.
  The dataset is clean and easy to explain, and almost nobody has one at this scale.
- **Domestic economic geography:** bankruptcies and insolvencies by town and street, occupation and year
  → maps of commercial failure across crises (1772, 1793, 1825–6, 1847, 1866, 1890, 1929–32).
- **Imperial geography:** colonial appointments, campaigns in dispatches, prize captures and courts,
  and Notices to Mariners (lights and hazards worldwide).
- **Corn and sugar returns:** a weekly price panel by county/maritime district (1770s–1860s), parsed from tables.

**People**
- Careers: officers (commission → promotion → award, with units and theatres), civil and colonial servants.
- Traders: bankrupt and insolvent people with occupations → code occupations to **HISCO** for social-history analysis;
  women traders (widows, feme sole), executors.
- Honours networks: who was decorated together, for what, and where.
- Naturalisations (later 19th–20th c.) → origins of migrants and where they settled.
- Runaway and "servant" adverts in the early Gazette may include enslaved people. This is important material that
  needs careful, separate handling and an ethics review before release.

**Organisations and events**
- Firm lifecycles: partnership formation and dissolution, joint-stock banks, companies wound up.
- Military unit lineage and campaign participation; RN ships and prize actions.
- State acts: proclamations, Orders in Council, transport and land orders → a timeline of regulation and its geography.

## 4. Processing scale and where to run it

- Don't run heavy jobs on the GB10 (it hung three times in Oct–Nov 2026). Use it for development and small pilots only.
- Segmentation and classification are cheap (rules plus a small model). LLM volume is set by the free-text
  types (dispatches, citations).
- Run the corpus on Plato/Nibi with an open model on vLLM (Qwen-class 30B+ performed well enough in
  the grounding benchmark), or on a batch API for the hard free-text types. Price this from pilot token counts, not guesses.

## 5. Proposed pilots (each with a small gold set, evaluated like the COL benchmark)

1. **1680s–1690s dispatches:** dateline → place and date, place grounding, news-latency plot.
2. **1820s bankruptcies:** person, occupation (HISCO), place; link notice chains; map by town.
3. **1914–1918 military:** commissions and awards → person/unit/rank/date; link to existing award datasets.

Step 0 for all three: the issue → date table and notice segmentation on a stratified sample of ~200 issues.
