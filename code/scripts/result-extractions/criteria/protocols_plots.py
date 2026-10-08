import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import (
    RESULTS_DIR,
    PLOTS_DIR,
)

PROTOCOL_PATH = RESULTS_DIR / "protocols.csv"


def load_data():

    data = pd.read_csv(PROTOCOL_PATH)

    # Only modern protocol representation is analysed.
    data = data[data["protocol_format"] == "modern"].copy()

    return data


# ============================================================
# Plot 1: Protocol-family frequency
# ============================================================


def plot_family_frequency(data):

    family_columns = sorted(
        column for column in data.columns if column.startswith("family_")
    )

    rows = []

    for column in family_columns:

        family = column.replace(
            "family_",
            "",
            1,
        )

        for label in [
            "benign",
            "rejected",
        ]:

            group = data[data["label"] == label]

            percentage = group[column].fillna(0).mean() * 100

            rows.append(
                {
                    "family": family,
                    "label": label,
                    "percentage": percentage,
                }
            )

    frequencies = pd.DataFrame(rows)

    pivot = frequencies.pivot(
        index="family",
        columns="label",
        values="percentage",
    )

    # Sort by overall frequency.
    pivot["average"] = pivot.mean(axis=1)

    pivot = pivot.sort_values(
        "average",
        ascending=True,
    )

    pivot = pivot.drop(columns="average")

    ax = pivot.plot(
        kind="barh",
        figsize=(10, 7),
    )

    ax.set_title("Protocol Family Usage")

    ax.set_xlabel("Relay-month observations advertising protocol (%)")

    ax.set_ylabel("Protocol family")

    ax.legend(title="Relay type")

    plt.tight_layout()

    output = PLOTS_DIR / "protocol_family_frequency.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


# ============================================================
# Plot 2: Number of protocol families
# ============================================================


def plot_family_count(data):

    counts = (
        data.groupby(
            [
                "label",
                "protocol_family_count",
            ]
        )
        .size()
        .rename("count")
        .reset_index()
    )

    totals = counts.groupby("label")["count"].transform("sum")

    counts["percentage"] = counts["count"] / totals * 100

    pivot = counts.pivot(
        index="protocol_family_count",
        columns="label",
        values="percentage",
    ).fillna(0)

    ax = pivot.plot(
        kind="bar",
        figsize=(10, 6),
    )

    ax.set_title("Protocol Family Diversity")

    ax.set_xlabel("Number of protocol families advertised")

    ax.set_ylabel("Relay-month observations (%)")

    ax.legend(title="Relay type")

    plt.xticks(rotation=0)

    plt.tight_layout()

    output = PLOTS_DIR / "protocol_family_count.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


# ============================================================
# Plot 3: Protocol-version diversity
# ============================================================


def plot_version_diversity(data):

    plt.figure(figsize=(10, 6))

    for label in [
        "benign",
        "rejected",
    ]:

        values = (
            data.loc[
                data["label"] == label,
                "protocol_version_count",
            ]
            .dropna()
            .sort_values()
            .to_numpy()
        )

        if len(values) == 0:
            continue

        y = np.arange(
            1,
            len(values) + 1,
        ) / len(values)

        plt.step(
            values,
            y,
            where="post",
            label=label,
        )

    plt.title("Protocol Version Diversity")

    plt.xlabel("Number of advertised protocol/version combinations")

    plt.ylabel("Cumulative proportion of relay-month observations")

    plt.legend(title="Relay type")

    plt.grid(alpha=0.25)

    plt.tight_layout()

    output = PLOTS_DIR / "protocol_version_diversity.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


# ============================================================
# Entry point
# ============================================================


def run():

    print("\n--- Protocol Diversity Plots ---")

    data = load_data()

    plot_family_frequency(data)

    plot_family_count(data)

    plot_version_diversity(data)

    print("\nProtocol plots complete.")
