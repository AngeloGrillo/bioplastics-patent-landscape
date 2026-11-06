# Team 31 · Bioplastics — Sector scouting with patent data

Innovation Management · Politecnico di Torino · A.Y. 2026/27

**Client:** Johnson & Johnson
**Team:** Name Surname (s000000), Name Surname (s000000), ...

## The client's questions

1. How is the sector doing overall?
2. Which segments are growing, and which are fading?
3. Who are the emerging players to buy or partner with?

## Results (summary)

_To be filled in at the end: key figures, the Magic Quadrant, the recommendation._

## Repository structure

```
config/sector.yaml        all parameters (CPC codes, keywords, years, TIP environment)
src/sql/                  SQL queries run on PATSTAT via TIP (committed, data is not)
src/01_extract.py         run the queries on TIP, save raw extracts to data/raw/
src/02_clean.py           DOCDB families, priority year, applicant harmonisation
src/03_landscape.py       Steps 1–2: volumes, CPC mix, geography, HHI, entry, subfields
src/04_present_score.py   Step 3: influence, volume, success, globalization (y-axis)
src/05_future_score.py    Step 4: our forward-looking algorithm (x-axis)
src/06_quadrant.py        Step 5: Magic Quadrant figure
src/utils.py              shared helpers (config loading, paths, I/O)
notebooks/                exploration only, one notebook per person
tests/                    unit tests for the indicators
outputs/figures, tables   generated results
data/                     local only, never committed
```

## How to run

The extraction step must run **inside the EPO TIP platform** (it needs `epo.tipdata.patstat`).
All later steps can run anywhere once `data/` is populated.

```bash
pip install -r requirements.txt

python src/01_extract.py        # on TIP; set tip_env: TEST or PROD in config/sector.yaml
python src/02_clean.py
python src/03_landscape.py
python src/04_present_score.py
python src/05_future_score.py
python src/06_quadrant.py

pytest                          # run the indicator tests
```

## Data contract (output of `02_clean.py`)

Everyone downstream relies on these files and columns. Change them only with a PR the whole team reviews.

| File (`data/clean/`) | Key | Columns |
|---|---|---|
| `families.parquet` | `docdb_family_id` | `priority_year`, `n_jurisdictions`, `granted` (bool), `truncated` (bool) |
| `family_cpc.parquet` | `docdb_family_id`, `cpc` | `cpc_subclass` (4 chars), `cpc_group` |
| `family_applicants.parquet` | `docdb_family_id`, `applicant_id` | `applicant_name`, `country`, `applicant_type` |
| `citations.parquet` | `citing_family_id`, `cited_family_id` | `citing_year` |
| `texts.parquet` | `docdb_family_id` | `title`, `abstract` |

## Methodological choices

- **Unit of analysis:** DOCDB family (each invention counted once)
- **Time:** earliest priority year
- **Truncation:** the last 3 years are flagged as incomplete (18-month publication lag), not read as a decline
- **Applicants:** PATSTAT PSN/HAN fields plus our own subsidiary rules in `config/sector.yaml`

Full details are in the technical appendix of the deck.

## Team workflow

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Submission

Submitted version: tag `v1.0-submission`, commit `<hash>`.
