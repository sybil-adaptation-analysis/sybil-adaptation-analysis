import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import RESULTS_DIR, PLOTS_DIR

DATA = RESULTS_DIR / "descriptor_publishing.csv"


def ecdf(data, column, title, xlabel, filename):
    plt.figure(figsize=(9, 6))

    for label in ["benign", "rejected"]:
        values = (
            data.loc[data["label"] == label, column].dropna().sort_values().to_numpy()
        )

        if len(values):
            y = np.arange(1, len(values) + 1) / len(values)
            plt.step(values, y, where="post", label=label)

    # Clip visualisation at 99th percentile only.
    xmax = data[column].dropna().quantile(0.99)
    plt.xlim(0, xmax)

    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel("Cumulative proportion of relay-month observations")
    plt.legend(title="Relay type")
    plt.grid(alpha=0.25)
    plt.tight_layout()

    out = PLOTS_DIR / filename
    plt.savefig(out, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Saved: {out}")


def plot_short_intervals(data):
    rows = []

    for label in ["benign", "rejected"]:
        g = data[data["label"] == label]

        rows.extend(
            [
                {
                    "interval": "< 1 hour",
                    "label": label,
                    "percentage": g["short_interval_lt_1h_pct"].mean(),
                },
                {
                    "interval": "< 2 hours",
                    "label": label,
                    "percentage": g["short_interval_lt_2h_pct"].mean(),
                },
            ]
        )

    pivot = pd.DataFrame(rows).pivot(
        index="interval",
        columns="label",
        values="percentage",
    )

    ax = pivot.plot(kind="bar", figsize=(8, 6))
    ax.set_title("Short Descriptor Publication Intervals")
    ax.set_xlabel("Publication interval")
    ax.set_ylabel("Mean percentage of intervals")
    ax.legend(title="Relay type")

    plt.xticks(rotation=0)
    plt.tight_layout()

    out = PLOTS_DIR / "descriptor_short_intervals.pdf"
    plt.savefig(out, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Saved: {out}")


def run():
    print("\n--- Descriptor Publishing Plots ---")

    data = pd.read_csv(DATA)

    ecdf(
        data,
        "descriptors_per_active_day",
        "Descriptor Publishing Rate",
        "Descriptors per publication-active day",
        "descriptor_rate_ecdf.pdf",
    )

    ecdf(
        data,
        "median_interval_hours",
        "Descriptor Publication Intervals",
        "Median time between descriptors (hours)",
        "descriptor_interval_ecdf.pdf",
    )

    ecdf(
        data,
        "interval_std_hours",
        "Descriptor Publishing Regularity",
        "Standard deviation of publication intervals (hours)",
        "descriptor_interval_variability_ecdf.pdf",
    )

    plot_short_intervals(data)

    print("\nDescriptor publishing plots complete.")
