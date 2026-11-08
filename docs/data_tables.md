# Data tables · Step 0

Draft for the technical appendix. What `01_extract.py` downloads for the sector families and what
`02_clean.py` makes of it. Every rule is set in [`config/sector.yaml`](../config/sector.yaml).

## Extraction (`01_extract.py`, on TIP)

The sector query runs once and saves the family ids. Every other table is queried for those ids in
blocks of 10,000 (as tutorial 11 does for applicants), aggregated in BigQuery, and saved to `data/raw/`.
The SQL of each query, with three example ids, is saved in `queries/`.

| Table | One row per | Columns | PATSTAT source |
|---|---|---|---|
| `sector_rows` | family × segment × route | how the family entered the sector | tls201, 202, 203, 224 |
| `families` | family | priority year, granted, offices, applications, family size, citing families | tls201 |
| `cpc` | family × CPC symbol | symbol without blanks | tls224 |
| `applicants` | family × applicant | PSN id and name, sector, country | tls206, 207 |
| `forward_citations` | citing family × cited family | the citing family's priority year | tls228, tls201 |
| `backward_citations` | family × cited family | | tls228 |
| `first_patent` | applicant (PSN) | year of the applicant's first patent in any field | tls206, 207, 201 |
| `text` (optional) | family | one English title and abstract | tls202, 203 |

Rules applied in the database:

- **Patents of invention only** (`ipr_type = PI`): utility models are left out.
- **Dummy applications** (`appln_id >= 900,000,000`) and the placeholder year 9999 are left out.
- **Priority year** of a family = the earliest `earliest_filing_year` of its applications (PW rule).
- **Granted** = at least one application of the family was granted.
- **Offices** = distinct filing offices, without WO: a PCT filing is not a jurisdiction (globalization, Step 3).
- **Applicants** = persons with `applt_seq_nr > 0`, so inventors are not counted as owners.
- **Citations** at family level (tls228): one citation per pair of families, however many documents cite.

## Cleaning (`02_clean.py`, output in `data/processed/`)

- **Window.** Families with a priority year outside 2000-2025 are dropped. The last 3 years
  (after 2022) are flagged `truncated`: incomplete because of the 18-month publication lag, not a decline.
- **Route and segment.** One per family, the most reliable route first (core > broad > keyword).
  The table `segments` keeps every segment a family belongs to.
- **Citations within 5 years** (influence, Step 3): citing families filed at most 5 years after the cited
  one. NaN for families after 2017, whose window is not over: the citing families of the last years are
  not all published yet.
- **Applicant names.** PATSTAT standardised names (PSN), cleaned as in tutorial 11: upper case, letters
  and digits, legal forms dropped at both ends. One change: dots are deleted instead of turned into
  blanks, so "NOVAMONT S.P.A." becomes NOVAMONT and not "NOVAMONT S P A"; and "&" is read as AND, so
  "JOHNSON & JOHNSON" and "JOHNSON AND JOHNSON" are one name. A name in another script (Chinese,
  Cyrillic) would clean to nothing: it is kept as PATSTAT writes it, so unrelated applicants are not
  merged into one blank "firm" (the first run had 436 families under an empty name).
- **Owners.** Firms are grouped by today's owner (`applicant_groups`): a cleaned name that starts with a
  group's prefix, as a whole word, takes the group's name (SYNTHES GMBH joins Johnson & Johnson, SYNTHESIS
  LABS does not). Individuals are never grouped; applicants of unknown type are, because PATSTAT leaves
  the sector blank for some firms ("ETHICON INC."). Today's owner, because the client can only buy or partner
  with what exists now; a firm acquired later counts with its buyer for all years.
- **Client.** Families of Johnson & Johnson (Ethicon, DePuy Synthes, Janssen, Cilag, Biosense Webster,
  Mentor) are flagged `is_client`: out of the target list, kept on the quadrant as a benchmark. Cordis
  (sold to Cardinal Health in 2015) and McNeil (consumer health, now Kenvue) are not J&J today, so they
  stay apart. The group was checked against every PATSTAT name with JOHNSON, ETHICON, DEPUY, SYNTHES,
  JANSSEN, CILAG, BIOSENSE, MCNEIL, CORDIS or MENTOR in the sector.
- **Country** of an applicant = its most frequent known country (tutorial 11).
- **Fractional share.** A family with k applicants gives 1/k to each, so firm shares add up to the
  sector. Full counts are still possible: one row per family and applicant.

## First run, PROD, 8 Nov 2026

| Step | Rows | Note |
|---|---|---|
| Sector families (query v2) | 80,176 | |
| `families` | 76,129 | 4,047 fewer: families of utility models only, or with no valid year |
| ... in 2000-2025 | 68,016 | 8,113 filed before 2000 dropped; 12,173 in the truncated years 2023-2025 |
| `cpc` | 606,052 | about 9 symbols per family |
| `applicants` | 143,896 | 58,717 PATSTAT names, 46,089 applicants after cleaning and grouping; 186 families with no applicant |
| `forward_citations` / `backward_citations` | 633,547 / 735,962 | |
| Client (Johnson & Johnson group) | 229 families | 125.3 in fractional share, 22nd applicant of the sector (208 before the name fixes) |

Extraction of all tables: 2m40s.

## Open points

- `applicant_groups` holds the client, Medtronic, BASF and the pure players. The first top-25 is led by
  Chinese universities and Japanese chemical firms (Chinese Academy of Sciences, Toray, Sichuan
  University, Sinopec, Unitika, LG Chem, Kaneka): check their name variants in Step 2 (e.g. Sinopec).
- **Fractional share and individuals.** J&J holds 229 families but 125.3 in share: many of its families
  also list individuals as applicants. Until 2012, PCT filings named the inventors as applicants for the
  US, so fractional counts dilute firms with PCT filings before then. Decide in Step 2 whether
  individuals count in the denominator when a firm is on the same family.
- The course's gold standard (`PATSTAT_500_label_datav4.csv`, tutorial 11) can score this harmonisation
  with pairwise precision and recall, for the appendix.
- Originality (Step 4) also needs the CPC classes of the cited families: one more query on
  `backward_citations`, for whoever owns Step 4.
