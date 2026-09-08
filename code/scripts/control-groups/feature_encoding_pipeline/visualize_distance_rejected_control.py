import matplotlib.pyplot as plt


def plot_match_distances(matches, threshold):
    if matches.empty:
        print("No matched pairs to plot.")
        return

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))

    # All rejected-control pairs
    axes[0].hist(matches["ps_distance"], bins=50, color="#2471a3")

    axes[0].axvline(
        threshold, linestyle="--", color="red", label=f"threshold {threshold}"
    )

    axes[0].set_xlabel("propensity gap")
    axes[0].set_ylabel("pairs")
    axes[0].set_title("All matched pairs")
    axes[0].legend()

    # Worst control match for each rejected relay
    worst = matches.groupby("case_idx")["ps_distance"].max()

    axes[1].hist(worst, bins=50, color="#c0392b")

    axes[1].axvline(
        threshold,
        linestyle="--",
        color="black",
        label=f"threshold {threshold}",
    )

    axes[1].set_xlabel("worst control's gap")
    axes[1].set_ylabel("cases")
    axes[1].set_title("Worst match per case")
    axes[1].legend()

    plt.tight_layout()
    plt.savefig("plots/match_distances.jpg")
    plt.show()

    print(matches["ps_distance"].describe().round(4))
