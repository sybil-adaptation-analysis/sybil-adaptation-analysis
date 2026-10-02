import pandas as pd
from sklearn.preprocessing import StandardScaler


def encode_and_scale(f, feat_cols):
    # Step 6
    # NaNs values of a feature become median value of that feature. So we dont have NaNs
    X = f[feat_cols].fillna(f[feat_cols].median())

    Xs = pd.DataFrame(
        StandardScaler().fit_transform(X),
        columns=feat_cols,
        index=f.index,
    )

    labels = f["label"]
    strata = f[["period_year", "period_month"]]
    Xs.describe().round(2).T[["mean", "std", "min", "max"]].head()

    return Xs, labels, strata
