## Extra rules (proposed by Grillo, 20 Nov 2026; not yet approved by the team)

Decided from the EPO (2021) definition, not from the disagreements with any LLM. They settle the
"Rules to settle" of the labelling guide. Used in the prompt of the Step 3 LLM check
(notebooks/step3_llm_check.ipynb), as stated in the technical appendix.

1. **"Biodegradable" with no polymer named**: **1** if it is a plastic-like material or object and its
   biodegradability is claimed; **0** if it is paper, pulp, natural fibres or metal, or if
   biodegradability is only a detail.
2. **Crosslinked natural polymers vs hydrogels**: solid devices **1**; gels and injectable fillers **0**.
3. **Test or treatment methods**: **1** if specific to a bioplastic; **0** if the bioplastic is one item
   in a list.
4. **Drug carriers made of a resorbable polymer**: **1** (confirms the rule on PLA/PLGA microspheres).
