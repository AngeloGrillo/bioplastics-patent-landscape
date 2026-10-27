"""Steps 1-2 · General description of the sector and competitive landscape.

Step 1: families per priority year (truncated years shaded), CPC mix over time,
        geography (offices, applicant countries), patents vs secrecy.
Step 2: concentration (HHI per window), entrants per year and their share,
        growth of each segment in config/sector.yaml, PEST (in the deck).
"""

from config import load_config


def main():
    cfg = load_config()
    # TODO: Step 1 figures and tables -> outputs/figures, outputs/tables
    # TODO: Step 2: indicators.herfindahl per cfg["window"], entrants from cfg["split_year"]
    raise NotImplementedError


if __name__ == "__main__":
    main()
