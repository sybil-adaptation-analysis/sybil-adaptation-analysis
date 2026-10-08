import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from config import (
    CONTROL_GROUPS_PATH,
    RESULTS_DIR,
    PLOTS_DIR,
)

CHURN_PATH = RESULTS_DIR / "churn_rates.csv"


def load_data():
    churn = pd.read_csv(CHURN_PATH)
    controls = pd.read_csv(CONTROL_GROUPS_PATH)

    return churn, controls


# ============================================================
# Plot 1: Churn event distribution
# ============================================================


def plot_churn_event_distribution(churn):

    def event_category(x):
        if x == 0:
            return "0"
        elif x == 1:
            return "1"
        elif x == 2:
            return "2"
        elif x <= 5:
            return "3–5"
        elif x <= 10:
            return "6–10"
        else:
            return ">10"

    df = churn.copy()

    df["event_category"] = df["churn_events"].apply(event_category)

    order = [
        "0",
        "1",
        "2",
        "3–5",
        "6–10",
        ">10",
    ]

    distribution = (
        df.groupby(["label", "event_category"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=order, fill_value=0)
    )

    # Convert to percentages within each relay type
    distribution = distribution.div(distribution.sum(axis=1), axis=0) * 100

    distribution = distribution.T

    ax = distribution.plot(
        kind="bar",
        figsize=(10, 6),
    )

    ax.set_title("Distribution of Monthly Churn Events")

    ax.set_xlabel("Number of join/leave events in month")

    ax.set_ylabel("Relay-month observations (%)")

    ax.legend(title="Relay type")

    plt.xticks(rotation=0)
    plt.tight_layout()

    output = PLOTS_DIR / "churn_events_distribution.pdf"

    plt.savefig(output, dpi=300)
    plt.close()

    print(f"Saved: {output}")


# ============================================================
# Plot 2: ECDF
# ============================================================


def plot_churn_ecdf(churn):

    plt.figure(figsize=(10, 6))

    for label in ["benign", "rejected"]:

        values = (
            churn.loc[
                churn["label"] == label,
                "churn_rate",
            ]
            .dropna()
            .sort_values()
            .to_numpy()
        )

        if len(values) == 0:
            continue

        y = np.arange(1, len(values) + 1) / len(values)

        plt.step(
            values,
            y,
            where="post",
            label=label,
        )

    plt.title("Cumulative Distribution of Monthly Churn Rate")

    plt.xlabel("Monthly churn rate")

    plt.ylabel("Cumulative proportion of relay-month observations")

    plt.legend(title="Relay type")
    plt.grid(alpha=0.25)

    # Prevent extreme outliers from compressing the plot.
    upper = churn["churn_rate"].quantile(0.99)

    plt.xlim(0, upper)

    plt.tight_layout()

    output = PLOTS_DIR / "churn_ecdf.pdf"

    plt.savefig(output, dpi=300)
    plt.close()

    print(f"Saved: {output}")


# ============================================================
# Plot 3: Matched-control churn difference
# ============================================================


def plot_matched_difference(churn, controls):

    case_churn = churn[churn["label"] == "rejected"][
        [
            "year",
            "month",
            "fingerprint",
            "churn_rate",
        ]
    ].rename(
        columns={
            "fingerprint": "case_fingerprint",
            "churn_rate": "case_churn",
        }
    )

    control_churn = churn[churn["label"] == "benign"][
        [
            "year",
            "month",
            "fingerprint",
            "churn_rate",
        ]
    ].rename(
        columns={
            "fingerprint": "control_fingerprint",
            "churn_rate": "control_churn",
        }
    )

    # Restore original case-control matching
    matched = controls.merge(
        case_churn,
        on=[
            "year",
            "month",
            "case_fingerprint",
        ],
        how="inner",
    )

    matched = matched.merge(
        control_churn,
        on=[
            "year",
            "month",
            "control_fingerprint",
        ],
        how="inner",
    )

    # Compare each rejected relay against the median
    # of its matched controls.
    matched_summary = (
        matched.groupby(
            [
                "year",
                "month",
                "case_fingerprint",
            ]
        )
        .agg(
            case_churn=("case_churn", "first"),
            median_control_churn=(
                "control_churn",
                "median",
            ),
            n_controls=(
                "control_fingerprint",
                "nunique",
            ),
        )
        .reset_index()
    )

    matched_summary["difference"] = (
        matched_summary["case_churn"] - matched_summary["median_control_churn"]
    )

    # Save detailed matched results
    output_csv = RESULTS_DIR / "churn_matched_differences.csv"

    matched_summary.to_csv(
        output_csv,
        index=False,
    )

    print(f"Saved: {output_csv}")

    differences = matched_summary["difference"].dropna()

    plt.figure(figsize=(10, 6))

    plt.hist(
        differences,
        bins=60,
    )

    plt.axvline(
        0,
        linestyle="--",
        linewidth=1.5,
        label="No difference",
    )

    plt.axvline(
        differences.median(),
        linestyle=":",
        linewidth=1.5,
        label=("Median difference = " f"{differences.median():.6f}"),
    )

    plt.title("Rejected Relay Churn Relative to Matched Controls")

    plt.xlabel("Rejected churn rate − median matched-control churn rate")

    plt.ylabel("Rejected relay-month observations")

    plt.legend()

    plt.tight_layout()

    output = PLOTS_DIR / "churn_matched_difference.pdf"

    plt.savefig(output, dpi=300)
    plt.close()

    print(f"Saved: {output}")

    # Print useful matched statistics
    higher = (differences > 0).sum()
    equal = (differences == 0).sum()
    lower = (differences < 0).sum()

    total = len(differences)

    print("\nMatched churn comparison:")

    print(f"Rejected higher: " f"{higher} ({higher / total * 100:.2f}%)")

    print(f"Equal: " f"{equal} ({equal / total * 100:.2f}%)")

    print(f"Rejected lower: " f"{lower} ({lower / total * 100:.2f}%)")

    print(f"Median difference: " f"{differences.median():.6f}")


# ============================================================
# Entry point called by main.py
# ============================================================


def run():

    print("\n--- Churn Plots ---")

    churn, controls = load_data()

    plot_churn_event_distribution(churn)
    plot_churn_ecdf(churn)

    plot_matched_difference(
        churn,
        controls,
    )

    print("\nChurn plots complete.")
