"""Steps 1-2 · General description of the sector and competitive landscape (run after 02_clean.py).

Step 1 (this file, written): the sector seen from its patents.
  volume      families per priority year and growth rate, the truncated years shaded, China apart
  technology  CPC subclass mix over time, top subclasses with their share early and late
  segments    families per segment of config/sector.yaml and their growth
  geography   applicant countries (fractional) and filing offices (where protection is sought)
  appropriability  how much the sector relies on patents: grants, multi-office filings, family size,
              applicant types; the patents-vs-secrecy paragraph of the deck builds on these numbers
Step 2 (TODO): concentration (HHI per window), entrants from split_year, PEST (in the deck).

    python src/03_landscape.py          # Step 1 (and Step 2 once written)
    python src/03_landscape.py step1

Output: outputs/tables/s1_*.csv and outputs/figures/s1_*.png. Every function takes data frames and
returns data frames, so the exploration notebook calls the same code as the script.

Two caveats every Step 1 figure carries:
- the last `years.truncated` priority years are incomplete (18-month publication lag): shaded, never
  read as a decline, and left out of every growth rate;
- Chinese families before about 2016 often have IPC but no CPC codes in PATSTAT, so a CPC-based query
  undercounts them: part of the Chinese rise is a classification artefact (docs/sector_query.md).
"""

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import DATA_DIR, FIGURES_DIR, TABLES_DIR, ensure_dirs, load_config
from indicators import grant_rate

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
    - granted_pct: families with at least one grant, among those at least `min_age` years old
      (a younger family may still be under examination);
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
        old = g[g["year"] <= last - min_age]
        try:
            granted = grant_rate(g, as_of_year=cfg["years"]["max"], min_age=min_age)
        except NotImplementedError:    # indicators.grant_rate still a TODO(team): same rule, inline
            granted = old["is_granted"].mean() if len(old) else float("nan")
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


def step2(cfg):
    # TODO(team): indicators.herfindahl per cfg["window"], entrants from cfg["split_year"]
    print("Step 2 not written yet")


def main():
    cfg = load_config()
    command = sys.argv[1] if len(sys.argv) > 1 else "all"
    if command not in ("all", "step1", "step2"):
        sys.exit(__doc__)
    if command in ("all", "step1"):
        step1(cfg)
    if command in ("all", "step2"):
        step2(cfg)


if __name__ == "__main__":
    main()
