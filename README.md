# Team 31 · Bioplastics · sector scouting for Johnson & Johnson

Team project for Innovation Management, Politecnico di Torino (A.Y. 2026/27), Team 31: Angelo Grillo, Davide D'Ettorre, Alper Karayaz, Most Marufatul Jannat Mim, Saba Zare Maivan. Personal copy; the labelling samples with PATSTAT titles and abstracts are not included.

## Question

Johnson & Johnson, an established company looking for growth, asks its investment bank:

1. How is the bioplastics sector doing overall?
2. Which segments are growing, and which are fading?
3. Who are the emerging players to acquire or partner with?

We answer with patent data from PATSTAT, queried on the EPO Technology Intelligence Platform (TIP).

## Team

| Student ID | Name |
|---|---|
| 351790 | Most Marufatul Jannat Mim |
| 364239 | Angelo Grillo (spokesperson) |
| 361291 | Davide D'Ettorre |
| 358812 | Saba Zare Maivan |
| 364094 | Alper Karayaz |

## How to run

The pipeline runs **on TIP** (`epo.tipdata.patstat` is only available there). Each team member runs it
on their own TIP account, which keeps its own `data/` and `outputs/`.

**Data.** PATSTAT Global on TIP, `env: PROD`. Edition: latest publication date in the database
9 Sep 2026 (read on TIP on 13 Dec 2026 with the snippet below). The
final numbers come from the run of 9 Dec 2026 (query v7), repeated on a second account on 10 Dec 2026
with identical results. The edition changed once during the project (between 27 Oct and 8 Nov 2026,
[`docs/sector_query.md`](docs/sector_query.md)).

**Getting the code onto TIP.** From a local clone, pack the branch to run (the SQL in `queries/` is left
out because `01_extract.py` writes it again from the config), upload the zip to the TIP home folder, and
unpack it there:

```bash
git archive --format=zip --prefix=team-31-bioplastics/ -o ../team-31-bioplastics.zip main -- . ':(exclude)queries'
```

```bash
cd ~ && unzip -o team-31-bioplastics.zip && cd team-31-bioplastics
```

**Packages.** TIP resets the packages installed with `pip` at every new session: run
`pip install -r requirements.txt` again each time you open TIP (pandas, numpy and the PATSTAT client are
preinstalled; `sentence-transformers` and `openai` are not).

**The steps,** in order. Steps 3-6 do not need Steps 1-2: after `01_extract.py` and `02_clean.py`
they run on their own, each after the one before.

```bash
pip install -r requirements.txt  # at every new TIP session
python src/01_extract.py        # Step 0: sector families, then their tables (both on TIP)
python src/01_extract.py text   # Step 0: English titles and abstracts, for NLP (optional)
python src/01b_validate_query.py sample    # Step 0: families to label by hand (precision)
python src/01b_validate_query.py recall    # Step 0: coverage of known pure players (recall)
python src/01b_validate_query.py evaluate  # Step 0: precision per route, after labelling
python src/01b_validate_query.py codes     # Step 0: text support of each core code
python src/01b_validate_query.py terms     # Step 0: families each candidate keyword adds
python src/02_clean.py          # families, applicants, classes, dates
python src/02_clean.py names    # name harmonisation scored on the course gold standard, variants to check
python src/03_landscape.py      # Steps 1-2: landscape, competition and topics (= step1, step2, topics)
python src/03_landscape.py step1   # Step 1 only: landscape and segment growth
python src/03_landscape.py step2   # Step 2 only: concentration, top and emerging applicants
python src/03_landscape.py topics  # Step 2 topics, assigned to the frozen centres in config/topic_centres_prod.npz
python src/03_landscape.py topics freeze   # recompute and overwrite the frozen centres (only on purpose)
python src/04_present_score.py  # Step 3: present score (y-axis), LLM filter included
python src/04_present_score.py checks   # Step 3: robustness checks (docs/step3_present_score.md)
python src/05b_science.py       # Step 4: closeness to science (optional: weight 0 in the score)
python src/05_future_score.py   # Step 4: future score (x-axis), our algorithm
python src/06_quadrant.py       # Step 5: Magic Quadrant
python src/07_recommend.py      # Step 6: core competences and fit with the client, for the recommendation
pytest                          # unit tests for the indicators (also run locally)
```

**PATSTAT edition.** To check it, print the latest publication date in the database on TIP (the
edition's cut-off), as recorded in the Data line above:

```bash
python -c "
import sys; sys.path.insert(0, 'src')
from sqlalchemy import func
from epo.tipdata.patstat.database.models import TLS201_APPLN as A
from config import load_config, patstat_session
with patstat_session(load_config()) as (patstat, db):   # 9999-12-31 marks 'not published'
    print(patstat.df(db.query(func.max(A.earliest_publn_date).label('latest_publication'))
                     .filter(A.earliest_publn_date < '9999-01-01')))
"
```

The sector (CPC codes, keywords, time window, TEST/PROD) is defined in
[`config/sector.yaml`](config/sector.yaml): change it there, not in the code.
Why each code is there, and how the query is validated: [`docs/sector_query.md`](docs/sector_query.md).
How to label the precision sample: [`docs/labelling_guide.md`](docs/labelling_guide.md).
What each extracted and cleaned table holds, and the cleaning rules: [`docs/data_tables.md`](docs/data_tables.md).
Full references of the works cited: [`docs/references.md`](docs/references.md).
Develop on `env: TEST`; switch to `env: PROD` only for the final numbers (PROD since 27 Oct 2026).

## Structure

```
team-31-bioplastics/
├── README.md
├── requirements.txt        pinned versions (from TIP)
├── deck/
│   └── Team31_Bioplastics_deck.pptx  the deck: 20 slides and a technical appendix of 29 (sections A-I)
├── config/
│   ├── sector.yaml         sector definition, counting rules, weights of the scores
│   └── topic_centres_prod.npz  frozen Step 2 topic centres (final run, 9 Dec 2026)
├── docs/                   one file per step: method, final results first, earlier runs in a History section
│   ├── sector_query.md     Step 0: rationale, sources and validation of the sector query
│   ├── labelling_guide.md  Step 0: how the precision sample was labelled
│   ├── data_tables.md      Step 0: what each extracted and cleaned table holds
│   ├── step1_landscape.md ... step6_recommendation.md, step2_pest.md
│   ├── references.md       full references (APA) of every work cited in the docs and the code
├── queries/                SQL actually run on TIP (query v7, committed instead of the data)
├── validation/             hand-labelled samples, recall checks, LLM labels and prompt (committed)
├── src/
│   ├── config.py           loads sector.yaml, opens the PATSTAT session
│   ├── indicators.py       pure indicator functions, unit-tested
│   ├── 01_extract.py       SQL queries run on TIP
│   ├── 01b_validate_query.py  precision and recall of the query
│   ├── 02_clean.py         families, applicants, dates
│   ├── 03_landscape.py     Steps 1-2
│   ├── 04_present_score.py Step 3, y-axis
│   ├── 05_future_score.py  Step 4, our algorithm, x-axis
│   ├── 05b_science.py      Step 4, closeness to science (reported, weight 0)
│   ├── 06_quadrant.py      Step 5, the Magic Quadrant
│   └── 07_recommend.py     Step 6, evidence for the recommendation
├── notebooks/              Step 1 exploration; Step 3 LLM check and its robustness test
├── tests/                  unit tests (run locally and on TIP)
├── data/                   PATSTAT extracts (git-ignored)
└── outputs/                figures/ and tables/ (git-ignored, regenerated by src/)
```

## Results

Final run on query v7 (PROD, 9 Dec 2026): 72,415 families extracted, 59,440 after cleaning; scores on
2016-2022 for 22 firms and J&J. Full answers in [`docs/step6_recommendation.md`](docs/step6_recommendation.md).

1. **How is the sector doing?** It grows 4.3% a year since 2016. China, two thirds of the families, is
   nearly flat (+1.7%); the rest of the world grows 11.3% a year
   ([Step 1](docs/step1_landscape.md)).
2. **Which segments grow, which fade?** Bio-packaging (+36.0% a year, driven by China), bio-sourced
   monomers, natural polymers and PHA grow; PLA is mature (+2.9%); medical resorbables, J&J's one
   specialisation, shrink (-6.3%) ([Steps 1-2](docs/step2_competition.md)).
3. **Who to buy or partner with?** Teknor Apex, owner of Danimer Scientific's PHA business since 2025:
   a Leader in all 1,000 bootstrap replicates, specialised in PHA (RTA 9.4), where J&J has no advantage
   and its competitor BD already moved. Recommendation: a partnership for medical-grade PHA with an option
   to acquire; CJ CheilJedang and Kaneka as second sources ([Steps 3-6](docs/step6_recommendation.md)).

The deck: [`deck/Team31_Bioplastics_deck.pptx`](deck/Team31_Bioplastics_deck.pptx) (20 slides, then a
technical appendix of 29 slides, sections A-I, with the method, the checks and the references).

## Submission

Deck `Team31_Bioplastics_deck.pdf`, pitch `Team31_Bioplastics_pitch.mp4`, and this repository at the
`v1.0-submission` tag. Deadline: **Sunday 20 December 2026**.

## Contribution and use of generative AI

**Who did what.** _Each member writes their own line._

| Member | Contribution |
|---|---|
| Most Marufatul Jannat Mim | see the commit history |
| Angelo Grillo (spokesperson) | **Step 0**: explored the query on PROD and found the families with no CPC code (China before 2016, Japan), which led to the IPC route of v6; tested a text model (SBERT, SetFit) and GPT-4.1-mini as labellers, and the closeness to scientific papers (OpenAlex corpus) asked by the professor; labelled part of the precision sample; wrote the extra labelling rules (20 Nov, 2 Dec); query v7. **Step 1**: built the first version (volume, technology mix, geography, appropriability), the fixes for missing countries and for families with no CPC code, and the reading of the 2016 jump as a classification change. **Step 3**: the checks of 2 Dec (self-citations, EP-only families, LLM check), the robustness test of the LLM filter and the 154 human labels. **Step 4**: the closeness-to-science test. Ran the final v7 pipeline on TIP, froze the reference topics, merged #16 and #17 into #18. Worked with Claude, which wrote much of this code; every change reviewed and run by me. |
| Davide D'Ettorre | **Step 0**: set up the repository and the first sector query with its validation tools; the extraction tables and the cleaning, verified on TIP PROD; query v3 and the precision sample; the labelling rules (8 Nov) and the calibration round; applicant country from the office of first filing and IPC codes for families without CPC; the rule dropping degradable metals. **Step 3**: the present score (four areas, percentile ranks, firms chosen by international families, a separate citation cohort for China, owners grouped, Danimer under Teknor Apex). **Step 4**: the future score from six signals and its backtest at 2013, 2015 and 2017. **Step 5**: the Magic Quadrant. **Step 6**: the fit indicators (RTA, proximity, complementarity) and the recommendation. **Final**: reran the Step 2 topic figure on my TIP with the frozen v7 topic centres; README, references checked on Crossref, the first deck and its technical appendix; merged the reviewed pull requests and folded in the team's reviews (Saba's tie fix, the deck review). Worked with Claude, which built Steps 3–6 from 20 Nov as the team decided; I ran the PROD runs on my TIP up to 5 Dec (the final v7 run is Angelo's) and opened each step for review by the others. |
| Saba Zare Maivan | **Step 0**: independently reviewed 31 patent-family labels, revised three classifications and identified six borderline cases that helped reveal ambiguities in the labelling rules; submitted the annotations for the team's validation sample. **Step 3**: reviewed the Present Score results and applicant-ownership assumptions, including the Danimer Scientific/Teknor Apex ownership issue. **Steps 3–6**: independently reproduced the final v7 scoring pipeline on TIP and checked the consistency of company rankings, present and future scores, quadrant positions and recommendation outputs. **Step 4**: independently audited the historical backtest, identified a row-order-dependent issue in the top-20% hit-rate calculation under tied scores, quantified its impact on the final v7 results, and contributed the tie-aware correction and three regression tests through PR #22. The correction passed all 154 tests, was independently verified and merged into main. Worked with ChatGPT for analysis and code development; reviewed the results and ran the numerical checks and tests on TIP. |
| Alper Karayaz | **Step 0**: opened the PRs for query v5 and the v6 IPC route, checked 30 labels of the IPC route families (25 of 30 correct) and checked that the 2016 jump comes mostly from China starting to use CPC codes. **Step 1**: reviewed Angelo's version, added the China versus rest of world split and trend statistics, and checked the decline of medical resorbables. **Step 2**: built it from scratch: concentration, entry and exit, top and emerging players, subfield growth, 30 abstract topics (embeddings and KMeans) and a sourced PEST table. Fixed the applicant cleaning bugs found on the way and set a topic stability rule (argued only if 0.6 or more on both runs). **Step 3**: reviewed the present score, fixed ownership groups and a tie bug, added bootstrap rank intervals. **Step 4**: reviewed the future score, added the kickoff's value test, fixed the bootstrap and rewrote hot fields. **Step 5**: reviewed the quadrant, added the joint bootstrap of both scores and the segment colours. **Step 6**: reviewed the recommendation and added alternatives and an emerging players watch list. Worked with Claude, which wrote much of this code; every change reviewed and run on TIP by me. |

**Generative AI in the work.**
- **Claude (Anthropic), through Claude Code**, wrote much of the code and the first drafts of the docs.
  From 20 Nov 2026 the team decided that Claude builds Steps 3-6 and that the members validate each step:
  each step went through pull requests reviewed by other members, and the final run was repeated on a
  second member's TIP account. Commits by Claude are marked (author Claude, or a `Co-Authored-By: Claude`
  line).
- **Step 0 labels.** The precision sample was labelled by Claude and checked by members; on some
  families members heard Claude's view before deciding, so that agreement is not independent
  ([`docs/sector_query.md`](docs/sector_query.md), [`docs/labelling_guide.md`](docs/labelling_guide.md)).
- **Step 3 LLM filter.** GPT-4.1-mini (OpenAI API) labelled whether each family of the scored firms is a
  bioplastic, with the professor's permission to send the abstracts (2 Dec 2026). Temperature 0, seed 31,
  every answer cached; tested by rewording the prompt and against 154 human labels made without the LLM's
  answers
  ([`docs/step3_present_score.md`](docs/step3_present_score.md)).
- **Not generative:** Sentence-BERT encoders for the Step 2 topics and the closeness to science.

The same statement goes on the deck.
