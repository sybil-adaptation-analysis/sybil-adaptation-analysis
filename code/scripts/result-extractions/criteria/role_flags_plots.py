import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import (
    RESULTS_DIR,
    PLOTS_DIR,
)

DATA_PATH = RESULTS_DIR / "role_flags.csv"


FLAGS = [
    "authority",
    "bad_exit",
    "exit",
    "fast",
    "guard",
    "hs_dir",
    "middle_only",
    "no_ed_consensus",
    "stable",
    "stale_desc",
    "running",
    "valid",
    "v2_dir",
]


ROLES = [
    "Middle",
    "Guard",
    "Exit",
    "Guard+Exit",
]


def load_data():

    return pd.read_csv(DATA_PATH)


def plot_role_occupancy(data):

    role_columns = {
        "Middle": "middle_fraction",
        "Guard": "guard_fraction",
        "Exit": "exit_fraction",
        "Guard+Exit": "guard_exit_fraction",
    }

    rows = []

    for role, column in role_columns.items():

        for label in [
            "benign",
            "rejected",
        ]:

            values = data.loc[
                data["label"] == label,
                column,
            ]

            rows.append(
                {
                    "role": role,
                    "label": label,
                    "percentage": values.mean() * 100,
                }
            )

    plot_data = pd.DataFrame(rows)

    pivot = plot_data.pivot(
        index="role",
        columns="label",
        values="percentage",
    ).reindex(ROLES)

    ax = pivot.plot(
        kind="bar",
        figsize=(9, 6),
    )

    ax.set_title("Relay Role Occupancy")

    ax.set_xlabel("Role")

    ax.set_ylabel("Mean fraction of observed consensuses (%)")

    ax.legend(title="Relay type")

    plt.xticks(rotation=0)

    plt.tight_layout()

    output = PLOTS_DIR / "role_occupancy.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_role_consistency(data):

    plt.figure(figsize=(9, 6))

    for label in [
        "benign",
        "rejected",
    ]:

        values = (
            data.loc[
                data["label"] == label,
                "role_consistency",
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

    plt.title("Role Consistency")

    plt.xlabel("Fraction of observations in dominant role")

    plt.ylabel("Cumulative proportion of relay-month observations")

    plt.legend(title="Relay type")

    plt.grid(alpha=0.25)

    plt.tight_layout()

    output = PLOTS_DIR / "role_consistency_ecdf.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_stayed_role(data):

    columns = {
        "Middle": "stayed_middle",
        "Guard": "stayed_guard",
        "Exit": "stayed_exit",
        "Guard+Exit": "stayed_guard_exit",
    }

    rows = []

    for role, column in columns.items():

        for label in [
            "benign",
            "rejected",
        ]:

            values = data.loc[
                data["label"] == label,
                column,
            ]

            rows.append(
                {
                    "role": role,
                    "label": label,
                    "percentage": values.mean() * 100,
                }
            )

    plot_data = pd.DataFrame(rows)

    pivot = plot_data.pivot(
        index="role",
        columns="label",
        values="percentage",
    ).reindex(ROLES)

    ax = pivot.plot(
        kind="bar",
        figsize=(9, 6),
    )

    ax.set_title("Relays Remaining Exclusively in One Role")

    ax.set_xlabel("Role")

    ax.set_ylabel("Relay-month observations (%)")

    ax.legend(title="Relay type")

    plt.xticks(rotation=0)

    plt.tight_layout()

    output = PLOTS_DIR / "role_stayed_exclusive.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_role_transition_rate(data):

    plt.figure(figsize=(9, 6))

    for label in [
        "benign",
        "rejected",
    ]:

        values = (
            data.loc[
                data["label"] == label,
                "role_transition_rate",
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

    plt.title("Role Transition Rate")

    plt.xlabel("Role changes per valid hourly transition")

    plt.ylabel("Cumulative proportion of relay-month observations")

    plt.legend(title="Relay type")

    plt.grid(alpha=0.25)

    plt.tight_layout()

    output = PLOTS_DIR / "role_transition_rate_ecdf.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_role_transition_types(data):

    transition_columns = [
        column for column in data.columns if column.startswith("transition_")
    ]

    rows = []

    for label in [
        "benign",
        "rejected",
    ]:

        group = data[data["label"] == label]

        total_transitions = group["role_transition_count"].sum()

        if total_transitions == 0:
            continue

        for column in transition_columns:

            count = group[column].fillna(0).sum()

            if count == 0:
                continue

            transition = column.replace(
                "transition_",
                "",
                1,
            )

            rows.append(
                {
                    "transition": transition,
                    "label": label,
                    "percentage": count / total_transitions * 100,
                }
            )

    if not rows:
        print("No role transitions to plot.")
        return

    plot_data = pd.DataFrame(rows)

    # Sort transition types by their combined importance
    order = (
        plot_data.groupby("transition")["percentage"]
        .sum()
        .sort_values(ascending=True)
        .index
    )

    pivot = (
        plot_data.pivot(
            index="transition",
            columns="label",
            values="percentage",
        )
        .fillna(0)
        .reindex(order)
    )

    ax = pivot.plot(
        kind="barh",
        figsize=(10, 8),
    )

    ax.set_title("Role Transition Types")

    ax.set_xlabel("Share of all role transitions (%)")

    ax.set_ylabel("Transition")

    ax.legend(title="Relay type")

    plt.tight_layout()

    output = PLOTS_DIR / "role_transition_types.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


# 6. Flag prevalence difference
# Main flag comparison:
# rejected mean fraction - benign mean fraction
#
# Positive = flag more prevalent among rejected relays.
# Negative = flag more prevalent among benign relays.


def plot_flag_prevalence_difference(data):

    rows = []

    for flag in FLAGS:

        column = f"flag_{flag}_fraction"

        benign = (
            data.loc[
                data["label"] == "benign",
                column,
            ].mean()
            * 100
        )

        rejected = (
            data.loc[
                data["label"] == "rejected",
                column,
            ].mean()
            * 100
        )

        rows.append(
            {
                "flag": flag,
                "difference": rejected - benign,
            }
        )

    differences = pd.DataFrame(rows).sort_values("difference").set_index("flag")

    ax = differences.plot(
        kind="barh",
        y="difference",
        legend=False,
        figsize=(10, 7),
    )

    ax.axvline(
        0,
        linewidth=1,
    )

    ax.set_title("Difference in Consensus Flag Prevalence")

    ax.set_xlabel("Rejected - benign (percentage points)")

    ax.set_ylabel("Consensus flag")

    plt.tight_layout()

    output = PLOTS_DIR / "flag_prevalence_difference.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_flag_ever_difference(data):

    rows = []

    for flag in FLAGS:

        column = f"flag_{flag}_ever"

        benign = (
            data.loc[
                data["label"] == "benign",
                column,
            ].mean()
            * 100
        )

        rejected = (
            data.loc[
                data["label"] == "rejected",
                column,
            ].mean()
            * 100
        )

        rows.append(
            {
                "flag": flag,
                "difference": rejected - benign,
            }
        )

    differences = pd.DataFrame(rows).sort_values("difference").set_index("flag")

    ax = differences.plot(
        kind="barh",
        y="difference",
        legend=False,
        figsize=(10, 7),
    )

    ax.axvline(
        0,
        linewidth=1,
    )

    ax.set_title("Difference in Relays Ever Receiving Each Flag")

    ax.set_xlabel("Rejected - benign (percentage points)")

    ax.set_ylabel("Consensus flag")

    plt.tight_layout()

    output = PLOTS_DIR / "flag_ever_difference.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_flag_prevalence(data):

    rows = []

    for flag in FLAGS:

        column = f"flag_{flag}_fraction"

        for label in [
            "benign",
            "rejected",
        ]:

            percentage = (
                data.loc[
                    data["label"] == label,
                    column,
                ].mean()
                * 100
            )

            rows.append(
                {
                    "flag": flag,
                    "label": label,
                    "percentage": percentage,
                }
            )

    plot_data = pd.DataFrame(rows)

    pivot = plot_data.pivot(
        index="flag",
        columns="label",
        values="percentage",
    )

    pivot["average"] = pivot.mean(axis=1)

    pivot = pivot.sort_values("average").drop(columns="average")

    ax = pivot.plot(
        kind="barh",
        figsize=(10, 8),
    )

    ax.set_title("Consensus Flag Prevalence")

    ax.set_xlabel("Mean fraction of observed consensuses (%)")

    ax.set_ylabel("Consensus flag")

    ax.legend(title="Relay type")

    plt.tight_layout()

    output = PLOTS_DIR / "flag_prevalence.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_flag_richness(data):

    plt.figure(figsize=(9, 6))

    for label in [
        "benign",
        "rejected",
    ]:

        values = (
            data.loc[
                data["label"] == label,
                "mean_active_flag_count",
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

    plt.title("Consensus Flag Richness")

    plt.xlabel("Mean number of active flags")

    plt.ylabel("Cumulative proportion of relay-month observations")

    plt.legend(title="Relay type")

    plt.grid(alpha=0.25)

    plt.tight_layout()

    output = PLOTS_DIR / "flag_richness_ecdf.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def plot_flag_profile_stability(data):

    counts = (
        data.groupby(
            [
                "label",
                "distinct_flag_configurations",
            ]
        )
        .size()
        .rename("count")
        .reset_index()
    )

    counts["percentage"] = (
        counts["count"] / counts.groupby("label")["count"].transform("sum") * 100
    )

    pivot = counts.pivot(
        index="distinct_flag_configurations",
        columns="label",
        values="percentage",
    ).fillna(0)

    ax = pivot.plot(
        kind="bar",
        figsize=(10, 6),
    )

    ax.set_title("Number of Distinct Consensus Flag Profiles")

    ax.set_xlabel("Distinct flag configurations during matched month")

    ax.set_ylabel("Relay-month observations (%)")

    ax.legend(title="Relay type")

    plt.xticks(rotation=0)

    plt.tight_layout()

    output = PLOTS_DIR / "flag_profile_stability.pdf"

    plt.savefig(
        output,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()

    print(f"Saved: {output}")


def run():

    print("\n--- Role and Flag Plots ---")
    data = load_data()

    plot_role_occupancy(data)
    plot_role_consistency(data)
    plot_stayed_role(data)
    plot_role_transition_rate(data)
    plot_role_transition_types(data)
    plot_flag_prevalence(data)
    plot_flag_prevalence_difference(data)
    plot_flag_ever_difference(data)
    plot_flag_richness(data)
    plot_flag_profile_stability(data)

    print("\nRole and flag plots complete.")
