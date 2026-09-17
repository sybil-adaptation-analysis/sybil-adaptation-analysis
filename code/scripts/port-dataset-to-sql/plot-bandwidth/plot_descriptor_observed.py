import matplotlib.pyplot as plt

from normalizer import (
    GRID,
    normalise_trajectories,
    summarise_trajectories,
)


def plot_descriptor_observed(df):
    trajectories, stats = normalise_trajectories(
        df,
        "bandwidth_observed",
        min_observations=5,
    )

    summary = summarise_trajectories(trajectories)

    plt.figure(figsize=(10, 6))

    plt.fill_between(
        GRID,
        summary["q25"],
        summary["q75"],
        alpha=0.25,
        label="IQR",
    )

    plt.plot(
        GRID,
        summary["median"],
        linewidth=2,
        label="Median",
    )

    plt.xlabel("Observed relay lifetime (%)")
    plt.ylabel("Descriptor observed bandwidth")
    plt.title(
        f"Observed bandwidth over rejected relay lifetime "
        f"(n={stats['included']:,})"
    )

    plt.legend()
    plt.tight_layout()
    plt.savefig("descriptor-bandwidth-observed-normalized.png")
    plt.show()
    print("Descriptor observed:", stats)

