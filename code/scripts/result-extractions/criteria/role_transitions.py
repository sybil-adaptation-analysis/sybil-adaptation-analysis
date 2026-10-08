import sqlite3
from collections import Counter

import numpy as np
import pandas as pd

from config import (
    DB_PATH,
    CONTROL_GROUPS_PATH,
    RESULTS_DIR,
)

FLAGS = {
    "authority": "flag_authority",
    "bad_exit": "flag_bad_exit",
    "exit": "flag_exit",
    "fast": "flag_fast",
    "guard": "flag_guard",
    "hs_dir": "flag_hs_dir",
    "middle_only": "flag_middle_only",
    "no_ed_consensus": "flag_no_ed_consensus",
    "stable": "flag_stable",
    "stale_desc": "flag_stale_desc",
    "running": "flag_running",
    "valid": "flag_valid",
    "v2_dir": "flag_v2_dir",
}


# Running and Valid are expected to be baseline properties
# in this dataset, so they are excluded from richness/profile
# calculations but are still included in the prevalence tables.
NONTRIVIAL_FLAGS = {
    name: column for name, column in FLAGS.items() if name not in {"running", "valid"}
}


ROLES = [
    "Middle",
    "Guard",
    "Exit",
    "Guard+Exit",
]


def get_role(flag_guard, flag_exit):

    guard = int(flag_guard or 0)
    exit_ = int(flag_exit or 0)

    if guard and exit_:
        return "Guard+Exit"

    if guard:
        return "Guard"

    if exit_:
        return "Exit"

    return "Middle"


def get_flag_configuration(row):
    """
    Complete non-trivial flag configuration.

    Running and Valid are deliberately excluded.
    """

    active = []

    for flag_name, column in NONTRIVIAL_FLAGS.items():

        if int(row[column]) == 1:
            active.append(flag_name)

    if not active:
        return "none"

    return "|".join(active)


def get_month_range(year, month):

    start = pd.Timestamp(
        year=int(year),
        month=int(month),
        day=1,
        tz="UTC",
    )

    end = start + pd.offsets.MonthBegin(1)

    return (
        int(start.timestamp()),
        int(end.timestamp()),
    )


def load_month_states(
    conn,
    year,
    month,
    fingerprints,
):

    fingerprints = list(set(fingerprints))

    if not fingerprints:
        return pd.DataFrame()

    start_ts, end_ts = get_month_range(
        year,
        month,
    )

    flag_columns = ",\n                ".join(FLAGS.values())

    batch_size = 500
    frames = []

    for i in range(
        0,
        len(fingerprints),
        batch_size,
    ):

        batch = fingerprints[i : i + batch_size]

        placeholders = ",".join("?" for _ in batch)

        query = f"""
            SELECT
                fingerprint,
                consensus_time,
                {flag_columns}
            FROM consensus_states
            WHERE consensus_time >= ?
              AND consensus_time < ?
              AND fingerprint IN ({placeholders})
            ORDER BY fingerprint, consensus_time
        """

        params = [start_ts, end_ts] + batch

        frame = pd.read_sql_query(
            query,
            conn,
            params=params,
        )

        frames.append(frame)

    if not frames:
        return pd.DataFrame()

    return pd.concat(
        frames,
        ignore_index=True,
    )


def analyse_fingerprint(
    fingerprint,
    states,
    year,
    month,
    label,
):

    states = (
        states.sort_values("consensus_time")
        .drop_duplicates(
            subset=["consensus_time"],
            keep="last",
        )
        .reset_index(drop=True)
        .copy()
    )

    if states.empty:
        return None

    for column in FLAGS.values():

        states[column] = states[column].fillna(0).astype(int)

    times = states["consensus_time"].astype(int).to_numpy()

    n_observations = len(states)

    valid_pairs = []

    for i in range(
        1,
        n_observations,
    ):

        if times[i] - times[i - 1] == 3600:
            valid_pairs.append((i - 1, i))

    n_valid_pairs = len(valid_pairs)

    states["role"] = states.apply(
        lambda row: get_role(
            row["flag_guard"],
            row["flag_exit"],
        ),
        axis=1,
    )

    roles = states["role"].tolist()

    role_counts = Counter(roles)

    role_fractions = {role: role_counts.get(role, 0) / n_observations for role in ROLES}

    max_role_count = max(role_counts.values())

    dominant_roles = sorted(
        [role for role, count in role_counts.items() if count == max_role_count]
    )

    dominant_role = "|".join(dominant_roles)

    role_consistency = max_role_count / n_observations

    distinct_roles = len(role_counts)

    stayed_single_role = int(distinct_roles == 1)

    stayed_middle = int(stayed_single_role and roles[0] == "Middle")

    stayed_guard = int(stayed_single_role and roles[0] == "Guard")

    stayed_exit = int(stayed_single_role and roles[0] == "Exit")

    stayed_guard_exit = int(stayed_single_role and roles[0] == "Guard+Exit")

    role_transition_count = 0
    transition_types = Counter()

    for previous_i, current_i in valid_pairs:

        previous_role = roles[previous_i]

        current_role = roles[current_i]

        if previous_role != current_role:

            role_transition_count += 1

            transition_types[f"{previous_role}->{current_role}"] += 1

    transition_rate = (
        role_transition_count / n_valid_pairs if n_valid_pairs > 0 else np.nan
    )

    result = {
        "year": year,
        "month": month,
        "fingerprint": fingerprint,
        "label": label,
        "observations": n_observations,
        "valid_hourly_pairs": n_valid_pairs,
        # Role occupancy
        "middle_fraction": role_fractions["Middle"],
        "guard_fraction": role_fractions["Guard"],
        "exit_fraction": role_fractions["Exit"],
        "guard_exit_fraction": role_fractions["Guard+Exit"],
        # Role stability
        "dominant_role": dominant_role,
        "role_consistency": role_consistency,
        "distinct_roles": distinct_roles,
        # Stayed in role
        "stayed_single_role": stayed_single_role,
        "stayed_middle": stayed_middle,
        "stayed_guard": stayed_guard,
        "stayed_exit": stayed_exit,
        "stayed_guard_exit": stayed_guard_exit,
        # Role transitions
        "role_transition_count": role_transition_count,
        "role_transition_rate": transition_rate,
    }

    for transition, count in transition_types.items():

        result[f"transition_{transition}"] = count

    for flag_name, column in FLAGS.items():

        values = states[column].to_numpy()

        # Fraction of observed consensuses where flag appears.
        result[f"flag_{flag_name}_fraction"] = values.mean()

        # Did relay receive this flag at least once?
        result[f"flag_{flag_name}_ever"] = int(np.any(values == 1))

    nontrivial_columns = list(NONTRIVIAL_FLAGS.values())

    states["active_flag_count"] = states[nontrivial_columns].sum(axis=1)

    result["mean_active_flag_count"] = states["active_flag_count"].mean()

    result["median_active_flag_count"] = states["active_flag_count"].median()

    states["flag_configuration"] = states.apply(
        get_flag_configuration,
        axis=1,
    )

    configurations = states["flag_configuration"]

    result["distinct_flag_configurations"] = configurations.nunique()

    result["dominant_flag_configuration_fraction"] = configurations.value_counts(
        normalize=True
    ).iloc[0]

    return result


def analyse_month(
    conn,
    year,
    month,
    case_fps,
    control_fps,
):

    fingerprints = set(case_fps) | set(control_fps)

    states = load_month_states(
        conn,
        year,
        month,
        fingerprints,
    )

    if states.empty:
        return pd.DataFrame()

    grouped = {
        fingerprint: group for fingerprint, group in states.groupby("fingerprint")
    }

    rows = []

    for fingerprint in fingerprints:

        fingerprint_states = grouped.get(fingerprint)

        # Do not interpret complete absence as Middle
        # or as zero transitions.
        if fingerprint_states is None:
            continue

        if fingerprint in case_fps:
            label = "rejected"
        else:
            label = "benign"

        result = analyse_fingerprint(
            fingerprint,
            fingerprint_states,
            year,
            month,
            label,
        )

        if result is not None:
            rows.append(result)

    return pd.DataFrame(rows)


def write_report(results):

    output = RESULTS_DIR / "role_flags.txt"

    with open(output, "w") as f:

        f.write("ROLE AND CONSENSUS FLAG ANALYSIS\n")

        f.write("================================\n\n")

        f.write(
            "Middle     = Guard=0, Exit=0\n"
            "Guard      = Guard=1, Exit=0\n"
            "Exit       = Guard=0, Exit=1\n"
            "Guard+Exit = Guard=1, Exit=1\n\n"
        )

        f.write(
            "Role and flag fractions use only consensuses "
            "where the relay was observed.\n"
        )

        f.write(
            "Role transitions use only consecutive "
            "consensuses exactly 3600 seconds apart.\n\n"
        )

        f.write("OBSERVATIONS\n" "------------\n")

        table = results.groupby("label")["observations"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )

        f.write(table.to_string())

        f.write("\n\n")

        f.write("ROLE OCCUPANCY (%)\n" "------------------\n")

        rows = []

        role_columns = {
            "Middle": "middle_fraction",
            "Guard": "guard_fraction",
            "Exit": "exit_fraction",
            "Guard+Exit": "guard_exit_fraction",
        }

        for role, column in role_columns.items():

            row = {"role": role}

            for label in [
                "benign",
                "rejected",
            ]:

                group = results[results["label"] == label]

                row[label] = group[column].mean() * 100

            rows.append(row)

        table = pd.DataFrame(rows).set_index("role")

        f.write(table.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")

        f.write("DOMINANT ROLE (%)\n" "-----------------\n")

        dominant = (
            results.groupby(
                [
                    "label",
                    "dominant_role",
                ]
            )
            .size()
            .rename("count")
            .reset_index()
        )

        dominant["percentage"] = (
            dominant["count"]
            / dominant.groupby("label")["count"].transform("sum")
            * 100
        )

        table = dominant.pivot(
            index="dominant_role",
            columns="label",
            values="percentage",
        ).fillna(0)

        f.write(table.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")

        f.write("ROLE CONSISTENCY\n" "----------------\n")

        table = results.groupby("label")["role_consistency"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )

        f.write(table.to_string(float_format=lambda x: f"{x:.6f}"))

        f.write("\n\n")

        f.write(
            "STAYED EXCLUSIVELY IN ONE ROLE (%)\n"
            "----------------------------------\n"
        )

        rows = []

        stayed_columns = {
            "Any single role": "stayed_single_role",
            "Middle": "stayed_middle",
            "Guard": "stayed_guard",
            "Exit": "stayed_exit",
            "Guard+Exit": "stayed_guard_exit",
        }

        for name, column in stayed_columns.items():

            row = {"role": name}

            for label in [
                "benign",
                "rejected",
            ]:

                group = results[results["label"] == label]

                row[label] = group[column].mean() * 100

            rows.append(row)

        table = pd.DataFrame(rows).set_index("role")

        f.write(table.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")

        f.write("ROLE TRANSITION RATE\n" "--------------------\n")

        table = results.groupby("label")["role_transition_rate"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )

        f.write(table.to_string(float_format=lambda x: f"{x:.6f}"))

        f.write("\n\n")

        f.write("ROLE TRANSITION TYPES\n" "---------------------\n")

        transition_columns = sorted(
            [column for column in results.columns if column.startswith("transition_")]
        )

        rows = []

        for column in transition_columns:

            transition = column.replace(
                "transition_",
                "",
                1,
            )

            for label in [
                "benign",
                "rejected",
            ]:

                group = results[results["label"] == label]

                count = group[column].fillna(0).sum()

                total = group["role_transition_count"].sum()

                percentage = count / total * 100 if total > 0 else np.nan

                rows.append(
                    {
                        "transition": transition,
                        "label": label,
                        "count": int(count),
                        "percentage": percentage,
                    }
                )

        transition_table = pd.DataFrame(rows)

        if not transition_table.empty:

            f.write(
                transition_table.to_string(
                    index=False,
                    float_format=lambda x: f"{x:.3f}",
                )
            )

        f.write("\n\n")

        f.write("FLAG PREVALENCE\n")

        f.write("Mean fraction of observed consensuses " "carrying each flag (%)\n")

        f.write("---------------------------------------------------\n")

        rows = []

        for flag in FLAGS:

            column = f"flag_{flag}_fraction"

            benign = (
                results.loc[
                    results["label"] == "benign",
                    column,
                ].mean()
                * 100
            )

            rejected = (
                results.loc[
                    results["label"] == "rejected",
                    column,
                ].mean()
                * 100
            )

            rows.append(
                {
                    "flag": flag,
                    "benign": benign,
                    "rejected": rejected,
                    "difference": rejected - benign,
                }
            )

        prevalence = (
            pd.DataFrame(rows)
            .sort_values(
                "difference",
                ascending=False,
            )
            .set_index("flag")
        )

        f.write(prevalence.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")
        f.write("RELAYS THAT EVER RECEIVED EACH FLAG (%)\n")

        f.write("Difference = rejected - benign percentage points\n")

        f.write("--------------------------------------------------\n")

        rows = []
        for flag in FLAGS:
            column = f"flag_{flag}_ever"

            benign = (
                results.loc[
                    results["label"] == "benign",
                    column,
                ].mean()
                * 100
            )

            rejected = (
                results.loc[
                    results["label"] == "rejected",
                    column,
                ].mean()
                * 100
            )

            rows.append(
                {
                    "flag": flag,
                    "benign": benign,
                    "rejected": rejected,
                    "difference": rejected - benign,
                }
            )

        incidence = (
            pd.DataFrame(rows)
            .sort_values(
                "difference",
                ascending=False,
            )
            .set_index("flag")
        )

        f.write(incidence.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")

        f.write("FLAG RICHNESS\n" "-------------\n")
        f.write("Running and Valid excluded from flag count.\n\n")

        table = results.groupby("label")["mean_active_flag_count"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )
        f.write(table.to_string(float_format=lambda x: f"{x:.6f}"))
        f.write("\n\n")

        f.write("FLAG PROFILE STABILITY\n" "----------------------\n")

        table = results.groupby("label").agg(
            mean_distinct_configurations=(
                "distinct_flag_configurations",
                "mean",
            ),
            median_distinct_configurations=(
                "distinct_flag_configurations",
                "median",
            ),
            mean_dominant_configuration_fraction=(
                "dominant_flag_configuration_fraction",
                "mean",
            ),
            median_dominant_configuration_fraction=(
                "dominant_flag_configuration_fraction",
                "median",
            ),
        )

        f.write(table.to_string(float_format=lambda x: f"{x:.6f}"))

        f.write("\n")

    print(f"Saved report: {output}")


def run():

    print("\n--- Role and Flag Analysis ---")

    controls = pd.read_csv(CONTROL_GROUPS_PATH)

    conn = sqlite3.connect(DB_PATH)

    all_results = []

    for (
        year,
        month,
    ), group in controls.groupby(
        [
            "year",
            "month",
        ]
    ):

        year = int(year)
        month = int(month)

        print(f"Processing " f"{year}-{month:02d}...")

        case_fps = set(group["case_fingerprint"])

        control_fps = set(group["control_fingerprint"])

        monthly = analyse_month(
            conn,
            year,
            month,
            case_fps,
            control_fps,
        )

        if not monthly.empty:
            all_results.append(monthly)

    conn.close()

    if not all_results:

        print("No role/flag observations generated.")

        return

    results = pd.concat(
        all_results,
        ignore_index=True,
    )

    transition_columns = [
        column for column in results.columns if column.startswith("transition_")
    ]

    if transition_columns:

        results[transition_columns] = results[transition_columns].fillna(0).astype(int)
    csv_path = RESULTS_DIR / "role_flags.csv"

    results.to_csv(
        csv_path,
        index=False,
    )

    print(f"\nSaved data: {csv_path}")

    write_report(results)

    print("\nRole and flag analysis complete.")
