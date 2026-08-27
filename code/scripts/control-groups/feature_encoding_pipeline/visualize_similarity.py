import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.decomposition import PCA
from sklearn.manifold import TSNE


def plot_matched_projection(
    Xs,
    matches,
    method="pca",
    fingerprint_map=None,
    random_state=42,
    perplexity=30,
    connect_pairs=True,
    output_path=None,
):
    """
    Plot rejected fingerprints and their matched controls using PCA or t-SNE.

    Parameters
    ----------
    Xs : pandas.DataFrame or numpy.ndarray
        Encoded and scaled feature matrix.

    matches : iterable
        Matched pairs in the form:

            [
                (rejected_index, control_index),
                ...
            ]

        The indices must refer to rows in Xs.

    method : {"pca", "tsne"}
        Dimensionality-reduction method.

    fingerprint_map : pandas.Series, dict or None
        Optional mapping from row index to relay fingerprint.

    random_state : int
        Random seed used by t-SNE.

    perplexity : float
        t-SNE perplexity. It is automatically reduced when the matched
        dataset is small.

    connect_pairs : bool
        Draw a line between each rejected fingerprint and its control.

    output_path : str or None
        If supplied, save the plot to this path.

    Returns
    -------
    projection : pandas.DataFrame
        Coordinates and metadata for every plotted relay.

    model
        Fitted PCA or t-SNE object.
    """
    if isinstance(Xs, pd.DataFrame):
        features = Xs.copy()
    else:
        features = pd.DataFrame(Xs)

    #pairs = list(matches)
    if not isinstance(matches, pd.DataFrame):
        raise TypeError("matches must be a pandas DataFrame")

    required_columns = {"case_idx", "control_idx"}

    missing_columns = required_columns - set(matches.columns)

    if missing_columns:
        raise KeyError(
            f"Missing match columns: {sorted(missing_columns)}"
        )

    pairs = list(
        matches[
            ["case_idx", "control_idx"]
        ].itertuples(
            index=False,
            name=None,
        )
    )

    if not pairs:
        raise ValueError("No matched pairs were provided.")

    # Keep unique rows while retaining their original index.
    matched_indices = list(
        dict.fromkeys(
            index
            for rejected_index, control_index in pairs
            for index in (rejected_index, control_index)
        )
    )

    missing = [
        index
        for index in matched_indices
        if index not in features.index
    ]

    if missing:
        raise KeyError(
            "Some matched indices are absent from Xs: "
            f"{missing[:10]}"
        )

    X_matched = features.loc[matched_indices]

    method = method.lower()

    if method == "pca":
        model = PCA(n_components=2)
        coordinates = model.fit_transform(X_matched)

        x_label = (
            f"PC1 ({model.explained_variance_ratio_[0]:.1%})"
        )
        y_label = (
            f"PC2 ({model.explained_variance_ratio_[1]:.1%})"
        )
        title = "PCA: rejected fingerprints and matched controls"

    elif method == "tsne":
        if len(X_matched) < 3:
            raise ValueError(
                "t-SNE requires at least three matched observations."
            )

        actual_perplexity = min(
            perplexity,
            len(X_matched) - 1,
        )

        model = TSNE(
            n_components=2,
            perplexity=actual_perplexity,
            init="pca",
            learning_rate="auto",
            random_state=random_state,
        )

        coordinates = model.fit_transform(X_matched)

        x_label = "t-SNE dimension 1"
        y_label = "t-SNE dimension 2"
        title = "t-SNE: rejected fingerprints and matched controls"

    else:
        raise ValueError(
            "method must be either 'pca' or 'tsne'"
        )

    projection = pd.DataFrame(
        coordinates,
        index=X_matched.index,
        columns=["dimension_1", "dimension_2"],
    )

    rejected_indices = {
        rejected_index
        for rejected_index, _ in pairs
    }

    control_indices = {
        control_index
        for _, control_index in pairs
    }

    projection["group"] = "control"
    projection.loc[
        projection.index.isin(rejected_indices),
        "group",
    ] = "rejected"

    if fingerprint_map is not None:
        projection["fingerprint"] = [
            fingerprint_map.get(index, str(index))
            for index in projection.index
        ]

    fig, ax = plt.subplots(figsize=(10, 8))

    rejected = projection[
        projection["group"] == "rejected"
    ]

    controls = projection[
        projection["group"] == "control"
    ]

    ax.scatter(
        controls["dimension_1"],
        controls["dimension_2"],
        color="#377eb8",
        marker="o",
        alpha=0.75,
        s=55,
        label="Matched controls",
    )

    ax.scatter(
        rejected["dimension_1"],
        rejected["dimension_2"],
        color="#e41a1c",
        marker="X",
        alpha=0.9,
        s=85,
        label="Rejected fingerprints",
        zorder=3,
    )

    if connect_pairs:
        for rejected_index, control_index in pairs:
            rejected_point = projection.loc[rejected_index]
            control_point = projection.loc[control_index]

            ax.plot(
                [
                    rejected_point["dimension_1"],
                    control_point["dimension_1"],
                ],
                [
                    rejected_point["dimension_2"],
                    control_point["dimension_2"],
                ],
                color="grey",
                linewidth=0.6,
                alpha=0.35,
                zorder=1,
            )

    ax.set_title(title)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.legend()
    ax.grid(alpha=0.2)

    fig.tight_layout()

    if output_path is not None:
        fig.savefig(
            output_path,
            dpi=300,
            bbox_inches="tight",
        )

    plt.show()

    return projection, model
