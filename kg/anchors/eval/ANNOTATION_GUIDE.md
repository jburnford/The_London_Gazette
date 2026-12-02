# Annotation guide: appointment records in London Gazette notices

You are building a gold standard. Read each notice and list **every appointment record** in it, exactly as
the source states it. Do not guess or add knowledge from outside the notice. OCR errors stay as printed.

## What counts as a record

One record per **person per office**.
- "A and B to be Puisne Judges" → two records.
- "A to be Colonial Secretary and Treasurer" → one record (one office phrase).
- A notice may contain zero records: news about a foreign governor, a sale, a domestic sheriff, etc.

Record these `subtype`s:
- `imperial`: appointments to offices in or for British colonies, dominions, protectorates, India, or the
  colonial/India service. This includes governors, lieutenant-governors, colonial secretaries, judges, council
  members, treasurers, surgeons, bishops of colonial sees, Residents, administrators, and East India Company and
  India Office posts. Also include appointments to British offices *for* a colony, e.g. "Agent for the Colony of …".
- `foreign_consular`: consuls, vice-consuls and consuls-general (British consuls abroad, or foreign consuls approved
  for British places), and exequaturs.
- `honour_order`: admissions or promotions in orders of chivalry (St Michael and St George, Bath, Indian Empire,
  British Empire, Imperial Service Order…).
- Skip purely domestic UK appointments (sheriffs, lord lieutenants of counties, UK justices of the peace, domestic
  clergy, army/navy commissions without a colonial office) unless the office is colonial.

## Fields (one JSON object per record)

| field | how to fill |
|---|---|
| `notice_id` | from the `########## NOTICE <id>` header |
| `subtype` | `imperial` / `foreign_consular` / `honour_order` |
| `name` | appointee's name as printed, **without** titles or postnominals (e.g. `Theodoor Cornelis Bogaardt`; for peers, `the Earl of Portmore`) |
| `title` | `Sir`, `the Honourable`, `Major`, `Mr.`… or null |
| `postnominals` | `Esq.`, `K.C.M.G., C.B.`… as printed, or null |
| `prior_post` | the appointee's current or previous post if the notice gives it (e.g. `now Secretary to Her Majesty's Embassy at Constantinople`), else null |
| `office` | the office, **without** the territory (e.g. `Unofficial Member of the Legislative Council`, `Captain-General and Governor in Chief`) |
| `territory` | the territory as printed, minimally trimmed (e.g. `the Straits Settlements`, `the Island of Jamaica`); null if none is stated. If several are named for one office, give them all joined by ` | ` |
| `kind` | `appoint` (default), `approve` ("approve of the appointment"), `acting`, `provisional`, `confirm` |
| `predecessor` | from "vice X" / "in the room of X" / "in succession to X", else null |
| `dateline_date` | ISO date of the office dateline heading the notice (e.g. `*Downing Street, May 22, 1897.*` → `1897-05-22`); if the dateline has no year, use the publication year; null if no dateline |

## Output

Write a JSONL file (one record per line). For notices with **no** records, write one line
`{"notice_id": "<id>", "subtype": "none"}`, so every notice is accounted for.
