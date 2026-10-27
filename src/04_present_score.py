"""Step 3 · Present score of the selected firms (y-axis of the quadrant).

Four areas, one or more indicators each (see src/indicators.py):
- Influence: 5-year forward citations relative to the CPC subclass x year cohort
- Volume: firm families / all sector families in the window
- Success: grant rate on families old enough to have been decided
- Globalization: mean number of distinct jurisdictions per family
"""

from config import load_config


def main():
    cfg = load_config()
    # TODO: compute the four areas per firm, normalise them, combine into one score
    raise NotImplementedError


if __name__ == "__main__":
    main()
