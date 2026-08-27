import pandas as pd
from sklearn.preprocessing import StandardScaler


def encode_and_scale(f, feat_cols):
    """
    Median-fill the selected features and standardize them.

    This reproduces STEP 6 of the original script.
    """
    X = f[feat_cols].fillna(f[feat_cols].median())

    Xs = pd.DataFrame(
        StandardScaler().fit_transform(X),
        columns=feat_cols,
        index=f.index,
    )

    labels = f["label"]
    strata = f[["period_year", "period_month"]]

    # Preserved from the original script.
    Xs.describe().round(2).T[["mean", "std", "min", "max"]].head()

    return Xs, labels, strata
