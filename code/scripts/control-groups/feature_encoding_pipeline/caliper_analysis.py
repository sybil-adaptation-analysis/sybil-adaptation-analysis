import numpy as np
import pandas as pd

from propensity_matching import match_propensity


DEFAULT_CALIPERS = [
    None,
    0.05,
    0.02,
    0.01,
    0.005,
]


def smd(a, b):
    """
    Standardized mean difference.
    """
    d = np.sqrt(
        (a.var(ddof=1) + b.var(ddof=1))
        / 2
    )

    return 0.0 if d == 0 else (a.mean() - b.mean()) / d


def evaluate_calipers(
    Xs,
    labels,
    strata,
    feat_cols,
    calipers=DEFAULT_CALIPERS,
):
    """
    Compare matching coverage and mean absolute SMD for several calipers.

    This reproduces STEP 8 of the original script.
    """
    rows = []

    for caliper in calipers:
        matches, _ = match_propensity(
            Xs,
            labels,
            strata,
            threshold=caliper,
            replacement=False,
        )

        if len(matches) == 0:
            rows.append(
                (
                    caliper,
                    0,
                    0,
                    np.nan,
                )
            )
            continue

        controls = matches.control_idx.values
        cases = matches.case_idx.unique()

        mean_smd = np.mean(
            [
                abs(
                    smd(
                        Xs.loc[cases, column],
                        Xs.loc[controls, column],
                    )
                )
                for column in feat_cols
            ]
        )

        rows.append(
            (
                caliper,
                matches.case_idx.nunique(),
                round(
                    matches
                    .groupby("case_idx")
                    .size()
                    .mean(),
                    1,
                ),
                round(mean_smd, 3),
            )
        )

    result = pd.DataFrame(
        rows,
        columns=[
            "caliper",
            "cases_matched",
            "avg_controls",
            "mean_|SMD|",
        ],
    )

    # Preserved behavior: create the DataFrame result.
    print(result)

    return result
