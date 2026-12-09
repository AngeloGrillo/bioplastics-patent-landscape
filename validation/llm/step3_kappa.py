# Blind-label check of the Step 3 LLM filter (9 Dec 2026). Run from the repository root:
#   python validation/llm/step3_kappa.py   (reads validation/step3_llm_sheet_grillo.xlsx, kept off the repo: it holds the abstracts)
import sys
import pandas as pd
from sklearn.metrics import cohen_kappa_score

x = pd.read_excel("validation/step3_llm_sheet_grillo.xlsx", sheet_name="Etichette", dtype={"docdb_family_id": str})
x = x.rename(columns={"label_grillo (1/0)": "human", "Nota (facoltativa)": "note"})
x["docdb_family_id"] = x["docdb_family_id"].str.strip().astype("int64")
x["human"] = pd.to_numeric(x["human"], errors="coerce")
missing = x["human"].isna().sum()
print(f"{len(x)} families, {len(x) - missing} labelled by hand, {missing} empty")
if missing:
    sys.exit(f"the sheet is not complete: {missing} rows without a label (rows {list(x.index[x['human'].isna()] + 2)[:10]}...). "
             "No verdict on a partial sheet.")
bad = x["human"].notna() & ~x["human"].isin([0, 1])
if bad.any():
    sys.exit(f"values other than 0/1 in rows {list(x.index[bad] + 2)}")

orig = pd.read_csv("validation/step3_llm_labels.csv").drop_duplicates("docdb_family_id").set_index("docdb_family_id")["llm_label"]
maj = pd.read_csv("validation/step3_llm_labels_majority.csv").drop_duplicates("docdb_family_id").set_index("docdb_family_id")["llm_label"]
import os
if os.path.exists("validation/step3_llm_sheet_extra_labels.csv"):   # sheet families of firms that left with v7
    extra = pd.read_csv("validation/step3_llm_sheet_extra_labels.csv").set_index("docdb_family_id")
    orig = pd.concat([orig, extra["original"][~extra.index.isin(orig.index)]])
    maj = pd.concat([maj, extra["majority"][~extra.index.isin(maj.index)]])
x["llm_original"] = x["docdb_family_id"].map(orig)
x["llm_majority"] = x["docdb_family_id"].map(maj).fillna(x["llm_original"])
scored = x["docdb_family_id"].isin(pd.read_csv("validation/step3_llm_labels.csv")["docdb_family_id"])
no_llm = x["llm_original"].isna().sum()
if no_llm:
    print(f"WARNING: {no_llm} families of the sheet have no LLM label (ids changed by Excel?): "
          f"{x.loc[x['llm_original'].isna(), 'docdb_family_id'].head(5).tolist()}")

print(f"human: {int((x.human == 1).sum())} bioplastic, {int((x.human == 0).sum())} not")
for col in ("llm_original", "llm_majority"):
    d = x.dropna(subset=["human", col])
    k = cohen_kappa_score(d["human"].astype(int), d[col].astype(int))
    agree = (d["human"] == d[col]).mean()
    h1l0 = int(((d.human == 1) & (d[col] == 0)).sum()); h0l1 = int(((d.human == 0) & (d[col] == 1)).sum())
    print(f"human vs {col:13s}: {len(d)} families, agreement {agree:.1%}, kappa {k:.2f} "
          f"(human 1 / LLM 0: {h1l0}, human 0 / LLM 1: {h0l1})")
    if col == "llm_majority":
        ds = d[d["docdb_family_id"].isin(x.loc[scored, "docdb_family_id"])]
        print(f"  of which families of the firms scored on v7: {len(ds)}, kappa "
              f"{cohen_kappa_score(ds['human'].astype(int), ds[col].astype(int)):.2f}")
        dis = d[d["human"] != d[col]]
        noted = dis["note"].notna().sum()
        print(f"  disagreements with a note (borderline cases marked by the labeller): {noted} of {len(dis)}")
        rule = "MET: the LLM filter stays" if k >= 0.6 else "NOT MET: the main ranking goes back to the unfiltered v7 families (option B)"
        print(f"rule (kappa with the human >= 0.6, on the labels the filter uses): {rule}")

x[["docdb_family_id", "human", "note"]].rename(columns={"human": "label_grillo", "note": "note_grillo"}).to_csv(
    "validation/step3_llm_sheet_labels_grillo.csv", index=False)
print("-> validation/step3_llm_sheet_labels_grillo.csv (ids, labels and notes: no titles or abstracts)")
