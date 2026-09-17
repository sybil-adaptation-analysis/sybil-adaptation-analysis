import matplotlib.pyplot as plt

from normalizer import (
    GRID,
    normalise_trajectories,
    summarise_trajectories,
)


def plot_descriptor_avg(df):
    trajectories = normalise_trajectories(
        df,
        value_col="bandwidth_avg",
    )

    summary = summarise_trajectories(trajectories)

    print(f"Descriptor average bandwidth trajectories: " f"{len(trajectories):,}")

    plt.figure(figsize=(10, 5))

    plt.fill_between(
        GRID,
        summary["q25"],
        summary["q75"],
        alpha=0.25,
        label="25th–75th percentile",
    )

    plt.plot(
        GRID,
        summary["median"],
        linewidth=2,
        label="Median",
    )

    plt.xlabel("Observed relay lifetime (%)")
    plt.ylabel("Bandwidth average")

    plt.title(
        "Descriptor average bandwidth over normalised lifetime\n"
        f"n = {len(trajectories):,} rejected fingerprints"
    )

    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig("descriptor-bandwidth-avg-normalized.png")
    plt.show()
