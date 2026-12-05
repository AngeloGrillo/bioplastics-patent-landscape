# Step 6 · Recommendation

Draft for the deck, to be validated by the team. Evidence: `src/07_recommend.py`
(`outputs/tables/recommendation_profile.csv`), run on PROD on 5 Dec 2026, with Steps 3-5 of the same day.

## The client's position

J&J sits with the **Challengers**, in all 1,000 replicates of the joint bootstrap: the second-strongest
portfolio today (present score 0.71) but a weak signal in its newest filings (future score 0.29). Of
all 31 firms, its future score falls furthest below what its present score predicts (-0.37; BD -0.24). Its competence is narrow and deep: medical
resorbables, with a revealed technological advantage (RTA) of 8.6. It has no advantage in any other
segment, and none at all in PHA (polyhydroxyalkanoates made by fermentation), the material where the
sector grows.

Its closest competitor has already moved. **Becton Dickinson** bought Tepha in 2021, the maker of P4HB,
a resorbable PHA for sutures and meshes. BD is now specialised in both medical resorbables (RTA 6.6)
and PHA (RTA 7.0), and is a Leader-level present score (0.70, top 5 in 84% of the bootstrap replicates).
J&J and BD cite each other's patents (13 and 18 citations): they compete for the same technology.

## The pick: Teknor Apex (Danimer Scientific's PHA business)

| | Teknor Apex | J&J |
|---|---|---|
| Quadrant | **Leader** | Challenger |
| Present score | 0.71 (2nd, tied; top 5 in 83% of replicates) | 0.71 |
| Future score | **0.78 (1st of 30)** | 0.29 |
| PHA specialisation (RTA) | **10.3** | none |
| Breadth | 31 CPC subclasses, 6 of 7 segments | 31 subclasses, 4 segments |
| Citation centrality | cited by 631 other applicants | |
| Persistence | 18 years with filings | 23 |
| Proximity to J&J (cosine) | 0.13: far | 1 |
| Complementarity | 100% of its families in segments where J&J has no advantage | |

Teknor Apex bought Danimer Scientific's assets and patents out of Chapter 11 in 2025, for about
$19 million. Danimer runs on as a separate entity under its own name. Its newest filings carry the strongest
forward signal of the sector, and it is the cheapest Leader to reach.

## Recommendation: partner now, with an option to acquire

**A strategic partnership with Teknor Apex for medical-grade PHA, with an option to buy the Danimer
business:**
- an exclusive field-of-use licence for medical devices;
- co-development of a medical-grade resin;
- a supply agreement;
- a minority stake with a right of first refusal.

Why partner and not acquire outright (Teece, 1986):
- **J&J could not absorb the business yet.** Proximity is 0.13: Danimer's competences (fermentation,
  polymer production) are far from J&J's (device design, clinical and regulatory). Absorptive capacity
  is low (Cohen & Levinthal, 1990).
- **J&J already holds the complementary assets PHA needs to reach patients:** clinical evidence,
  regulatory approval, the Ethicon and DePuy Synthes sales channels. With those, J&J captures much of
  the value through a contract, without owning the plant.
- **The owner bought it nine months ago and keeps it separate:** an outright purchase now is unlikely
  and would be priced up. An option keeps the acquisition open once medical-grade PHA is proven.

## Three arguments, from the data

1. **It is the strongest firm of the quadrant on the future axis, and among the top five today.**
   Future score 0.78, first of 30; present score 0.71, in the top 5 in 83% of the bootstrap replicates.
   It is a Leader in all 1,000 replicates of the joint bootstrap (both scores resampled together,
   Step 5 review), and its future score is 0.12 above what its present score predicts: its newest
   filings add more than its size today.
   In the backtest the future score ranks the firms whose new filings will be cited: it beats size and
   trend there and ties past impact (`docs/step4_future_score.md`). Read x as the value of new filings,
   not as a growth forecast (`docs/step5_quadrant.md`).
2. **Its competence is hard to imitate.** It is specialised in PHA (RTA 10.3), broad (31 subclasses,
   6 of 7 segments), cited by 631 other applicants and filing for 18 years. Patel & Pavitt (1997):
   specialisation that persists is the signature of a core competence.
3. **It fills exactly J&J's gap, where J&J's own segment shrinks and its competitor already moved.**
   - Medical resorbables, J&J's one specialisation, decline: -5.2% a year since 2016, -9.3% outside
     China (Step 1); outside China every medical CPC group shrinks, sutures and implants materials
     (A61L31) by 14.9% a year (Step 2). PHA grows: +7.0% a year, +19.1% outside China.
   - All of Teknor Apex's families sit in segments where J&J has no advantage (complementarity 100%),
     and J&J has none in PHA.
   - BD has PHA through Tepha. Without its own access to PHA, J&J's leadership in resorbables rests on
     older materials (PLA, PGA, PDO) in a shrinking segment, and its future score, 0.29, says so.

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
     outside China, Step 2): few sources, so dependency cuts both ways.
   - Mitigation: milestones in the contract, the option priced now at the 2025 asset value, and a
     second source. CJ CheilJedang is a Leader with an even higher PHA specialisation (RTA 12.6);
     Kaneka has 8.0.

## Alternatives considered

| Firm | Quadrant | Why not the pick |
|---|---|---|
| CJ CheilJedang | Leader (0.60, 0.56) | strongest PHA specialist (RTA 12.6), but a large Korean conglomerate: a second-source supplier, not a target |
| Kaneka | Leader (0.57, 0.55) | PHBH (RTA 8.0), largest international portfolio; a Japanese chemical group, partner at most |
| Gunze | Niche player (0.31, 0.14) | the closest medical specialist (RTA 7.9; 16 and 19 citations with J&J), but a weak forward signal (0.14): it would add more of what J&J has |
| Becton Dickinson | Challenger | owns Tepha; J&J's competitor, not a target |
| Medtronic | Niche player | J&J's competitor |
| Biotyx, Lifetech | Niche players | small Chinese device makers in resorbables, weak forward signal; Lifetech's scaffolds are iron |
| Ultra V, 206 Ortho, Axogen | not on the quadrant | emerging medical players (Step 2), 3 to 7 families in 2020-2022: too small to score; worth a watch list |

## The client's three questions

1. **How is the sector doing?** It grows 3.9% a year since 2016 (log-linear trend). China, two thirds
   of the families, is flat (+1.5%); the rest of the world grows 10.0% a year. Five firms lead today:
   Nestle, BASF, Teknor Apex, P&G and BD (Steps 1-3).
2. **Which segments grow, which fade?**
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
