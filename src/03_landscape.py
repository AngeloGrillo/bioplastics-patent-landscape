"""Steps 1-2 · General description of the sector and competitive landscape (run after 02_clean.py).

Step 1 (this file, written): the sector seen from its patents.
  volume      families per priority year and growth rate, the truncated years shaded, China apart
  technology  CPC subclass mix over time, top subclasses with their share early and late
  segments    families per segment of config/sector.yaml and their growth
  geography   applicant countries (fractional) and filing offices (where protection is sought)
  appropriability  how much the sector relies on patents: grants, multi-office filings, family size,
              applicant types; the patents-vs-secrecy paragraph of the deck builds on these numbers
Step 2: concentration (HHI per window), entry and exit, top and emerging applicants, subfield growth
  from CPC main groups and from topics of the abstracts; PEST is in the deck.

    python src/03_landscape.py          # Steps 1, 2 and the topics
    python src/03_landscape.py step1
    python src/03_landscape.py step2
    python src/03_landscape.py topics   # needs data/raw/text_*.parquet and sentence-transformers
    python src/03_landscape.py topics freeze   # cluster again and save the centres (the reference run)

Output: outputs/tables/s1_*.csv, s2_*.csv and outputs/figures/s1_*.png, s2_*.png. Every function takes
data frames and returns data frames, so the exploration notebook calls the same code as the script.

Two caveats every Step 1 figure carries:
- the last `years.truncated` priority years are incomplete (18-month publication lag): shaded, never
  read as a decline, and left out of every growth rate;
- Chinese families before about 2016 often have IPC but no CPC codes in PATSTAT, so a CPC-based query
  undercounts them: part of the Chinese rise is a classification artefact (docs/sector_query.md).
"""

import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, NullFormatter
import numpy as np
import pandas as pd

from config import DATA_DIR, FIGURES_DIR, ROOT, TABLES_DIR, ensure_dirs, load_config
from indicators import grant_rate, herfindahl

# Categorical colours in a fixed order (validated, colour-blind safe), grey for "other"
COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
OTHER = "#b4b3ad"
INK, MUTED = "#0b0b0b", "#52514e"


# ---------------------------------------------------------------- data

def load_processed(cfg, names=("families", "segments", "applicants", "cpc")):
    env = cfg["env"].lower()
    return {name: pd.read_parquet(DATA_DIR / "processed" / f"{name}_{env}.parquet") for name in names}


def load_offices(cfg, families):
    """Raw `offices` table (01_extract.py tables, since Nov 2026), limited to the families kept; None if missing."""
    path = DATA_DIR / "raw" / f"offices_{cfg['env'].lower()}.parquet"
    if not path.exists():
        return None
    offices = pd.read_parquet(path).rename(columns={"appln_auth": "office"})    # one row per family and office
    offices = offices[["docdb_family_id", "office"]].drop_duplicates()
    return offices[offices["docdb_family_id"].isin(families["docdb_family_id"])]


def periods(cfg):
    """Two halves of the complete years, split at split_year: (label, first, last)."""
    y, split = cfg["years"], cfg["split_year"]
    return [(f"{y['min']}-{split - 1}", y["min"], split - 1),
            (f"{split}-{y['last_complete']}", split, y["last_complete"])]


def period_of(years, cfg):
    out = pd.Series(pd.NA, index=years.index, dtype="object")
    for label, first, last in periods(cfg):
        out[years.between(first, last)] = label
    return out


def cagr(series, first, last):
    """Compound annual growth rate between two years of a series indexed by year (NaN if undefined)."""
    a, b = series.get(first, 0), series.get(last, 0)
    if a <= 0 or b <= 0 or last <= first:
        return float("nan")
    return (b / a) ** (1 / (last - first)) - 1


def trend(series, first, last):
    """Yearly growth of a log-linear fit over every year from first to last: unlike cagr, it does not
    hang on the two end years. Years with no family are left out (log undefined); NaN with fewer than 3."""
    s = series.reindex(range(first, last + 1))
    s = s[s > 0]
    if len(s) < 3:
        return float("nan")
    slope = np.polyfit(s.index.to_numpy(dtype=float), np.log(s.to_numpy(dtype=float)), 1)[0]
    return float(np.exp(slope) - 1)


def family_country(applicants):
    """Main country of each family: the country with the largest summed fractional share (unknown -> '??')."""
    df = applicants.assign(ctry=applicants["ctry"].fillna("??").replace("", "??"))
    shares = df.groupby(["docdb_family_id", "ctry"])["share"].sum().reset_index()
    shares = shares.sort_values(["docdb_family_id", "share", "ctry"], ascending=[True, False, True])
    return shares.drop_duplicates("docdb_family_id").set_index("docdb_family_id")["ctry"]


# ---------------------------------------------------------------- volume

def volume_by_year(families, applicants, cfg):
    """Families per priority year: total, China and the rest (fractional by applicant country), truncated flag.

    China is split by fractional share, so a family with one Chinese and one Japanese applicant gives
    0.5 to each column; families without any applicant count in `rest`. `unknown_country` is the part of
    `rest` whose applicants have no country (02_clean fills most of them from the office); `rest_known` = the
    rest with a known, non-Chinese country.
    """
    years = range(cfg["years"]["min"], cfg["years"]["max"] + 1)
    total = families.groupby("year").size().reindex(years, fill_value=0)
    cn_share = (applicants[applicants["ctry"] == "CN"].groupby("docdb_family_id")["share"].sum()
                .reindex(families["docdb_family_id"], fill_value=0).to_numpy())
    china = pd.Series(cn_share, index=families.index).groupby(families["year"]).sum().reindex(years, fill_value=0)
    blank = applicants["ctry"].isna() | (applicants["ctry"].astype(str).str.len() != 2)
    unk_share = (applicants[blank].groupby("docdb_family_id")["share"].sum()
                 .reindex(families["docdb_family_id"], fill_value=0).to_numpy())
    unknown = pd.Series(unk_share, index=families.index).groupby(families["year"]).sum().reindex(years, fill_value=0)
    table = pd.DataFrame({"families": total, "china": china.round(1), "rest": (total - china).round(1),
                          "unknown_country": unknown.round(1)})
    table["rest_known"] = (table["rest"] - table["unknown_country"]).round(1)
    table["china_pct"] = (100 * table["china"] / table["families"].where(table["families"] > 0)).round(1)
    table["yoy_pct"] = (100 * table["families"].pct_change()).round(1)
    table["truncated"] = table.index > cfg["years"]["last_complete"]
    if "route" in families:            # how the families entered the sector, e.g. core / broad / keyword / ipc
        by_route = families.groupby(["year", "route"]).size().unstack(fill_value=0).reindex(years, fill_value=0)
        table = table.join(by_route.add_prefix("route_"))
    table.index.name = "year"
    return table


def since_break(cfg):
    """(label, first, last) from cpc_break_year to the last complete year: growth free of the 2016 artefact."""
    first, last = cfg.get("cpc_break_year", cfg["split_year"]), cfg["years"]["last_complete"]
    return (f"{first}-{last}", first, last)


def growth_rates(volume, cfg):
    """CAGR of total, China and rest over the complete years, over each half and since cpc_break_year
    (the figure to quote: the halves straddle the 2016 classification jump), and the log-linear trend
    over the same years (`trend_*`, the safer figure when one end year is odd). Truncated years excluded."""
    spans = [(f"{cfg['years']['min']}-{cfg['years']['last_complete']}", cfg["years"]["min"],
              cfg["years"]["last_complete"])] + periods(cfg) + [since_break(cfg)]
    cols = ("families", "china", "rest_known")
    rows = {label: {**{f"cagr_{c}_pct": round(100 * cagr(volume[c], first, last), 1) for c in cols},
                    **{f"trend_{c}_pct": round(100 * trend(volume[c], first, last), 1) for c in cols}}
            for label, first, last in spans}
    table = pd.DataFrame(rows).T
    table.index.name = "period"
    return table


# ---------------------------------------------------------------- technology

def cpc_subclass_shares(cpc, families):
    """One row per (family, subclass) with weight 1/k: each family counts once, split over its k subclasses."""
    pairs = cpc[["docdb_family_id", "subclass"]].drop_duplicates()
    pairs = pairs.assign(weight=1 / pairs.groupby("docdb_family_id")["subclass"].transform("size"))
    return pairs.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")


def cpc_mix(cpc, families, cfg, top=7):
    """Fractional families per year in the `top` subclasses (over the complete years) and 'other'."""
    pairs = cpc_subclass_shares(cpc, families)
    complete = pairs[pairs["year"] <= cfg["years"]["last_complete"]]
    totals = complete.groupby("subclass")["weight"].sum().reset_index()
    leaders = totals.sort_values(["weight", "subclass"], ascending=[False, True])["subclass"].head(top)  # ties: A-Z
    pairs["group"] = pairs["subclass"].where(pairs["subclass"].isin(leaders), "other")
    years = range(cfg["years"]["min"], cfg["years"]["max"] + 1)
    mix = pairs.pivot_table(index="year", columns="group", values="weight", aggfunc="sum", fill_value=0)
    if "other" not in mix:
        mix["other"] = 0.0
    return mix.reindex(years, fill_value=0)[list(leaders) + ["other"]]


def cpc_coverage(cpc, families, cfg):
    """Families per year by where their classification comes from: CPC, IPC (no CPC code at all: about
    45% of the sector before 2016, mostly CN and JP national filings; 02_clean uses their IPC codes) or
    none (left out of the mix)."""
    years = range(cfg["years"]["min"], cfg["years"]["max"] + 1)
    scheme = cpc["scheme"] if "scheme" in cpc else pd.Series("cpc", index=cpc.index)
    with_cpc = cpc.loc[scheme.eq("cpc"), "docdb_family_id"]
    with_ipc = cpc.loc[scheme.eq("ipc"), "docdb_family_id"]
    ids = families["docdb_family_id"]
    source = pd.Series("none", index=families.index)
    source[ids.isin(with_ipc)] = "ipc"
    source[ids.isin(with_cpc)] = "cpc"
    table = (pd.crosstab(families["year"], source).reindex(index=years, columns=["cpc", "ipc", "none"], fill_value=0)
             .fillna(0).astype(int))
    total = table.sum(axis=1)
    table.insert(0, "families", total)
    table["without_cpc_pct"] = (100 * (table["ipc"] + table["none"]) / total.where(total > 0)).round(1)
    table.index.name = "year"
    table.columns.name = None
    return table


def top_subclasses(cpc, families, cfg, top=10):
    """Top subclasses over the complete years: fractional families, share of the sector in each half, shift.

    `families_any` is the full count (families with at least one symbol in the subclass), the number a
    reader checks most easily; `share_*` use fractional weights so the shares of all subclasses add to 100.
    """
    pairs = cpc_subclass_shares(cpc, families)
    pairs = pairs[pairs["year"] <= cfg["years"]["last_complete"]]
    pairs["period"] = period_of(pairs["year"], cfg)
    table = pd.DataFrame({"families_fractional": pairs.groupby("subclass")["weight"].sum().round(1),
                          "families_any": pairs.groupby("subclass")["docdb_family_id"].nunique()})
    labels = [label for label, _, _ in periods(cfg)]
    for label in labels:
        part = pairs[pairs["period"] == label]
        table[f"share_{label}_pct"] = (100 * part.groupby("subclass")["weight"].sum() / part["weight"].sum()).round(1)
    table = table.fillna(0).sort_values("families_fractional", ascending=False).head(top)
    table["shift_pp"] = (table[f"share_{labels[1]}_pct"] - table[f"share_{labels[0]}_pct"]).round(1)
    titles = cfg.get("cpc_subclass_titles", {})
    table.insert(0, "title", [titles.get(s, "") for s in table.index])
    table.index.name = "subclass"
    return table


# ---------------------------------------------------------------- segments

def segment_table(segments, families, cfg, applicants=None):
    """Families per segment (full count: a family in two segments counts in both), with growth.

    Only segments of config/sector.yaml; keyword families have no segment of their own. With the
    applicants, growth since cpc_break_year is also split by the main applicant country (China or the
    rest, `family_country`), with the log-linear trend next to the CAGR, and `china_share_pct` gives
    the Chinese share of the segment's families over those years: China is two thirds of the sector
    and flat after 2016, so the total hides how the rest of the world moves.
    """
    known = list(cfg["segments"])
    df = segments[segments["segment"].isin(known)][["docdb_family_id", "segment"]].drop_duplicates()
    df = df.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    if applicants is not None:
        df["cn"] = df["docdb_family_id"].map(family_country(applicants)).eq("CN")
    last = cfg["years"]["last_complete"]
    per_year = df.groupby(["segment", "year"]).size().unstack(fill_value=0)
    rows = []
    for seg in known:
        series = per_year.loc[seg] if seg in per_year.index else pd.Series(dtype=float)
        row = {"segment": seg, "families": int((df["segment"] == seg).sum()),
               "families_complete_years": int(series[series.index <= last].sum())}
        for label, first, end in periods(cfg):
            row[f"families_{label}"] = int(series[(series.index >= first) & (series.index <= end)].sum())
            row[f"cagr_{label}_pct"] = round(100 * cagr(series, first, end), 1)
        label, first, end = since_break(cfg)
        row[f"cagr_{label}_pct"] = round(100 * cagr(series, first, end), 1)
        row[f"trend_{label}_pct"] = round(100 * trend(series, first, end), 1)
        if applicants is not None:
            recent = df[(df["segment"] == seg) & df["year"].between(first, end)]
            for name, part in (("china", recent[recent["cn"]]), ("rest", recent[~recent["cn"]])):
                counts = part.groupby("year").size()
                row[f"cagr_{label}_{name}_pct"] = round(100 * cagr(counts, first, end), 1)
                row[f"trend_{label}_{name}_pct"] = round(100 * trend(counts, first, end), 1)
            row["china_share_pct"] = round(100 * recent["cn"].mean(), 1) if len(recent) else float("nan")
        rows.append(row)
    table = pd.DataFrame(rows).set_index("segment").sort_values("families", ascending=False)
    complete = families[families["year"] <= last]["docdb_family_id"].nunique()
    table["pct_of_sector"] = (100 * table["families_complete_years"] / complete).round(1)
    return table


# ---------------------------------------------------------------- geography

def applicant_countries(applicants, families, cfg, top=10):
    """Fractional families per applicant country, over the complete years and per half."""
    df = applicants.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    df = df[df["year"] <= cfg["years"]["last_complete"]].assign(ctry=lambda d: d["ctry"].fillna("??").replace("", "??"))
    df["period"] = period_of(df["year"], cfg)
    table = pd.DataFrame({"families_fractional": df.groupby("ctry")["share"].sum().round(1)})
    table["share_pct"] = (100 * table["families_fractional"] / table["families_fractional"].sum()).round(1)
    for label, _, _ in periods(cfg):
        part = df[df["period"] == label]
        table[f"share_{label}_pct"] = (100 * part.groupby("ctry")["share"].sum() / part["share"].sum()).round(1)
    table = table.fillna(0).sort_values("families_fractional", ascending=False)
    head = table.head(top)
    rest = table.iloc[top:].sum(numeric_only=True).rename("other")
    out = pd.concat([head, rest.to_frame().T]).round(1)
    out.index.name = "applicant_country"
    return out


def filing_offices(offices, families, cfg, top=10):
    """Share of families filed at each office (full count: one family is usually filed at several).

    WO is the PCT route, kept as a row of its own: it buys time before choosing national offices.
    """
    df = offices.merge(families[["docdb_family_id", "year"]], on="docdb_family_id")
    df = df[df["year"] <= cfg["years"]["last_complete"]]
    df["period"] = period_of(df["year"], cfg)
    n = families[families["year"] <= cfg["years"]["last_complete"]].assign(period=lambda d: period_of(d["year"], cfg))
    table = pd.DataFrame({"families": df.groupby("office")["docdb_family_id"].nunique()})
    table["pct_of_families"] = (100 * table["families"] / len(n)).round(1)
    for label, _, _ in periods(cfg):
        size = (n["period"] == label).sum()
        part = df[df["period"] == label]
        table[f"pct_{label}"] = (100 * part.groupby("office")["docdb_family_id"].nunique() / size).round(1)
    table = table.fillna(0).sort_values("families", ascending=False).head(top)
    table.index.name = "office"
    return table


# ---------------------------------------------------------------- appropriability

def appropriability(families, applicants, segments, cfg, min_age=5):
    """Indicators of how much the sector protects its inventions with patents, per group of families.

    Groups: all, main applicant country China vs rest, and each segment. Only complete years.
    - granted_pct: families with at least one grant, among those at least `min_age` years old at the
      data year `years.max` (`indicators.grant_rate`, as in Step 3; a younger family may still be
      under examination);
    - multi_office_pct: families filed at 2+ offices (WO not counted): protection bought abroad;
    - family_size_median: applications in the DOCDB family;
    - firm / university / individual: fractional share of the applicants' types.
    """
    last = cfg["years"]["last_complete"]
    fam = families[families["year"] <= last].copy()
    fam["country"] = fam["docdb_family_id"].map(family_country(applicants)).fillna("??")
    types = applicants.pivot_table(index="docdb_family_id", columns="type", values="share", aggfunc="sum", fill_value=0)

    groups = {"all": fam, "main applicant CN": fam[fam["country"] == "CN"],
              "main applicant not CN": fam[fam["country"] != "CN"]}
    seg_rows = segments[segments["segment"].isin(cfg["segments"])]
    for seg in cfg["segments"]:
        ids = seg_rows.loc[seg_rows["segment"] == seg, "docdb_family_id"]
        groups[f"segment {seg}"] = fam[fam["docdb_family_id"].isin(ids)]

    rows = []
    for name, g in groups.items():
        granted = grant_rate(g, as_of_year=cfg["years"]["max"], min_age=min_age)   # same rule as Step 3
        t = types.reindex(g["docdb_family_id"]).sum()
        row = {"group": name, "families": len(g), "granted_pct": round(100 * granted, 1),
               "multi_office_pct": round(100 * (g["n_offices"] >= 2).mean(), 1) if len(g) else float("nan"),
               "family_size_median": g["family_size"].median()}
        for kind in ("firm", "university", "individual"):
            row[f"{kind}_pct"] = round(100 * t.get(kind, 0) / t.sum(), 1) if t.sum() else float("nan")
        rows.append(row)
    return pd.DataFrame(rows).set_index("group")


# ---------------------------------------------------------------- figures

def _style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=16)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED)
    ax.grid(axis="y", color="#e6e5e1", linewidth=0.8)
    ax.set_axisbelow(True)


def _shade_truncated(ax, cfg):
    """Washes out the truncated years (over the data, so it also shows on area charts) and names them."""
    first, end = cfg["years"]["last_complete"] + 0.5, cfg["years"]["max"] + 0.5
    ax.axvspan(first, end, facecolor="white", alpha=0.55, edgecolor="none", zorder=3)
    ax.axvline(first, color=MUTED, linestyle="--", linewidth=0.8, zorder=4)
    ax.text((first + end) / 2, 1.01, "incomplete years", transform=ax.get_xaxis_transform(),
            ha="center", va="bottom", fontsize=8, color=MUTED)


def plot_volume(volume, cfg, path):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    known_rest = volume["rest_known"]
    ax.bar(volume.index, known_rest, color=COLOURS[0], width=0.8, label="applicants outside China")
    ax.bar(volume.index, volume["china"], bottom=known_rest, color=COLOURS[1], width=0.8,
           label="Chinese applicants", edgecolor="white", linewidth=0.5)
    ax.bar(volume.index, volume["unknown_country"], bottom=known_rest + volume["china"], color=OTHER, width=0.8,
           label="country unknown", edgecolor="white", linewidth=0.5)
    _style(ax, f"{cfg['sector']}: patent families per priority year", "families (fractional by country)")
    _shade_truncated(ax, cfg)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_cpc_mix(mix, cfg, path):
    share = 100 * mix.div(mix.sum(axis=1).where(lambda s: s > 0), axis=0)
    colours = COLOURS[: len(mix.columns) - 1] + [OTHER]
    titles = cfg.get("cpc_subclass_titles", {})
    labels = [f"{c} {titles.get(c, '')}".strip() for c in mix.columns]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.stackplot(share.index, share.T.fillna(0).to_numpy(), colors=colours, labels=labels,
                 edgecolor="white", linewidth=0.6)
    ax.set_ylim(0, 100)
    ax.set_xlim(share.index.min(), share.index.max())
    _style(ax, "Technology mix: share of families per subclass (CPC; IPC if no CPC)", "% of families (fractional)")
    _shade_truncated(ax, cfg)
    ax.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.0, 0.5), reverse=True)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_ranking(table, column, title, xlabel, path):
    data = table[column].iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.35 * len(data) + 1.2))
    ax.barh(data.index.astype(str), data.to_numpy(), color=COLOURS[0], height=0.7)
    for y, v in enumerate(data.to_numpy()):
        ax.text(v, y, f" {v:,.1f}", va="center", fontsize=8, color=MUTED)
    _style(ax, title, "")
    ax.set_xlabel(xlabel, color=MUTED)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#e6e5e1", linewidth=0.8)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- steps

def step1(cfg, data=None, offices=None, save=True):
    """All Step 1 tables (dict of data frames); with save, written to outputs/ with their figures."""
    data = data or load_processed(cfg)
    fam, apps, segs, cpc = data["families"], data["applicants"], data["segments"], data["cpc"]
    if offices is None and save:
        offices = load_offices(cfg, fam)

    t = {"volume": volume_by_year(fam, apps, cfg)}
    if "ctry_source" in apps:
        src = apps.merge(fam[["docdb_family_id", "year"]], on="docdb_family_id")
        t["country_source"] = (100 * src.groupby("year")["ctry_source"].value_counts(normalize=True)
                               .unstack(fill_value=0)).round(1)
    t["growth"] = growth_rates(t["volume"], cfg)
    t["cpc_mix"] = cpc_mix(cpc, fam, cfg)
    t["cpc_coverage"] = cpc_coverage(cpc, fam, cfg)
    t["top_subclasses"] = top_subclasses(cpc, fam, cfg)
    t["segments"] = segment_table(segs, fam, cfg, apps)
    t["applicant_countries"] = applicant_countries(apps, fam, cfg)
    if offices is not None:
        t["offices"] = filing_offices(offices, fam, cfg)
    t["appropriability"] = appropriability(fam, apps, segs, cfg)
    if not save:
        return t

    ensure_dirs()
    for name, table in t.items():
        table.to_csv(TABLES_DIR / f"s1_{name}.csv")
    plot_volume(t["volume"], cfg, FIGURES_DIR / "s1_volume.png")
    plot_cpc_mix(t["cpc_mix"], cfg, FIGURES_DIR / "s1_cpc_mix.png")
    plot_ranking(t["applicant_countries"].drop("other"), "share_pct", "Applicant countries",
                 "% of families (fractional), complete years", FIGURES_DIR / "s1_applicant_countries.png")
    if "offices" in t:
        plot_ranking(t["offices"], "pct_of_families", "Filing offices",
                     "% of families filed there, complete years", FIGURES_DIR / "s1_offices.png")

    v, g = t["volume"], t["growth"]
    last = cfg["years"]["last_complete"]
    print(f"Step 1 | {cfg['sector']} | env {cfg['env']} | {len(fam):,} families "
          f"({v.loc[:last, 'families'].sum():,} in complete years)")
    b = g.iloc[-1]
    print(f"CAGR {g.index[-1]} (after the CPC break): {b['cagr_families_pct']}% (China {b['cagr_china_pct']}%, "
          f"rest {b['cagr_rest_known_pct']}%); log-linear trend {b['trend_families_pct']}% (China "
          f"{b['trend_china_pct']}%, rest {b['trend_rest_known_pct']}%)")
    label = since_break(cfg)[0]
    seg = t["segments"]
    cols = [f"trend_{label}_pct", f"trend_{label}_china_pct", f"trend_{label}_rest_pct", "china_share_pct"]
    print(f"segments, log-linear trend {label} (% a year): all, China, rest; Chinese share of their families")
    print(seg[[c for c in cols if c in seg]].to_string())
    print(f"CAGR {g.index[0]}: {g.iloc[0]['cagr_families_pct']}% (China {g.iloc[0]['cagr_china_pct']}%, "
          f"rest {g.iloc[0]['cagr_rest_known_pct']}%); China {v.loc[last, 'china_pct']}% of {last} families, "
          f"country unknown {100 * v.loc[last, 'unknown_country'] / v.loc[last, 'families']:.1f}%")
    cov = t["cpc_coverage"].loc[:last]
    print(f"classification, complete years: {cov['cpc'].sum():,} families by CPC, {cov['ipc'].sum():,} by IPC "
          f"(no CPC code), {cov['none'].sum():,} with neither (left out of the CPC mix)")
    if "offices" not in t:
        print("offices: data/raw/offices_*.parquet missing, rerun `python src/01_extract.py tables`")
    print(f"-> {TABLES_DIR}/s1_*.csv, {FIGURES_DIR}/s1_*.png")
    return t


# ---------------------------------------------------------------- Step 2 · concentration

def windows(cfg):
    """Windows of cfg['window'] complete years, the last one ending at the last complete year; a
    partial window at the start is left out. Returns (label, first, last), oldest first."""
    w, first, last = cfg["window"], cfg["years"]["min"], cfg["years"]["last_complete"]
    return [(f"{s}-{s + w - 1}", s, s + w - 1) for s in range(last - w + 1, first - 1, -w)][::-1]


def concentration_measures(shares):
    """Concentration of one market from the fractional families of each applicant.

    hhi: Herfindahl-Hirschman Index on the 0-10,000 scale of antitrust practice (US 2010 merger
    guidelines: below 1,500 unconcentrated, above 2,500 highly concentrated); cr4_pct, cr10_pct: share
    of the 4 and 10 largest applicants; top and top_pct: the largest one.
    """
    shares = shares[shares > 0].sort_values(ascending=False)
    if shares.empty:
        return {"applicants": 0, "families": 0.0, "hhi": float("nan"), "cr4_pct": float("nan"),
                "cr10_pct": float("nan"), "top": None, "top_pct": float("nan")}
    total = shares.sum()
    return {"applicants": len(shares), "families": round(total, 1),
            "hhi": round(10_000 * herfindahl(shares)), "cr4_pct": round(100 * shares.head(4).sum() / total, 1),
            "cr10_pct": round(100 * shares.head(10).sum() / total, 1), "top": shares.index[0],
            "top_pct": round(100 * shares.iloc[0] / total, 1)}


def concentration(families, applicants, cfg, segments=None, exclude_types=("individual",)):
    """Concentration per window, over the whole sector and without China, or per segment.

    Market shares are fractional families, so co-filed families are split among their applicants.
    Individuals are left out by default: most are inventors named as applicants (US filings before
    2012), not competitors; shares are then taken among the other applicants. "Without China" leaves
    out the families whose main applicant country is China (`family_country`): Chinese families are two
    thirds of the sector, with many small universities, and they jump after the 2016 CPC break.
    """
    country = family_country(applicants)
    year = families.set_index("docdb_family_id")["year"]
    apps = applicants[~applicants["type"].isin(exclude_types)].copy()
    apps["year"] = apps["docdb_family_id"].map(year)
    apps["china"] = apps["docdb_family_id"].map(country).eq("CN")
    groups = [(None, apps)]
    if segments is not None:
        groups = []
        for seg in cfg["segments"]:
            ids = segments.loc[segments["segment"] == seg, "docdb_family_id"].unique()
            groups.append((seg, apps[apps["docdb_family_id"].isin(ids)]))
    rows = []
    for seg, part in groups:
        for label, first, last in windows(cfg):
            w = part[part["year"].between(first, last)]
            for scope, sub in (("all", w), ("without China", w[~w["china"]])):
                row = {"segment": seg, "window": label, "scope": scope}
                row.update(concentration_measures(sub.groupby("applicant")["share"].sum()))
                rows.append(row)
    out = pd.DataFrame(rows)
    return out.drop(columns="segment") if segments is None else out


# ---------------------------------------------------------------- Step 2 · entry and exit

def load_first_patent(cfg):
    """Raw `first_patent` table (01_extract.py tables): first priority year of each PSN in any field; None if missing."""
    path = DATA_DIR / "raw" / f"first_patent_{cfg['env'].lower()}.parquet"
    return pd.read_parquet(path).set_index("psn_id")["first_patent_year"] if path.exists() else None


def applicant_years(applicants, families, first_patent=None):
    """Per applicant: first and last priority year in the sector, and the first year of any patent
    (the earliest over its PSN names, from `first_patent`; NaN without the table)."""
    year = applicants["docdb_family_id"].map(families.set_index("docdb_family_id")["year"])
    out = year.groupby(applicants["applicant"]).agg(first_sector="min", last_sector="max")
    if first_patent is not None:
        out["first_any"] = applicants["psn_id"].map(first_patent).groupby(applicants["applicant"]).min()
    return out


def entry_table(applicants, families, cfg, first_patent=None, exclude_types=("individual",), horizon=3, burn_in=5):
    """Entry and exit per priority year, complete years only.

    - entrants: applicants whose first family in the sector has this priority year; new_to_patenting:
      those of them with no patent in any field before (slide definition; needs `first_patent`).
    - entrants_pct: entrants among the applicants filing that year; entrant_families_pct: fractional
      families of the year that belong to entrants; entrants_china_pct: entrants with country CN.
    - gone_pct: entrants of the year with no further family in the sector in the next `horizon`
      years (the rate of disappearance); NaN for the last `horizon` complete years, not yet observable.
    - single_family_pct: entrants of the year with one family in the sector in all the data. An upper
      bound of the one-shot players: an unmerged name variant also looks like a one-family entrant;
      for the last years, some will still file again.
    - post_split_pct: fractional families of the year held by applicants that entered from
      cfg['split_year'] on (Step 2 split of incumbents and entrants).
    - left_censored: the first `burn_in` years of the data, where every applicant looks new.
    Individuals are left out by default, as in `concentration`.
    """
    a = applicants[~applicants["type"].isin(exclude_types)].copy()
    a["year"] = a["docdb_family_id"].map(families.set_index("docdb_family_id")["year"])
    first, last = cfg["years"]["min"], cfg["years"]["last_complete"]
    yrs = applicant_years(a, families, first_patent)
    country = a.groupby("applicant")["ctry"].first()
    seen = a.groupby("applicant")["year"].apply(lambda y: set(y.dropna().astype(int)))
    n_families = a.groupby("applicant")["docdb_family_id"].nunique()
    a["first_sector"] = a["applicant"].map(yrs["first_sector"])
    rows = []
    for y in range(first, last + 1):
        now = a[a["year"] == y]
        active = now["applicant"].unique()
        new = yrs.index[yrs["first_sector"] == y]
        row = {"year": y, "applicants": len(active), "entrants": len(new),
               "entrants_pct": round(100 * len(new) / len(active), 1) if len(active) else float("nan"),
               "entrant_families_pct": round(100 * now.loc[now["first_sector"] == y, "share"].sum()
                                             / now["share"].sum(), 1) if len(now) else float("nan"),
               "entrants_china_pct": round(100 * country.reindex(new).eq("CN").mean(), 1) if len(new) else float("nan")}
        if "first_any" in yrs:
            row["new_to_patenting"] = int((yrs.loc[new, "first_any"] >= y).sum())
        row["single_family_pct"] = round(100 * n_families.reindex(new).eq(1).mean(), 1) if len(new) else float("nan")
        if y <= last - horizon and len(new):
            again = seen.reindex(new).map(lambda s: any(y < t <= y + horizon for t in s))
            row["gone_pct"] = round(100 * (1 - again.mean()), 1)
        else:
            row["gone_pct"] = float("nan")
        row["post_split_pct"] = (round(100 * now.loc[now["first_sector"] >= cfg["split_year"], "share"].sum()
                                       / now["share"].sum(), 1) if y >= cfg["split_year"] and len(now) else float("nan"))
        row["left_censored"] = y < first + burn_in
        rows.append(row)
    return pd.DataFrame(rows).set_index("year")


SCOPES = (("all", "all applicants", COLOURS[5]), ("without China", "outside China", COLOURS[0]))


def _end_labels(ax, ends):
    """Name each line at its last point (direct labels, in the text colour; the marker carries the hue).
    ends: (x, y, text, colour) per line; two labels closer than 6% of the y range are pushed apart."""
    low, high = ax.get_ylim()
    close = len(ends) == 2 and abs(ends[0][1] - ends[1][1]) < 0.06 * (high - low)
    for (x, y, text, colour), other in zip(ends, ends[::-1]):
        dy = (7 if y >= other[1] else -7) if close else 0
        ax.plot([x], [y], marker="o", markersize=5, color=colour)
        ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points", va="center", fontsize=8, color=INK)


def plot_concentration_entry(conc, entry, entry_rest, cfg, path):
    """Step 2 figure: concentration per window (HHI and CR4, all applicants and outside China) and
    entry per year (entrants and the share of them gone within 3 years), individuals left out.
    The left-censored years are not drawn; the CPC break is marked on the yearly panels."""
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for ax, col, title, ylabel in ((axes[0, 0], "hhi", "Concentration: HHI per window",
                                    "HHI (0-10,000); below 1,500 is unconcentrated"),
                                   (axes[0, 1], "cr4_pct", "Share of the 4 largest applicants (CR4)",
                                    "% of fractional families")):
        ends = []
        for scope, name, colour in SCOPES:
            c = conc[conc["scope"] == scope]
            x = range(len(c))
            ax.plot(list(x), c[col].to_numpy(), color=colour, linewidth=2, marker="o", markersize=4, label=name)
            ends.append((len(c) - 1, c[col].iloc[-1], name, colour))
        ax.set_xticks(list(x))
        ax.set_xticklabels(c["window"], fontsize=8)
        ax.set_ylim(bottom=0)
        _end_labels(ax, ends)
        ax.set_xlim(-0.3, len(c) + 0.9)
        _style(ax, title, ylabel)
    rest = entry_rest[~entry_rest["left_censored"]]
    allr = entry[~entry["left_censored"]]
    for ax, col, title, ylabel in ((axes[1, 0], "entrants", "Entrants: applicants with a first family that year",
                                    "applicants"),
                                   (axes[1, 1], "gone_pct", "Entrants gone within 3 years",
                                    "% of the year's entrants")):
        ends = []
        for (scope, name, colour), e in zip(SCOPES, (allr, rest)):
            d = e[col].dropna()
            ax.plot(d.index, d.to_numpy(), color=colour, linewidth=2, label=name)
            ends.append((d.index[-1], d.iloc[-1], name, colour))
        brk = cfg.get("cpc_break_year")
        if brk:
            ax.axvline(brk, color=MUTED, linewidth=0.8, linestyle=":")
            ax.annotate("CPC break", (brk, 0), xycoords=("data", "axes fraction"), xytext=(3, 4),
                        textcoords="offset points", fontsize=7.5, color=MUTED)
        ax.set_ylim(0, 100) if col.endswith("_pct") else ax.set_ylim(bottom=0)
        ax.set_xlim(allr.index.min() - 0.5, allr.index.max() + 3)
        ax.set_xticks(list(range(allr.index.max(), allr.index.min() - 1, -3))[::-1])
        _end_labels(ax, ends)
        _style(ax, title, ylabel)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper right", frameon=False, ncol=2, fontsize=9)
    fig.text(0.01, 0.005, "Individuals left out; fractional families. Gone: no family in the sector in the next "
             "3 years (not yet observable for the last 3 complete years).", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- Step 2 · emerging players

NAME_TYPES = [   # checked in this order on the cleaned name, for applicants PATSTAT leaves without a sector
    ("university", r"\bUNIV|\bUNIVERSIT|\bCOLLEGE\b|\bSCHOOL\b|\bPOLYTECHNIC\b"),
    ("hospital", r"\bHOSPITAL\b|\bCLINIC\b"),
    ("government / non-profit", r"\bINSTITUTE\b|\bINSTITUT\b|\bACADEMY\b|\bCENTRE\b|\bCENTER\b|\bCOUNCIL\b|"
                                r"\bFOUNDATION\b|\bLABORATORY\b|\bCNRS\b|\bAGENCY\b"),
    ("firm", r"\bTECHNOLOG|\bTECH\b|\bMATERIAL|\bCHEMICAL|\bINDUSTR|\bGROUP\b|\bBIO|\bPHARM|\bMEDICAL\b|"
             r"\bPLASTIC|\bPACKAG|\bENTERPRISE|\bHOLDING|\bPRODUCTS?\b|\bMANUFACTUR|\bTRADING\b|\bPAPER\b"),
]


def guess_type(name, kind):
    """The applicant type, guessed from the name when PATSTAT gives none (`unknown`): many recent
    applicants have no sector yet (Step 1, medical decline). Other types are kept as they are."""
    if kind != "unknown":
        return kind
    for label, pattern in NAME_TYPES:
        if re.search(pattern, str(name)):
            return label
    return "unknown"


def emerging_players(applicants, families, segments, cfg, segment=None, scope="all", n=None, scored=None,
                     first_patent=None, max_before=2, new_since=None):
    """Players that were not established in the sector before cfg['split_year'], stayed and file
    abroad, largest first.

    Eligible: at most `max_before` families before split_year (a firm with one early filing, like 206
    Ortho in 2010, is not an incumbent); families in at least two different priority years up to
    years.max (the incomplete last years count here: one family is enough to show a player is still
    there); at least one international family (2+ offices, as Step 3). Individuals are left out.
    Ranked by fractional families in the last window of complete years. With `segment`, families and
    ranking are those of that segment; eligibility stays sector-wide. scope "without China" drops
    applicants whose country is CN. `scored`: the Step 3 firms, to flag those Step 3 does not score.

    With `first_patent`, first_patent_year is the applicant's first patent in any field, and kind tells
    a new player (first patent from `new_since`, by default split_year minus 5) from an established
    patent filer that came into bioplastics late: a firm diversifying (Michelin, first patent 1890, first
    bioplastics family 2016), a medtech firm entering resorbables, or a university new to the field.
    """
    f = families.set_index("docdb_family_id")
    a = applicants[applicants["type"] != "individual"].copy()
    a["year"] = a["docdb_family_id"].map(f["year"])
    a["intl"] = a["docdb_family_id"].map(f["n_offices"]).ge(cfg["present_score"].get("min_offices", 2))
    if scope == "without China":
        a = a[a["ctry"] != "CN"]
    g = a.groupby("applicant")
    split = cfg["split_year"]
    before = f"families_before_{split}"
    stats = pd.DataFrame({"first_year": g["year"].min(), "years_active": g["year"].nunique(),
                          before: a[a["year"] < split].groupby("applicant")["docdb_family_id"].nunique(),
                          "intl_families": a[a["intl"]].groupby("applicant")["docdb_family_id"].nunique()})
    stats[[before, "intl_families"]] = stats[[before, "intl_families"]].fillna(0).astype(int)
    last = cfg["years"]["last_complete"]
    ok = stats[stats[before].le(max_before) & stats["first_year"].le(last) & stats["years_active"].ge(2)
               & stats["intl_families"].ge(1)]
    rows = a[a["applicant"].isin(ok.index) & a["year"].le(last)]
    seg = segments[segments["segment"].isin(cfg["segments"])][["docdb_family_id", "segment"]].drop_duplicates()
    if segment is not None:
        rows = rows[rows["docdb_family_id"].isin(seg.loc[seg["segment"] == segment, "docdb_family_id"])]
    w_label, w_first, w_last = windows(cfg)[-1]
    out = pd.DataFrame({
        "families": rows.groupby("applicant")["share"].sum(),
        f"families_{w_label}": rows[rows["year"].between(w_first, w_last)].groupby("applicant")["share"].sum(),
    }).fillna(0).round(1)
    out = out[out[f"families_{w_label}"] > 0].join(ok)
    out = out.sort_values([f"families_{w_label}", "families"], ascending=False).head(n or cfg["top_n"])
    return describe_applicants(out, a, seg, cfg, first_patent, scored, new_since)


def describe_applicants(out, a, seg, cfg, first_patent=None, scored=None, new_since=None):
    """Columns that describe the applicants of a top table (its index): type (PATSTAT sector, else
    guessed from the name, `type_from_name`), country, main segment, first patent in any field and
    kind (new from `new_since`, by default split_year minus 5, else established), and in_step3."""
    mine = a[a["applicant"].isin(out.index)]
    known = mine[mine["type"] != "unknown"].groupby("applicant")["type"].agg(lambda x: x.value_counts().index[0])
    kind = known.reindex(out.index).fillna("unknown")        # the most frequent sector PATSTAT gives
    out["type"] = [guess_type(name, k) for name, k in kind.items()]
    out["type_from_name"] = kind.eq("unknown") & out["type"].ne("unknown")
    out["country"] = mine.groupby("applicant")["ctry"].first().reindex(out.index)
    if first_patent is not None:
        first_any = mine["psn_id"].map(first_patent).groupby(mine["applicant"]).min().reindex(out.index)
        out["first_patent_year"] = first_any
        since = new_since if new_since is not None else cfg["split_year"] - 5
        out["kind"] = np.where(first_any.isna(), "unknown", np.where(first_any >= since, "new", "established"))
    main = seg.merge(mine[["docdb_family_id", "applicant"]], on="docdb_family_id")
    out["main_segment"] = main.groupby("applicant")["segment"].agg(lambda x: x.value_counts().index[0]).reindex(out.index)
    if scored is not None:
        out["in_step3"] = out.index.isin(scored)
    return out


def top_applicants(applicants, families, segments, cfg, scope="all", n=None, first_patent=None, scored=None):
    """The largest applicants since the CPC break (slide: top applicants with type and country).

    Fractional families over the years since cpc_break_year, the same years as Step 3; share_pct of
    all the fractional families of non-individual applicants in that scope; intl_pct: share of the
    applicant's families filed at 2+ offices (WO not counted), as Step 3; the last window to show who
    is still growing; first_year in the sector. Individuals are left out; scope "without China" drops
    applicants whose country is CN.
    """
    f = families.set_index("docdb_family_id")
    a = applicants[applicants["type"] != "individual"].copy()
    a["year"] = a["docdb_family_id"].map(f["year"])
    a["intl"] = a["docdb_family_id"].map(f["n_offices"]).ge(cfg["present_score"].get("min_offices", 2))
    if scope == "without China":
        a = a[a["ctry"] != "CN"]
    label, first, last = since_break(cfg)
    w_label, w_first, w_last = windows(cfg)[-1]
    rows = a[a["year"].between(first, last)]
    g = rows.groupby("applicant")
    out = pd.DataFrame({f"families_{label}": g["share"].sum()})
    out["share_pct"] = 100 * out[f"families_{label}"] / out[f"families_{label}"].sum()
    out = out.sort_values(f"families_{label}", ascending=False).head(n or cfg["top_n"])
    top = rows[rows["applicant"].isin(out.index)]
    out[f"families_{w_label}"] = top[top["year"].between(w_first, w_last)].groupby("applicant")["share"].sum()
    out["intl_pct"] = 100 * top.groupby("applicant")["intl"].mean()
    out["first_year"] = a[a["applicant"].isin(out.index)].groupby("applicant")["year"].min()
    out = out.fillna({f"families_{w_label}": 0}).round(1)
    seg = segments[segments["segment"].isin(cfg["segments"])][["docdb_family_id", "segment"]].drop_duplicates()
    return describe_applicants(out, a, seg, cfg, first_patent, scored)


# ---------------------------------------------------------------- Step 2 · subfields

INDEXING_CODE = re.compile(r"^[A-H]\d{2}[A-Z]2\d{3}")    # C08L2201, A61L2430...: the 2000-series of a subclass


def is_technology(code):
    """False for CPC indexing codes (2000-series, which tag properties or uses, not a technology) and
    section Y (tags such as Y02W, climate change mitigation): how often an office assigns them moves
    with its practice, not with the technology (the Chinese office used C08L2205 23% less a year)."""
    return not (INDEXING_CODE.match(code) or code.startswith("Y"))


def subfield_growth(cpc, families, applicants, cfg, ids=None, top=25, level="main_group", technology_only=True):
    """The largest CPC groups since the CPC break and how fast they grow, in all and outside China.

    Full count: a family counts in every group it carries, so share_pct (of the families in scope) adds
    to more than 100. trend_*: log-linear yearly growth over cpc_break_year to the last complete year,
    for all families, Chinese ones and the others (main applicant country, `family_country`).
    `ids` limits the families (a segment); `level` is main_group (C08L67) or cpc (the full symbol).
    Titles from cfg['cpc_group_titles'] where given. technology_only leaves out indexing codes and
    section Y (`is_technology`).
    """
    label, first, last = since_break(cfg)
    fam = families[families["year"].between(first, last)]
    if ids is not None:
        fam = fam[fam["docdb_family_id"].isin(ids)]
    fam = fam.assign(cn=fam["docdb_family_id"].map(family_country(applicants)).eq("CN").to_numpy())
    codes = cpc[["docdb_family_id", level]].drop_duplicates()
    if technology_only:
        codes = codes[codes[level].map(is_technology)]
    pairs = codes.merge(fam[["docdb_family_id", "year", "cn"]], on="docdb_family_id")
    size = pairs.groupby(level)["docdb_family_id"].nunique().sort_values(ascending=False).head(top)
    years = range(first, last + 1)
    titles = cfg.get("cpc_group_titles", {})
    rows = []
    for group, n in size.items():
        p = pairs[pairs[level] == group]
        row = {level: group, "title": titles.get(group, ""), "families": int(n),
               "share_pct": round(100 * n / len(fam), 1), "china_share_pct": round(100 * p["cn"].mean(), 1)}
        for name, part in (("", p), ("_china", p[p["cn"]]), ("_rest", p[~p["cn"]])):
            counts = part.groupby("year")["docdb_family_id"].nunique().reindex(years, fill_value=0)
            row[f"trend_{label}{name}_pct"] = round(100 * trend(counts, first, last), 1)
        rows.append(row)
    return pd.DataFrame(rows).set_index(level)


def plot_subfield_map(table, cfg, path, label_largest=6, label_fastest=5):
    """Growth map: share of the sector (x, log) against yearly growth (y), all and outside China; the
    area of a bubble is the number of families. Labelled with their code: the largest groups and, in
    each panel, the fastest growing ones (titles in s2_subfield_growth.png and the table)."""
    span = since_break(cfg)[0]
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, (col, title) in zip(axes, ((f"trend_{span}_pct", "all families"),
                                       (f"trend_{span}_rest_pct", "families outside China"))):
        ax.scatter(table["share_pct"], table[col], s=table["families"] / table["families"].max() * 800,
                   color=COLOURS[0], alpha=0.5, edgecolor="white", linewidth=0.6)
        shown = list(dict.fromkeys(list(table.index[:label_largest]) + list(table[col].nlargest(label_fastest).index)))
        for i, code in enumerate(shown):
            r = table.loc[code]
            ax.annotate(code, (r["share_pct"], r[col]), xytext=(7, 5 if i % 2 else -10), textcoords="offset points",
                        fontsize=7.5, color="#333333")
        ax.axhline(0, color=MUTED, linewidth=0.8)
        ax.set_xscale("log")
        ax.set_xlim(table["share_pct"].min() / 1.3, table["share_pct"].max() * 1.6)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        _style(ax, f"CPC main groups {span}: {title}", "growth, % a year (log-linear trend)")
        ax.set_xlabel("share of all the sector's families, % (log scale)", color=MUTED)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_subfield_growth(table, cfg, path, titles=None, heading="Growth of the largest CPC main groups",
                         min_families=100):
    """One row per CPC main group (or topic), sorted by growth outside China: growth outside China and
    in China, with the short title; the gap between the two markers is the story of each subfield.
    `titles` maps the index to a short title (default: cfg['cpc_group_titles']). With families_china
    and families_rest columns, a trend on fewer than `min_families` families is drawn hollow."""
    span = since_break(cfg)[0]
    titles = cfg.get("cpc_group_titles", {}) if titles is None else titles
    t = table.sort_values(f"trend_{span}_rest_pct")
    labels = [f"{code}  {titles.get(code, '')}".strip() for code in t.index]
    y = range(len(t))
    fig, ax = plt.subplots(figsize=(9, 0.32 * len(t) + 1.4))
    ax.hlines(list(y), t[f"trend_{span}_china_pct"], t[f"trend_{span}_rest_pct"], color="#d9d8d3", linewidth=2)
    thin = False
    for part, colour, name in (("rest", COLOURS[0], "outside China"), ("china", COLOURS[1], "China")):
        x = t[f"trend_{span}_{part}_pct"].to_numpy()
        small = (t[f"families_{part}"] < min_families).to_numpy() if f"families_{part}" in t else np.zeros(len(t), bool)
        thin = thin or small.any()
        ys = np.arange(len(t))
        ax.scatter(x[~small], ys[~small], color=colour, s=36, zorder=3, label=name)
        ax.scatter(x[small], ys[small], facecolor="white", edgecolor=colour, linewidth=1.3, s=36, zorder=3)
    if thin:
        ax.scatter([], [], facecolor="white", edgecolor=MUTED, s=36, label=f"fewer than {min_families} families")
    ax.axvline(0, color=MUTED, linewidth=0.8)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=8)
    _style(ax, f"{heading}, {span}", "")
    ax.set_xlabel("% a year (log-linear trend)", color=MUTED)
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(1.0, 0.0), fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- topics from the abstracts

# Words every patent abstract uses: they would top every topic's terms and tell nothing apart.
PATENT_STOPWORDS = [
    "invention", "inventions", "present", "disclosed", "discloses", "disclose", "disclosure", "provided",
    "provides", "provide", "providing", "relates", "related", "relating", "utility", "model", "method",
    "methods", "comprising", "comprises", "comprise", "including", "includes", "wherein", "thereof",
    "according", "embodiment", "embodiments", "used", "use", "using", "obtained", "obtain", "prepared",
    "preparation", "preparing", "steps", "step", "following", "parts", "weight", "mass", "ratio",
    "content", "range", "good", "high", "low", "simple", "effect", "effectively", "advantages", "advantage",
    "problem", "solved", "technical", "field", "belongs", "process", "product", "products", "material",
    "materials", "having", "makes", "make", "made", "able", "certain", "selected", "group", "consisting",
    "based", "respectively", "particularly", "especially", "preferably", "further", "addition", "added",
    "adding", "mixture", "mixing", "mixed", "raw", "solves", "realizes", "improved", "improves", "improve",
]
TEXT_MODEL = "all-MiniLM-L6-v2"


def family_texts(text, families, cfg):
    """English title and abstract of each family from cpc_break_year to the last year of data: the
    documents of the topic model. Families with no English abstract are left out (about 2% of them)."""
    first = since_break(cfg)[1]
    ids = families.loc[families["year"].between(first, cfg["years"]["max"]), "docdb_family_id"]
    t = text[text["docdb_family_id"].isin(ids)].drop_duplicates("docdb_family_id")
    docs = (t["appln_title"].fillna("") + ". " + t["appln_abstract"].fillna("")).str.strip()
    docs = pd.Series(docs.to_numpy(), index=t["docdb_family_id"].to_numpy(), name="text").sort_index()
    return docs[docs.str.len() > 20]


def embed(docs, cfg, cache=True):
    """Unit-length sentence embeddings (TEXT_MODEL) of the documents. Cached in data/processed and
    reused while the families are the same (computing them takes minutes on a CPU). No fallback to
    another method: the topic names in config/sector.yaml belong to these embeddings, and another
    method would give other topics under the same names."""
    from sentence_transformers import SentenceTransformer       # imported here: only the topics need it

    path = DATA_DIR / "processed" / f"embeddings_{cfg['env'].lower()}_{TEXT_MODEL}.npz"
    ids = docs.index.to_numpy(dtype="int64")
    if cache and path.exists():
        saved = np.load(path)
        if np.array_equal(saved["ids"], ids):
            return saved["vectors"]
    vectors = SentenceTransformer(TEXT_MODEL).encode(docs.tolist(), batch_size=64, show_progress_bar=True,
                                                     normalize_embeddings=True)
    if cache:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, ids=ids, vectors=vectors.astype("float32"))
    return vectors


def choose_k(vectors, ks=range(10, 31, 2), sample=10_000, seed=0):
    """Silhouette (cosine) of KMeans for each number of topics in ks, on a sample of `sample` documents
    (the score is quadratic in the documents). The k with the highest silhouette is the default choice."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    rows = []
    for k in ks:
        labels = KMeans(k, n_init=4, random_state=seed).fit_predict(vectors)
        score = silhouette_score(vectors, labels, metric="cosine", sample_size=min(sample, len(vectors)),
                                 random_state=seed)
        rows.append({"k": k, "silhouette": round(float(score), 4)})
    return pd.DataFrame(rows).set_index("k")


def cluster(vectors, k, seed=0):
    """KMeans topics numbered by size (0 = largest), so the numbers do not change with the solver's order."""
    from sklearn.cluster import KMeans

    km = KMeans(k, n_init=10, random_state=seed).fit(vectors)
    order = pd.Series(km.labels_).value_counts().index          # largest first; ties by first label
    renumber = {old: new for new, old in enumerate(order)}
    return np.array([renumber[label] for label in km.labels_]), km.cluster_centers_[order]


def centres_path(cfg):
    """The frozen topics of the reference run: committed with the code, unlike the data."""
    return ROOT / "config" / f"topic_centres_{cfg['env'].lower()}.npz"


def freeze(path, centres, ids, labels):
    """Save the centres of a run (in topic order) and its labels, so other machines can assign families to
    the same topics and measure how many land where the reference run put them."""
    np.savez_compressed(path, centres=np.asarray(centres, dtype="float32"), ids=np.asarray(ids, dtype="int64"),
                        labels=np.asarray(labels, dtype="int16"), model=TEXT_MODEL)


def assign(vectors, centres):
    """Each document to the nearest frozen centre, in Euclidean distance as KMeans assigns them (so the
    reference run's own documents land exactly where KMeans put them). KMeans at k = 30 is not stable on
    these embeddings: tiny differences between machines (torch build, CPU or GPU) change its split and so
    the numbers the names in config belong to. Fixed centres keep the topics, and their names, the same
    on every machine; only documents on a boundary can move. The centres are not unit length, so the
    nearest centre is not the one of highest cosine: 9 Dec 2026, cosine put 3.2% of the reference run's
    own documents in another topic."""
    v, c = np.asarray(vectors, dtype=float), np.asarray(centres, dtype=float)
    return (v @ c.T - 0.5 * (c ** 2).sum(axis=1)).argmax(axis=1)      # argmin of |v - c|^2


def topic_stability(vectors, labels, k, seeds=(1, 2, 3, 4)):
    """How much of each topic comes back when KMeans starts again: for every seed, the Jaccard index of the
    topic with the most similar cluster of that run, averaged over the seeds. 1 = the same documents every
    time; low values mark topics that depend on the run, not to be argued on."""
    from sklearn.cluster import KMeans

    labels = np.asarray(labels)
    out = np.zeros(k)
    for seed in seeds:
        other = KMeans(k, n_init=4, random_state=seed).fit_predict(vectors)
        both = pd.crosstab(labels, other).reindex(index=range(k), fill_value=0).to_numpy()
        union = both.sum(axis=1, keepdims=True) + both.sum(axis=0, keepdims=True) - both
        out += (both / np.where(union > 0, union, 1)).max(axis=1)
    return pd.Series(out / len(seeds), index=[f"T{t:02d}" for t in range(k)]).round(2)


def _stopwords():
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    return sorted(ENGLISH_STOP_WORDS | set(PATENT_STOPWORDS))


def topic_terms(docs, labels, n=8):
    """Words and pairs of words that set each topic apart (class-based TF-IDF, as in BERTopic): the term
    frequency in the topic's documents, weighted by log(1 + average words per topic / the term's
    frequency in all topics), so a word frequent everywhere does not lead every topic."""
    from sklearn.feature_extraction.text import CountVectorizer

    lower = docs.str.lower()
    counts = CountVectorizer(stop_words=_stopwords(), ngram_range=(1, 2), min_df=min(5, len(docs)),
                             token_pattern=r"(?u)\b[a-z][a-z]+\b")
    counts.fit(lower)                                   # vocabulary: terms in 5+ abstracts, so it stays small
    joined = pd.Series(lower.to_numpy()).groupby(labels).agg(" ".join)
    tf = counts.transform(joined).toarray().astype(float)
    words = counts.get_feature_names_out()
    tf_norm = tf / tf.sum(axis=1, keepdims=True)
    idf = np.log(1 + tf.sum(axis=1).mean() / tf.sum(axis=0))
    score = tf_norm * idf
    # stable sort: tied terms keep the vocabulary's alphabetical order, the same on every numpy version
    return {topic: [words[j] for j in np.argsort(-score[i], kind="stable")[:n]] for i, topic in enumerate(joined.index)}


def topic_examples(docs, vectors, labels, centres, n=3):
    """Titles of the n documents closest to each topic's centre: what a typical family of the topic is."""
    titles = docs.str.split(". ", n=1, regex=False).str[0].str.slice(0, 90)
    out = {}
    for topic, centre in enumerate(centres):
        members = np.flatnonzero(labels == topic)
        best = members[np.argsort(-(vectors[members] @ centre))[:n]]
        out[topic] = " | ".join(titles.iloc[best].str.lower())
    return out


def topic_leaders(assigned, families, applicants, cfg, n=3):
    """The n largest applicants of each topic since the CPC break, from China and from elsewhere:
    fractional families, individuals left out; 'NAME (families)' joined by ' | '."""
    first, last = since_break(cfg)[1:]
    ids = families.loc[families["year"].between(first, last), "docdb_family_id"]
    a = applicants[(applicants["type"] != "individual") & applicants["docdb_family_id"].isin(ids)
                   & applicants["docdb_family_id"].isin(assigned.index)]
    a = a.assign(topic=a["docdb_family_id"].map(assigned).to_numpy(), cn=a["ctry"].eq("CN").to_numpy())
    out = {}
    for (topic, cn), part in a.groupby(["topic", "cn"]):
        top = part.groupby("applicant")["share"].sum().sort_values(ascending=False, kind="stable").head(n)
        out[(topic, cn)] = " | ".join(f"{name} ({round(v, 1):g})" for name, v in top.items())
    return out


def topic_growth(assigned, families, applicants, cfg, terms=None, examples=None, names=None, leaders=None):
    """One row per topic: families from cpc_break_year to the last complete year, share of the documents,
    share of Chinese families, families in and outside China, and the log-linear trend (`trend`) for all,
    Chinese and other families, as in `subfield_growth`. `assigned`: topic of each family (Series
    indexed by docdb_family_id); `leaders`: `topic_leaders`."""
    label, first, last = since_break(cfg)
    fam = families[families["year"].between(first, last) & families["docdb_family_id"].isin(assigned.index)]
    fam = fam.assign(topic=fam["docdb_family_id"].map(assigned).to_numpy(),
                     cn=fam["docdb_family_id"].map(family_country(applicants)).eq("CN").to_numpy())
    years = range(first, last + 1)
    rows = []
    for topic, part in fam.groupby("topic"):
        row = {"topic": f"T{int(topic):02d}", "name": (names or {}).get(int(topic), ""),
               "families": len(part), "share_pct": round(100 * len(part) / len(fam), 1),
               "china_share_pct": round(100 * part["cn"].mean(), 1),
               "families_china": int(part["cn"].sum()), "families_rest": int((~part["cn"]).sum())}
        for name, p in (("", part), ("_china", part[part["cn"]]), ("_rest", part[~part["cn"]])):
            counts = p.groupby("year").size().reindex(years, fill_value=0)
            row[f"trend_{label}{name}_pct"] = round(100 * trend(counts, first, last), 1)
        row["terms"] = ", ".join((terms or {}).get(topic, []))
        row["leaders_rest"] = (leaders or {}).get((topic, False), "")
        row["leaders_china"] = (leaders or {}).get((topic, True), "")
        row["examples"] = (examples or {}).get(topic, "")
        rows.append(row)
    return pd.DataFrame(rows).set_index("topic").sort_values("families", ascending=False)


def step2_topics(cfg, k=None, refreeze=False):
    """Topics of the sector from its abstracts and their growth since the CPC break: a view of the
    subfields that does not depend on how each office assigns CPC codes. k: config `topics.k` (the
    silhouette search is then skipped), else the best silhouette over 10-30 (s2_topics_k.csv). Writes
    s2_topics.csv, s2_topic_growth.png and the topic of each family to data/processed/topics_{env}.parquet.
    With config/topic_centres_{env}.npz (the frozen reference run) the families go to its topics; refreeze
    clusters again and overwrites it. A stability column says how much of each topic KMeans finds again."""
    data = load_processed(cfg, names=("families", "applicants"))
    fam, apps = data["families"], data["applicants"]
    path = DATA_DIR / "raw" / f"text_{cfg['env'].lower()}.parquet"
    if not path.exists():
        print("topics: data/raw/text_*.parquet missing, run `python src/01_extract.py text` first")
        return None
    docs = family_texts(pd.read_parquet(path), fam, cfg)
    try:
        vectors = embed(docs, cfg)
    except ImportError:
        print("topics: sentence-transformers missing, `pip install -r requirements.txt` first")
        return None
    settings = cfg.get("topics") or {}
    k = k or settings.get("k")
    ks = None
    if not k:
        ks = choose_k(vectors)
        k = int(ks["silhouette"].idxmax())
    path, agreement = centres_path(cfg), None
    frozen = path.exists() and not refreeze
    if frozen:
        ref = np.load(path)
        if ref["centres"].shape != (k, vectors.shape[1]) or str(ref["model"]) != TEXT_MODEL:
            sys.exit(f"topics: {path.name} holds {ref['centres'].shape[0]} topics of {ref['model']}, the config "
                     f"asks for {k} of {TEXT_MODEL}: run `topics freeze` to make a new reference")
        centres = ref["centres"]
        labels = assign(vectors, centres)
        same = pd.Series(ref["labels"], index=ref["ids"]).reindex(docs.index)
        agreement = (same.dropna().to_numpy() == labels[same.notna().to_numpy()]).mean(), int(same.notna().sum())
    else:
        labels, centres = cluster(vectors, k)
        if refreeze:
            freeze(path, centres, docs.index, labels)
    assigned = pd.Series(labels, index=docs.index)
    stability = topic_stability(vectors, labels, k)
    terms = topic_terms(docs, labels)
    examples = topic_examples(docs, vectors, labels, centres)
    names = {int(t): n for t, n in (settings.get("names") or {}).items()}
    leaders = topic_leaders(assigned, fam, apps, cfg)
    table = topic_growth(assigned, fam, apps, cfg, terms, examples, names, leaders)
    table.insert(1, "stability", stability.reindex(table.index))

    ensure_dirs()
    table.to_csv(TABLES_DIR / "s2_topics.csv")
    if ks is not None:
        ks.to_csv(TABLES_DIR / "s2_topics_k.csv")
    pd.DataFrame({"docdb_family_id": docs.index, "topic": labels}).to_parquet(
        DATA_DIR / "processed" / f"topics_{cfg['env'].lower()}.parquet", index=False)
    short = {t: (r["name"] or ", ".join(r["terms"].split(", ")[:3])) for t, r in table.iterrows()}
    plot_subfield_growth(table, cfg, FIGURES_DIR / "s2_topic_growth.png", titles=short,
                         heading=f"Growth of the {k} topics of the abstracts")

    span, first, _ = since_break(cfg)
    print(f"Step 2 topics | {len(docs):,} families with an English abstract, {first}-{cfg['years']['max']} | "
          f"{TEXT_MODEL} | KMeans, k = {k}")
    if ks is not None:
        print("\nsilhouette (cosine) by k:")
        print(ks.T.to_string())
    else:
        print("k from config (topics.k): silhouette search skipped")
    if frozen:
        print(f"topics frozen in {path.name}: {agreement[0]:.1%} of the {agreement[1]:,} families of the reference "
              "run land in the same topic here")
    elif refreeze:
        print(f"topics clustered here and frozen in {path.name}: commit it to make this run the reference")
    else:
        print(f"topics clustered here, not frozen: the names in config may not match ({path.name} missing; "
              "`topics freeze` makes this run the reference)")
    print(f"stability (Jaccard with the closest topic of 4 other KMeans runs): median {stability.median():.2f}, "
          f"{int((stability >= 0.7).sum())} of {k} topics at 0.7 or more")
    print(f"\ntopics, families {span} (trend in % a year):")
    print(table.drop(columns=["terms", "leaders_rest", "leaders_china", "examples"]).to_string())
    print("\nleading applicants (fractional families), outside China / China:")
    for t, r in table.iterrows():
        print(f"{t} {r['name'] or r['terms']}\n    {r['leaders_rest']}\n    {r['leaders_china']}")
    print(f"-> {TABLES_DIR}/s2_topics*.csv, {FIGURES_DIR}/s2_topic_growth.png")
    return table


def step2(cfg):
    data = load_processed(cfg)
    fam, apps, segs = data["families"], data["applicants"], data["segments"]
    first_patent = load_first_patent(cfg)
    t = {"concentration": concentration(fam, apps, cfg),
         "concentration_segments": concentration(fam, apps, cfg, segments=segs),
         "entry": entry_table(apps, fam, cfg, first_patent),
         # applicants whose country is not China (unknown included): entry outside the Chinese wave
         "entry_without_china": entry_table(apps[apps["ctry"] != "CN"], fam, cfg, first_patent)
                                .drop(columns="entrants_china_pct")}
    step3 = TABLES_DIR / "present_score.csv"
    scored = pd.read_csv(step3, index_col=0).index if step3.exists() else None
    cpc = data["cpc"]
    t["subfields"] = subfield_growth(cpc, fam, apps, cfg)
    med = segs.loc[segs["segment"] == "medical_resorbable", "docdb_family_id"]
    t["subfields_medical"] = subfield_growth(cpc, fam, apps, cfg, ids=med, top=15)
    kw = {"scored": scored, "first_patent": first_patent}
    t["top_applicants"] = top_applicants(apps, fam, segs, cfg, **kw)
    t["top_applicants_without_china"] = top_applicants(apps, fam, segs, cfg, scope="without China", **kw)
    t["emerging"] = emerging_players(apps, fam, segs, cfg, **kw)
    t["emerging_without_china"] = emerging_players(apps, fam, segs, cfg, scope="without China", **kw)
    t["emerging_segments"] = pd.concat(
        [emerging_players(apps, fam, segs, cfg, segment=seg, n=10, **kw).assign(segment=seg)
         for seg in cfg["segments"]])
    ensure_dirs()
    for name, table in t.items():
        table.to_csv(TABLES_DIR / f"s2_{name}.csv", index=not isinstance(table.index, pd.RangeIndex))
    plot_concentration_entry(t["concentration"], t["entry"], t["entry_without_china"], cfg,
                             FIGURES_DIR / "s2_concentration_entry.png")
    plot_subfield_map(t["subfields"], cfg, FIGURES_DIR / "s2_subfield_map.png")
    plot_subfield_growth(t["subfields"], cfg, FIGURES_DIR / "s2_subfield_growth.png")

    c = t["concentration"]
    print(f"Step 2 | {cfg['sector']} | env {cfg['env']} | concentration per {cfg['window']}-year window, "
          f"fractional families, individuals left out")
    cols = ["window", "applicants", "hhi", "cr4_pct", "cr10_pct", "top", "top_pct"]
    for scope in ("all", "without China"):
        print(f"\n{scope}:")
        print(c.loc[c["scope"] == scope, cols].to_string(index=False))
    e = t["entry"]
    print(f"\nentry and exit (individuals left out; gone = no family in the next 3 years; "
          f"post-split = families of applicants that entered from {cfg['split_year']}):")
    print(e[~e["left_censored"]].drop(columns="left_censored").to_string())
    e = t["entry_without_china"]
    print("\nentry and exit, applicants not from China:")
    print(e[~e["left_censored"]].drop(columns="left_censored").to_string())
    if first_patent is None:
        print("first_patent: data/raw/first_patent_*.parquet missing, rerun `python src/01_extract.py tables`")
    label = since_break(cfg)[0]
    for name, title in (("subfields", "the sector"), ("subfields_medical", "medical_resorbable")):
        print(f"\nCPC main groups {label}, {title} (full count; trend in % a year):")
        print(t[name].drop(columns="title").to_string())
    for name, title in (("top_applicants", "all"), ("top_applicants_without_china", "not from China")):
        print(f"\ntop applicants {label}, {title} (fractional families, individuals left out):")
        print(t[name].drop(columns="type_from_name").to_string())
    cols = [c for c in t["emerging"].columns if c not in ("type_from_name", "years_active", "families")]
    for name, title in (("emerging", "all"), ("emerging_without_china", "not from China")):
        print(f"\nemerging players, {title}: at most 2 families before {cfg['split_year']}, filed in 2+ years "
              f"and abroad; kind: first patent anywhere from {cfg['split_year'] - 5} (new) or before (established)")
        print(t[name][cols].to_string())
    med = t["emerging_segments"]
    print("\nemerging players in medical_resorbable:")
    print(med.loc[med["segment"] == "medical_resorbable", [c for c in cols if c != "main_segment"]].to_string())
    if scored is None:
        print("in_step3 missing: run 04_present_score.py first")
    s = t["concentration_segments"]
    last = windows(cfg)[-1][0]
    print(f"\nsegments, {last}:")
    view = s[s["window"] == last].pivot(index="segment", columns="scope", values=["hhi", "cr4_pct"])
    print(view.to_string())
    print(f"-> {TABLES_DIR}/s2_*.csv")
    return t


def main():
    cfg = load_config()
    command = sys.argv[1] if len(sys.argv) > 1 else "all"
    if command not in ("all", "step1", "step2", "topics"):
        sys.exit(__doc__)
    if command in ("all", "step1"):
        step1(cfg)
    if command in ("all", "step2"):
        step2(cfg)
    if command in ("all", "topics"):
        step2_topics(cfg, refreeze=len(sys.argv) > 2 and sys.argv[2] == "freeze")


if __name__ == "__main__":
    main()