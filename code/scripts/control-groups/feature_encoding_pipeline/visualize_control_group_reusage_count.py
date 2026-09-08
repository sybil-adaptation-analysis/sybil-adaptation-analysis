import matplotlib.pyplot as plt


def plot_control_reuse(matches):
    if matches.empty:
        print("No matched controls to plot.")
        return

    if "control_idx" not in matches.columns:
        raise KeyError(
            "matches must contain a 'control_idx' column"
        )

    # Number of times each control relay was selected.
    counts = matches["control_idx"].value_counts()

    # Effective control sample size after accounting for reuse.
    n_eff = (
        counts.sum() ** 2
        / (counts ** 2).sum()
    )

    fig, ax = plt.subplots(figsize=(6, 4))

    ax.hist(
        counts.values,
        bins=range(
            1,
            int(counts.max()) + 2,
        ),
        color="#2471a3",
        align="left",
    )

    ax.set_xlabel("times used as a control")
    ax.set_ylabel("distinct relays")
    ax.set_title("Control reuse")
    ax.set_yscale("log")

    plt.tight_layout()
    plt.savefig("plots/control_reuse_count.jpg")
    plt.show()

    print(
        f"pairs={len(matches)}  "
        f"distinct controls={len(counts)}  "
        f"max reuse={counts.max()}  "
        f"effective n={n_eff:.0f}"
    )
