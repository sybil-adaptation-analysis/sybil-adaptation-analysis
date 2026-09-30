import matplotlib.pyplot as plt
import numpy as np


def plot_propensity_scores(ps, labels):

    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.linspace(
        0,
        1,
        50,
    )
    ax.hist(
        ps[labels == 0],
        bins=bins,
        alpha=0.55,
        density=True,
        label="benign",
        color="#2471a3",
    )
    ax.hist(
        ps[labels == 1],
        bins=bins,
        alpha=0.55,
        density=True,
        label="rejected",
        color="#c0392b",
    )

    ax.set_xlabel("propensity score")
    ax.set_ylabel("density")
    ax.set_yscale("log")
    ax.set_title("Common support")
    ax.legend()

    plt.tight_layout()
    plt.savefig("plots/propensity_scores.pdf")
    plt.show()

    # Range
    low = ps[labels == 0].min()
    high = ps[labels == 0].max()

    # Rejected observations outside the benign score range.
    outside_support = (ps[labels == 1] < low) | (ps[labels == 1] > high)

    number_outside = outside_support.sum()
    number_rejected = (labels == 1).sum()

    print(
        f"{number_outside} of {number_rejected} rejected observations outside the control score range"
    )

    print(f"Control propensity-score range: {low:.4f} to {high:.4f}")
