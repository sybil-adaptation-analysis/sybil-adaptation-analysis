import pandas as pd

from sklearn.linear_model import LogisticRegression


def debug_propensity_model(
    Xs,
    labels,
    feat_cols,
    raw_features=None,
    top_n=15,
):
    """
    Inspect which features most strongly discriminate between
    rejected and benign observations.

    Xs
        The scaled feature matrix used for propensity matching.

    labels
        Binary labels:
        0 = benign
        1 = rejected.

    feat_cols
        Feature names, in the same order as the columns of Xs.

    raw_features
        Optional unscaled feature DataFrame. Use this to compare
        directly interpretable feature means between the groups.
    """

    # Ensure that labels use the same row order as Xs.
    if isinstance(labels, pd.Series):
        aligned_labels = labels.reindex(Xs.index)

        if aligned_labels.isna().any():
            raise ValueError(
                "Some Xs rows do not have a corresponding label."
            )
    else:
        aligned_labels = pd.Series(
            labels,
            index=Xs.index,
        )

    # Fit the same type of propensity model.
    lr = LogisticRegression(
        max_iter=2000,
    )

    lr.fit(
        Xs[feat_cols].values,
        aligned_labels.values,
    )

    importance = (
        pd.Series(
            lr.coef_[0],
            index=feat_cols,
            name="coefficient",
        )
        .sort_values(
            key=abs,
            ascending=False,
        )
    )

    print("\nLargest logistic-regression coefficients:")
    print(importance.head(top_n).round(3))

    print(
        "\nPositive = pushes prediction toward rejected; "
        "negative = pushes prediction toward benign."
    )

    group_means = None

    if raw_features is not None:
        values = raw_features[feat_cols].copy()
        values["label"] = aligned_labels

        group_means = (
            values
            .groupby("label")[feat_cols]
            .mean()
            .T
        )

        if 0 not in group_means.columns:
            raise ValueError("No benign observations found.")

        if 1 not in group_means.columns:
            raise ValueError("No rejected observations found.")

        group_means = group_means.assign(
            gap=(
                group_means[1]
                - group_means[0]
            ).abs()
        ).sort_values(
            "gap",
            ascending=False,
        )

        group_means = group_means.rename(
            columns={
                0: "benign_mean",
                1: "rejected_mean",
            }
        )

        print("\nLargest raw feature-mean differences:")
        print(group_means.head(top_n).round(3))

    return importance, group_means
