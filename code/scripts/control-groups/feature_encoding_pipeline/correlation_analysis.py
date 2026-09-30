import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def analyse_correlations(f, feat_cols, threshold=0.7):
    # Only features actually used for matching.
    X = f[feat_cols].copy()

    # correlation matrix.
    corr = X.corr()

    # find strongly correlated feature pairs
    upper = corr.where(
        np.triu(
            np.ones(corr.shape),
            k=1,
        ).astype(bool)
    )

    pairs = (
        upper.stack()
        .rename("correlation")
        .reset_index()
        .rename(
            columns={
                "level_0": "feature_1",
                "level_1": "feature_2",
            }
        )
    )

    pairs["abs_correlation"] = pairs["correlation"].abs()

    pairs = pairs.sort_values(
        "abs_correlation",
        ascending=False,
    )

    strong_pairs = pairs[pairs["abs_correlation"] >= threshold]

    print(f"\nFeature pairs with |correlation| >= {threshold}:")
    print(strong_pairs.to_string(index=False))

    # correlation matrix plot
    fig, ax = plt.subplots(figsize=(16, 14))

    image = ax.imshow(
        corr,
        vmin=-1,
        vmax=1,
        cmap="coolwarm",
    )

    ax.set_xticks(range(len(corr.columns)))
    ax.set_yticks(range(len(corr.columns)))

    ax.set_xticklabels(
        corr.columns,
        rotation=90,
        fontsize=7,
    )

    ax.set_yticklabels(
        corr.columns,
        fontsize=7,
    )

    fig.colorbar(
        image,
        ax=ax,
        label="Pearson correlation",
    )

    ax.set_title("Correlation matrix of propensity-score covariates")

    plt.tight_layout()
    plt.savefig(
        "plots/covariate_correlation_matrix.pdf",
        dpi=300,
    )
    plt.show()

    return corr, pairs
