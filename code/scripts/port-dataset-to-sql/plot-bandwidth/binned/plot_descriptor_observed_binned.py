import matplotlib.pyplot as plt

from normalizer_binned import (
    bin_actual_trajectories,
    summarise_bins,
)


def plot_descriptor_observed_binned(df):

    binned, stats = bin_actual_trajectories(
        df,
        value_col="bandwidth_observed",
        bin_width=5,
        min_observations=5,
    )

    summary = summarise_bins(
        binned,
        value_col="bandwidth_observed",
        bin_width=5,
    )

    x = summary["bin_mid"].to_numpy()
    median = summary["median"].to_numpy()
    q25 = summary["q25"].to_numpy()
    q75 = summary["q75"].to_numpy()

    plt.figure(figsize=(10, 6))

    plt.fill_between(
        x,
        q25,
        q75,
        alpha=0.25,
        label="IQR",
    )

    plt.plot(
        x,
        median,
        marker="o",
        linewidth=2,
        label="Median",
    )

    plt.xlabel("Observed relay lifetime (%)")
    plt.ylabel("Descriptor observed bandwidth")

    plt.title(
        "Observed bandwidth over rejected relay lifetime\n"
        "Actual observations — 5% lifetime bins"
    )

    plt.legend()
    plt.tight_layout()
    plt.savefig("descriptor-bandwidth-observed-binned.png")
    plt.show()

    print("Descriptor observed binned:", stats)

    print(
        summary[
            [
                "bin_start",
                "median",
                "q25",
                "q75",
                "fingerprints",
            ]
        ].to_string(index=False)
    )
