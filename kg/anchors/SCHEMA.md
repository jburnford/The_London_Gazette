# Gazette anchor records — schema (draft, 2026-11-30)

The formulaic notices each give **one key, dated data point** about a person or organisation:
an appointment, a death, a firm's dissolution, a bankruptcy. Each such data point becomes one
**anchor record**. Records share a core and add type-specific fields. Every record points back to its
source: notice id, issue, character offsets, and the exact text span it was read from.

## Shared core (every anchor record)

| field | meaning |
|---|---|
| `record_id` | `<notice_id>#<k>` (k = position of the record within the notice) |
| `notice_id`, `issue`, `pub_date` | source notice; notice id = `<issue>-<start offset>` |
| `anchor_type` | `colonial_appointment`, `deceased_estate`, `partnership_dissolution`, `company_event`, `bankruptcy_event` |
| `evidence` | From parser v1.1, an exact slice of the OCR notice. Appointments under a shared heading may quote the whole clause. Earlier releases used normalised excerpts and could reconstruct list entries. |
| `evidence_start`, `evidence_end` | From v1.1, zero-based character offsets within the segmented notice text. Python slice `text[evidence_start:evidence_end]` reproduces `evidence` including line breaks. |
| `persons[]` | `{name, forenames, surname, title, postnominals, occupation, addresses[], role}` |
| `organisations[]` | `{name, kind, address, role}` |
| `places[]` | `{text, place, county/territory, role}`, as printed plus a light normalisation |
| `event_date` | the date the event happened, if stated (not the publication date) |
| `parser`, `parser_version` | which parser produced it |

Names, places and offices are kept **as printed**, with normalised forms added alongside. Nothing is
silently corrected; the OCR spelling stays available for checking.

## colonial_appointment (pilot 1)

One record per appointee per office. A notice that appoints three people gives three records.

| field | example |
|---|---|
| `issuing_office` | `Downing Street` / `Colonial Office` / `Whitehall` / `India Office` / `Privy Council` |
| `dateline_date` | `1897-05-22` |
| `appointee.name` | `Theodoor Cornelis Bogaardt` |
| `appointee.title` / `postnominals` | `Esq.` / `K.C.M.G., C.B.` |
| `appointee.prior_post` | `now Secretary to Her Majesty's Embassy at Constantinople` |
| `office` | `Unofficial Member of the Legislative Council` |
| `territory` (as printed) | `the Straits Settlements` |
| `territory_norm` | `Straits Settlements` |
| `appointment_kind` | `appoint`, `approve`, `acting`, `provisional`, `confirm`, `recognise_title` |
| `predecessor` | from "vice X" / "in the room of X" / "in succession to X" |
| `effective_date` | if stated ("with effect from…") |

Consular appointments and exequaturs from the Foreign Office ("X as Consul of Mexico at Liverpool")
are a separate subtype, `foreign_consular`. They are not colonial, but the same parser can read them.

## Later pilots (same core)

- **deceased_estate**: deceased (name, address(es), occupation, date of death), executors/administrators,
  solicitor, claims deadline, probate registry.
- **partnership_dissolution**: partners, trade, premises, firm name, dissolution date, continuing partner.
- **company_event**: company, registered office, event (petition / winding-up / meeting / resolution /
  dissolution), liquidator, dates.
- **bankruptcy_event**: bankrupt(s), occupation(s), address(es), event (commission/fiat/petition, meeting,
  dividend, certificate, receiving order, adjudication, discharge), court, assignee/trustee, solicitor, dates.
