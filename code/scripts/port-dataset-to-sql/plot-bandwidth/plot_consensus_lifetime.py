import matplotlib.pyplot as plt

from normalizer import (
    GRID,
    normalise_trajectories,
    summarise_trajectories,
)

# measured consensus bandwidth over the observed lifetime of rejected relays
# with 5 or more observations


def plot_consensus_lifetime(df):
    trajectories, stats = normalise_trajectories(
        df,
        "bandwidth",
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
    plt.ylabel("Consensus bandwidth")
    plt.title(
        f"Consensus bandwidth over rejected relay lifetime "
        f"(n={stats['included']:,})"
    )

    plt.legend()
    plt.tight_layout()
    plt.savefig("consensus-bandwidth-normalized.png")
    plt.show()

    print("Consensus:", stats)
