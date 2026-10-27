"""Clean the raw extracts into analysis-ready tables (data/processed/).

- Unit of analysis: the DOCDB family, so each invention is counted once.
- Time: earliest priority year; flag the last `years.truncated` years as incomplete.
- Applicants: harmonise names (PATSTAT PSN / HAN fields, plus our own rules for subsidiaries).
"""

from config import load_config


def main():
    cfg = load_config()
    # TODO: one row per family with year, is_granted, family_size, n_jurisdictions
    # TODO: one row per (family, applicant) with harmonised name, type and country
    # TODO: flag families with year > cfg["years"]["last_complete"] as truncated
    raise NotImplementedError


if __name__ == "__main__":
    main()
