import numpy as np
import pandas as pd

from propensity_matching import match_propensity


DEFAULT_CAL = 0.2


def smd(a, b):
    """
    Standardized mean difference.
    """
    d = np.sqrt(
        (
            a.var(ddof=1)
            + b.var(ddof=1)
        )
        / 2
    )

    return 0.0 if d == 0 else (a.mean() - b.mean()) / d


def verify_balance(
    Xs,
    labels,
    strata,
    feat_cols,
    cal=DEFAULT_CAL,
):
    """
    Run the final matching and compare feature balance before and after.

    This reproduces STEP 9 of the original script.
    """
    matches_final, _ = match_propensity(
        Xs,
        labels,
        strata,
        threshold=cal,
    )

    cases = labels == 1
    matched_controls = matches_final.control_idx.values
    matched_cases = matches_final.case_idx.unique()

    bal = pd.DataFrame(
        {
            "before": {
                column: smd(
                    Xs.loc[cases, column],
                    Xs.loc[~cases, column],
                )
                for column in feat_cols
            },
            "after": {
                column: smd(
                    Xs.loc[matched_cases, column],
                    Xs.loc[matched_controls, column],
                )
                for column in feat_cols
            },
        }
    )

    bal["abs_before"] = bal["before"].abs()
    bal["abs_after"] = bal["after"].abs()

    bal = bal.sort_values(
        "abs_before",
        ascending=False,
    )

    print(
        f"mean |SMD|  "
        f"before={bal.abs_before.mean():.3f}  "
        f"after={bal.abs_after.mean():.3f}"
    )

    print(
        f"imbalanced (|SMD|>0.1)  "
        f"before={int((bal.abs_before > 0.1).sum())}  "
        f"after={int((bal.abs_after > 0.1).sum())}"
    )

    print(bal[["before", "after"]].round(3))

    return matches_final, bal
