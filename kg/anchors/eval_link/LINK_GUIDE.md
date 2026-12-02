# Judgement guide: is this Gazette appointee one of these people?

Each record is one appointment printed in the London Gazette: the appointee's name, office, territory and
date, and the notice text. Below it are **candidates**: people from the Colonial Office List or India Office
List knowledge graph who share the surname and first initial. Each comes with birth year (if known), the
List editions they appear in, and their career as the List biography gives it (year: post [territory]).

Decide which candidate, if any, **is the same person** as the Gazette appointee.

## How to judge

- Use only what is on the page. Do not use outside knowledge of who held which office.
- **Names:** forenames must be consistent. Initials may stand for full names (`G. F.` = `George Ferguson`).
  A different full forename in the same position (`George` vs `Gerald`) means a different person, unless it is
  an obvious OCR slip (`Rennie` / `Renner`). Missing middle names are acceptable.
- **Career fit:** the appointment must fit the candidate's career. Strong evidence: the career lists this post,
  or one in the same territory near the date, or the prior post named in the notice. Also acceptable: a
  career that plausibly leads to this post at this date (same service, right seniority, right era). A clerk in
  Trinidad is not the person appointed governor of Mauritius the same year.
- **Dates:** List biographies are abbreviated and their years can be off by a year or two. Do not reject a
  match for a one- or two-year difference alone.
- **Birth year:** reject if the person would be implausibly young or old for the post.
- **Relatives with the same name:** fathers and sons, uncles and nephews often share names and colonies. A
  candidate whose career begins long after the appointment, or ended long before it, or whose posts are of a
  clearly different seniority (a private secretary against a governor), is probably a relative, not the same man.
- If two or more candidates are clearly **the same person entered twice** (same names, same career), pick one
  as `match` and list the others in `also_same`.
- If no candidate fits, answer `none`. If the evidence is too thin to decide (for example, a common name, no
  post or territory overlap, but nothing contradicting), answer `unsure`.
- A record's office or name may itself be garbled by OCR or parsing. Judge the person, not the formatting.

## Output

One JSON object per record, one per line (JSONL), in the order given:

```
{"record_id": "<id>", "match": "A" | "B" | ... | "none" | "unsure", "also_same": ["C"], "reason": "<one short sentence>"}
```

`also_same` is `[]` when there are no duplicates. Every record must get exactly one line.
