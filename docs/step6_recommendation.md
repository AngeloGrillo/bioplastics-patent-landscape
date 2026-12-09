# Step 6 · Recommendation

Draft for the deck, to be validated by the team. Evidence: `src/07_recommend.py`
(`outputs/tables/recommendation_profile.csv`), run on PROD on 9 Dec 2026 with Steps 3-5 of the same day
(query v7, LLM filter with the majority labels, EP-only families international: 22 firms and J&J).
First draft by D'Ettorre on 5 Dec (query v6); numbers updated to v7 on 9 Dec, the recommendation unchanged.

## The client's position

J&J sits with the **Challengers**, in 92% of the 1,000 replicates of the joint bootstrap: a strong
portfolio today (present score 0.61, above the median of the 22 firms) but a weak signal in its newest
filings (future score 0.23). Of all 23 firms, its future score falls furthest below what its present
score predicts (-0.34; Gunze -0.30, BD -0.15). Its competence is narrow and deep: medical resorbables,
with a revealed technological advantage (RTA) of 12.4. It has no advantage in any other segment, and
none at all in PHA (polyhydroxyalkanoates made by fermentation).

Its closest competitor has already moved. **Becton Dickinson** bought Tepha in 2021, the maker of P4HB,
a resorbable PHA for sutures and meshes. BD is now specialised in both medical resorbables (RTA 7.6)
and PHA (RTA 8.2), with a present score of 0.65 (4th; top 5 in 70% of the bootstrap replicates).
J&J and BD cite each other's patents (7 and 16 citations): they compete for the same technology.

## The pick: Teknor Apex (Danimer Scientific's PHA business)

| | Teknor Apex | J&J |
|---|---|---|
| Quadrant | **Leader** (in all 1,000 replicates) | Challenger |
| Present score | 0.78 (2nd; top 5 in 96% of replicates) | 0.61 |
| Future score | **0.75 (2nd of 22, after Eastman)** | 0.23 |
| PHA specialisation (RTA) | **9.4** | none |
| Breadth | 29 CPC subclasses, 6 of 7 segments | 22 subclasses, 4 segments |
| Citation centrality | cited by 588 other applicants | |
| Persistence | 16 years with filings | 23 |
| Proximity to J&J (cosine) | 0.15: far | 1 |
| Complementarity | 100% of its families in segments where J&J has no advantage | |

Teknor Apex bought Danimer Scientific's assets and patents out of Chapter 11 in June 2025, for about
$19 million. Danimer runs on as a separate entity under its own name. Its newest filings carry one of
the two strongest forward signals of the sector, and it is the cheapest Leader to reach.

## Recommendation: partner now, with an option to acquire

**A strategic partnership with Teknor Apex for medical-grade PHA, with an option to buy the Danimer
business:**
- an exclusive field-of-use licence for medical devices;
- co-development of a medical-grade resin;
- a supply agreement;
- a minority stake with a right of first refusal.

Why partner and not acquire outright (Teece, 1986):
- **J&J could not absorb the business yet.** Proximity is 0.15: Danimer's competences (fermentation,
  polymer production) are far from J&J's (device design, clinical and regulatory). Absorptive capacity
  is low (Cohen & Levinthal, 1990).
- **J&J already holds the complementary assets PHA needs to reach patients:** clinical evidence,
  regulatory approval, the Ethicon and DePuy Synthes sales channels. With those, J&J captures much of
  the value through a contract, without owning the plant.
- **The owner bought it in mid-2025 and keeps it separate:** an outright purchase now is unlikely and
  would be priced up. An option keeps the acquisition open once medical-grade PHA is proven.

## Three arguments, from the data

1. **It is strong on both axes, and the most stable Leader.** Present score 0.78, 2nd of 22 (top 5 in
   96% of the bootstrap replicates); future score 0.75, 2nd after Eastman. It is a Leader in all 1,000
   replicates of the joint bootstrap (both scores resampled together, Step 5), and its future score is
   0.08 above what its present score predicts.
   In the backtest the future score ranks the firms whose new filings will be cited: it beats size and
   trend there and ties past impact, and added to past impact it improves on it
   (`docs/step4_future_score.md`). Read x as the value of new filings, not as a growth forecast
   (`docs/step5_quadrant.md`).
2. **Its competence is hard to imitate.** It is specialised in PHA (RTA 9.4), broad (29 subclasses,
   6 of 7 segments), cited by 588 other applicants and filing for 16 years. Patel & Pavitt (1997):
   specialisation that persists is the signature of a core competence.
3. **It fills exactly J&J's gap, where J&J's own segment shrinks and its competitor already moved.**
   - Medical resorbables, J&J's one specialisation, decline: -5.2% a year since 2016, -9.3% outside
     China (Step 1); outside China every medical CPC group shrinks, sutures and implants materials
     (A61L31) by 14.9% a year (Step 2). PHA grows: +7.0% a year, +19.1% outside China. *(Steps 1-2
     numbers of 5 Dec, query v6: to update after the v7 rerun of Steps 1-2.)*
   - All of Teknor Apex's families sit in segments where J&J has no advantage (complementarity 100%),
     and J&J has none in PHA.
   - BD has PHA through Tepha. Without its own access to PHA, J&J's leadership in resorbables rests on
     older materials (PLA, PGA, PDO) in a shrinking segment, and its future score, 0.23, says so.

## Two risks

1. **Freedom to operate in medical PHA.** BD and Tepha hold the medical PHA (P4HB) patents.
   - J&J and BD cite each other: their claims overlap.
   - Danimer's portfolio is in packaging and general PHA (no RTA in medical resorbables), so a
     medical-grade resin has to be developed and cleared around Tepha's claims.
   - Mitigation: a freedom-to-operate opinion on Tepha's P4HB family before any exclusive licence;
     focus on PHA grades that are not P4HB (P3HB-co-HHx).
2. **Commercial and valuation risk.**
   - Danimer went bankrupt in 2025: its patents are strong, its business model was not.
   - The partnership depends on one supplier whose owner is a private compounder, and scaling
     medical-grade production may take years.
   - PHA is the most concentrated segment of the sector (the four largest hold 27.7% of its families
     outside China, Step 2, query v6): few sources, so dependency cuts both ways.
   - Mitigation: milestones in the contract, the option priced now at the 2025 asset value, and a
     second source. CJ CheilJedang is a Leader with an even higher PHA specialisation (RTA 11.9);
     Kaneka has 7.7.

## Alternatives considered

| Firm | Quadrant (present, future) | Why not the pick |
|---|---|---|
| Eastman | Leader (0.53, 0.79) | the highest future score and the most forward signal beyond its present (+0.28), but its strength is natural polymers (cellulose esters, RTA 9.4), with no advantage in PHA or medicine and the lowest proximity to J&J of the Leaders but Nestlé (0.08): it does not fill J&J's gap |
| Daicel | Leader (0.49, 0.74) | the same profile (natural polymers, cellulose acetate, RTA 11.1), and on the line between Leaders and Visionaries (51% of replicates) |
| CJ CheilJedang | Leader (0.62, 0.56) | strongest PHA specialist among the Leaders (RTA 11.9), but a large Korean conglomerate: a second-source supplier, not a target |
| Kaneka | Leader (0.64, 0.51) | PHBH (RTA 7.7), largest international portfolio; a Japanese chemical group, partner at most; a Leader in 77% of replicates |
| Evonik | Niche player (0.41, 0.31) | the materials supplier closest to J&J's field (medical resorbables RTA 8.2, proximity 0.25), but a weak forward signal and only 61% of its families are bioplastics: it would add more of what J&J has |
| Gunze | Niche player (0.36, 0.11) | the closest medical specialist (RTA 11.2; 9 and 19 citations with J&J), but the weakest forward signal (0.11): it would add more of what J&J has |
| Bio-on | Challenger (0.50, 0.27) | PHA specialist (RTA 15.7), but the company failed in 2019 |
| Becton Dickinson | Challenger (0.65, 0.43) | owns Tepha; J&J's competitor, not a target |
| Ultra V, 206 Ortho, Axogen | not on the quadrant | emerging medical players (Step 2), 3 to 7 families in 2020-2022: too small to score; worth a watch list |

Medtronic, Biotyx and Lifetech, alternatives in the draft of 5 Dec, are no longer among the firms with
query v7.

## The client's three questions

1. **How is the sector doing?** It grows 3.9% a year since 2016 (log-linear trend). China, two thirds
   of the families, is flat (+1.5%); the rest of the world grows 10.0% a year. Five firms lead today:
   Nestlé, Teknor Apex, SKC, BD and Kaneka (Step 3, query v7). *(Growth rates: Step 1, query v6.)*
2. **Which segments grow, which fade?** *(Step 1, query v6: to update after the v7 rerun.)*
   - Growing: bio-packaging (+23.2% a year), bio-sourced monomers (+12.3%), natural polymers
     (+7.4%, +27.5% outside China) and PHA (+7.0%, +19.1% outside China).
   - Mature: PLA (+2.8%).
   - Fading: medical resorbables (-5.2%, -9.3% outside China), where J&J is strong and BD has added
     PHA (Steps 1-2).
3. **Who are the emerging players to buy or partner with?** Teknor Apex (Danimer), as a partner with
   an option to acquire; CJ CheilJedang and Kaneka as second sources (Steps 4-6).

Sources on the Danimer sale: SpecialChem and Plastics News (June 2025); SC&H Capital (adviser to
Teknor Apex). Step 1 numbers from the run of 5 Dec 2026, after the degradable metals were dropped:
without the 695 metal-implant families the medical decline is steeper (-5.2% a year, -9.3% outside
China; -4.5% and -8.5% with them). Step 2 numbers from the rerun of the same day (topics: run of 28 Nov).
