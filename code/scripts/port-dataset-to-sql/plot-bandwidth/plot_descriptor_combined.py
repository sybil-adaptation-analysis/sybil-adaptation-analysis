import matplotlib.pyplot as plt

from normalizer import (
    GRID,
    normalise_trajectories,
    summarise_trajectories,
)


def plot_descriptor_combined(df):

    avg_t = normalise_trajectories(
        df,
        value_col="bandwidth_avg",
    )

    burst_t = normalise_trajectories(
        df,
        value_col="bandwidth_burst",
    )

    observed_t = normalise_trajectories(
        df,
        value_col="bandwidth_observed",
    )

    avg = summarise_trajectories(avg_t)
    burst = summarise_trajectories(burst_t)
    observed = summarise_trajectories(observed_t)

    print("Combined descriptor plot:")
    print(f"  Average:  {len(avg_t):,}")
    print(f"  Burst:    {len(burst_t):,}")
    print(f"  Observed: {len(observed_t):,}")

    plt.figure(figsize=(10, 5))

    plt.plot(
        GRID,
        avg["median"],
        linewidth=2,
        label="Average",
    )

    plt.plot(
        GRID,
        burst["median"],
        linewidth=2,
        label="Burst",
    )

    plt.plot(
        GRID,
        observed["median"],
        linewidth=2,
        label="Observed",
    )

    plt.xlabel("Observed relay lifetime (%)")
    plt.ylabel("Bandwidth")

    plt.title("Descriptor bandwidth over normalised lifetime")

    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig("descriptor-bandwidth-combined-normalized.png")
    plt.show()
