import matplotlib.pyplot as plt
import numpy as np


def plot_love_plot(bal, cal):
    """
    Plot absolute standardized mean differences before and after matching.

    This reproduces STEP 10.0 of the original script.
    """
    fig, ax = plt.subplots(
        figsize=(7, 0.34 * len(bal) + 1)
    )

    y = np.arange(len(bal))

    ax.scatter(
        bal.abs_before,
        y,
        label="before",
        color="#c0392b",
        zorder=3,
    )

    ax.scatter(
        bal.abs_after,
        y,
        label=f"after (threshold {cal})",
        color="#2471a3",
        zorder=3,
    )

    for yi, (before, after) in enumerate(
        zip(
            bal.abs_before,
            bal.abs_after,
        )
    ):
        ax.plot(
            [before, after],
            [yi, yi],
            color="#bbb",
            zorder=1,
        )

    ax.axvline(
        0.1,
        ls="--",
        color="gray",
        lw=1,
    )

    ax.set_yticks(y)
    ax.set_yticklabels(
        bal.index,
        fontsize=8,
    )

    ax.set_xlabel(
        "|standardized mean difference|"
    )
    ax.set_title(
        "Covariate balance (Love plot)"
    )

    ax.legend()
    ax.invert_yaxis()

    plt.tight_layout()
    plt.show()
