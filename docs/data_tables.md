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
| `ipc` | family × IPC symbol | symbol without blanks (used for the families with no CPC code) | tls209 |
| `offices` | family × filing office | first filing date at that office | tls201 |
| `applicants` | family × applicant | PSN id and name, sector, country | tls206, 207 |
| `forward_citations` | citing family × cited family | the citing family's priority year | tls228, tls201 |
| `backward_citations` | family × cited family | | tls228 |
| `cited_cpc` | family × cited family × subclass | CPC subclasses of the families ours cite | tls228, tls201, tls224 |
| `citing_cpc` | family × citing family × subclass | CPC subclasses of the families citing ours | tls228, tls201, tls224 |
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
- **Originality and generality** (Trajtenberg, Henderson & Jaffe, 1997): 1 − Σ s² over the CPC
  subclasses of the families a family cites (originality) or is cited by (generality). Each family on
  the other side weighs 1, split over its subclasses. NaN without citations. Generality grows with
  time, like citations: use it with care on recent families (Step 4).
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
- **Country** of an applicant = its most frequent known country (tutorial 11). PATSTAT gives none for
  many applicants, above all Chinese ones (57% of the 2016 families had no applicant country): an
  applicant with no known country anywhere takes the office of first filing of its families, the most
  frequent one (`ctry_source` = `first_office`, else `applicant`). The office of first filing is the
  national office of the family's earliest filing; none when that filing went to WO, EP or another
  regional office, when two national offices share the first date, or when the date is unknown. The
  same office is kept per family as `first_office` in `families`.
- **Classes of the families with no CPC code.** The families of the ipc route (query v6) and a few others
  have IPC codes only: in `cpc` they take their IPC symbols, marked `scheme` = `ipc`. Subclasses and main
  groups are the same in the two schemes, so they count in the technology breakdowns. Originality and
  generality still use the CPC codes of the families on the other side of a citation.
- **Degradable metals out.** Families with a metal or alloy code (C22C, C22F, A61L27/04, A61L31/02) and
  no polymer code (C08, macromolecular implant materials or coatings) are dropped: resorbable
  magnesium, zinc and iron implants. The labelling guide counts them as not bioplastics (8 Nov 2026);
  Step 2 found them as a topic of their own (about 380 families, 1.4%), mostly in the medical-resorbable
  segment. Rule in `exclude_metals` (`config/sector.yaml`); `02_clean.py` prints how many go.
  Run of 5 Dec 2026: 731 sector families (696 in 2000-2025), more than the topic, because the topic
  model split the metal implants between two topics. 695 are in the medical-resorbable segment, 32 in
  PLA and 4 in PHA. Top applicants: Biotronik (magnesium scaffolds, 75 rows), Shanghai Jiao Tong,
  Boston Scientific, Chinese Academy of Sciences, University of Science and Technology Beijing,
  U&I (magnesium screws), Lifetech (iron scaffolds). J&J loses 9 families (DePuy Synthes, DePuy Mitek,
  Ethicon), 260 -> 251. Codes besides A61L: C22C alloys, B22F metal powders, C23C coatings of metal.
  Checked by hand on PROD (Karayaz, 5 Dec): about 99% of the dropped families are metals; 5 to 10 are
  real polymer families with an alloy code and no polymer code, which no CPC rule can bring back.
- **Fractional share.** A family with k applicants gives 1/k to each, so firm shares add up to the
  sector. Full counts are still possible: one row per family and applicant.

## How good is the name harmonisation

`python src/02_clean.py names` scores it on the course gold standard (tutorial 11: 3,192 names of 481
organisations, read from the course repo) with pairwise precision and recall, and writes
`validation/name_harmonisation.csv`.

| Method | Groups | Precision | Recall | F1 |
|---|---|---|---|---|
| PATSTAT names as they are | 3,192 | 1.000 | 0.000 | 0.000 |
| Tutorial 11, method A (legal forms dropped) | 3,010 | 0.995 | 0.002 | 0.004 |
| Ours: cleaning only (+ dots, "&") | 3,000 | 0.996 | 0.002 | 0.005 |
| Ours: cleaning and the first `applicant_groups` | 2,853 | 0.984 | 0.056 | 0.105 |
| Ours: after curating the top 50 (groups and aliases) | 2,788 | 0.987 | 0.067 | 0.125 |
| Generic rule: same first word = same firm | 563 | 0.964 | 0.922 | 0.943 |

Cleaning alone barely helps: the gold standard also merges subsidiaries ("NOKIA (DEUTSCHLAND)" with
"NOKIA CORPORATION"), which only a grouping rule finds. The first-word rule wins on the gold standard
but is not adopted: the gold standard is built from firm names with many variants, while our top
applicants are Chinese universities and institutes, where a shared first word (CHINA, SHANGHAI,
BEIJING, NATIONAL) does not mean a shared owner. We group by hand where it matters: the variants of the
top 50 applicants, listed by the same command in `validation/name_variants.csv`. Errors among small
applicants barely move concentration (HHI squares the shares) or the top-15 table.

**Curation of the top 50** (8 Nov 2026, from 3,931 same-first-word pairs). Two mechanisms:

- *Groups by prefix* for firms with subsidiaries or a new name: Toray, Sinopec, Unitika, Kaneka, Teijin,
  Mitsubishi Chemical (with Mitsubishi Plastics and Rayon, merged in 2017; not Mitsubishi Gas Chemical),
  Mitsui Chemicals, Kingfa, Wanhua, Kureha, Toyobo, Sekisui Plastics (renamed Sekisui Kasei; not Sekisui
  Chemical), COFCO, Abbott, Boston Scientific (not Boston University), Kimberly-Clark, Canon, Ricoh.
- *Aliases by exact name* for universities, where a prefix would merge different ones: ZHEJIANG UNIV is
  Zhejiang University, ZHEJIANG UNIVERSITY OF TECHNOLOGY is not; the same for Tsinghua, Tianjin and two
  South China universities.

Not merged on purpose: institutes of the Chinese Academy of Sciences and of universities (they license
on their own, so they are the partners a client would talk to), the Toyota group companies (separate
listed firms), and two firms that share only a word (Heilongjiang and Sichuan Xinda).
The gold standard caught one error of ours: a bare JANSSEN prefix also took JANSSEN-FRITSEN
(engineering) and JANSSEN DE JONG INFRA (construction); J&J's Janssen entities are now listed in full.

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

**After curating the names (8 Nov 2026):** 45,961 applicants; J&J unchanged at 229 families. Top of the
ranking by fractional share: Chinese Academy of Sciences 988.8, Toray 778.9 (was 572.5), Sinopec 465.3
(was 356.1), Sichuan University 392.0, Unitika 378.5, Mitsubishi Chemical 354.7 (spread over three names
before), LG Chem 325.2, Zhejiang University 307.1, Kaneka 305.9, Jiangnan University 300.2.
Originality is defined for 49,394 families (73%), generality for 45,158 (66%); both have median about
0.75. National Dong Hwa University (Taiwan) at 181.7 is unexpected for its size: check its families in Step 2.

## Query v3 run, PROD, 8 Nov 2026

74,055 families of invention patents, 65,880 in 2000-2025 (14,092 in the truncated years 2023-2025);
43,213 applicants after harmonisation, 170 families with no applicant; J&J on 224 families. CPC 540,567
rows, citations 583,091 forward and 667,531 backward, cited and citing CPC about 1.47 million rows each.
Superseded by the query v4 run below.

## Query v4 run, PROD, 11 Nov 2026

80,487 sector families (query v4, `docs/sector_query.md`); 76,255 families of invention patents,
67,657 in 2000-2025 (8,598 outside the window dropped; 14,493 in the truncated years 2023-2025);
44,102 applicants after harmonisation from 56,475 PATSTAT names, 178 families with no applicant;
J&J on 280 families (224 in v3: the medical keywords add its resorbable devices). CPC 549,561 rows,
citations 618,470 forward and 696,170 backward, cited and citing CPC about 1.53 million rows each,
first patent 56,475 applicants. Superseded by the query v5 run below.

## Query v5 run, PROD, 11 Nov 2026

76,127 sector families (query v5, `docs/sector_query.md`); 71,907 families of invention patents,
63,462 in 2000-2025 (8,445 outside the window dropped; 13,236 in the truncated years 2023-2025);
41,832 applicants after harmonisation from 53,681 PATSTAT names, 168 families with no applicant;
J&J on 259 families. CPC 497,725 rows, citations 587,317 forward and 647,511 backward, cited CPC
1,419,560 and citing CPC 1,458,292 rows, first patent 53,681 applicants. Superseded by the query v6 run below.

## Query v6 run, PROD, 15 Nov 2026

80,168 sector families (query v6 with the ipc route, `docs/sector_query.md`); 75,859 families of
invention patents, 66,154 in 2000-2025 (9,705 outside the window dropped; 13,628 in the truncated years
2023-2025); 42,570 applicants after harmonisation from 54,662 PATSTAT names, 172 families with no
applicant; J&J on 259 families. CPC 497,725 rows (unchanged: the ipc-route families have none),
citations 602,188 forward and 653,704 backward, cited CPC 1,427,049 and citing CPC 1,486,941 rows,
first patent 54,662 applicants. These are the numbers Steps 1-6 start from, once v6 is frozen.

**Rerun with the country and IPC rules (16 Nov 2026, D'Ettorre).** Same sector and same counts as above;
the new tables are `ipc` (524,496 rows) and `offices` (153,026 rows). 16,377 applicants with no known
country take the office of first filing of their families: 1.4% of applicant rows still have no
country (57% of the 2016 families had none before). 14,287 families with no CPC code take their IPC
codes, among them all the families of the ipc route. On the v3 data the same rules gave 16,205
applicants, 1.5% and 10,929 families: the rules behave the same on both queries.

## Open points

- `applicant_groups` holds the client, Medtronic, BASF and the pure players. The first top-25 is led by
  Chinese universities and Japanese chemical firms (Chinese Academy of Sciences, Toray, Sichuan
  University, Sinopec, Unitika, LG Chem, Kaneka): check their name variants in Step 2 (e.g. Sinopec).
- **Fractional share and individuals.** J&J holds 229 families but 125.3 in share: many of its families
  also list individuals as applicants. Until 2012, PCT filings named the inventors as applicants for the
  US, so fractional counts dilute firms with PCT filings before then. Decide in Step 2 whether
  individuals count in the denominator when a firm is on the same family.
- After the Step 2 ranking, repeat the variant check if new names enter the top 50.
