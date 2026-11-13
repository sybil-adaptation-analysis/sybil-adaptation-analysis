# criteria/prevalence_ratio_bandwidth_ports.py

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

DB_PATH = Path("../tor_2018_2026_full.sqlite")
CONTROL_GROUPS_PATH = Path("../control_groups_2018-2026.csv")

OUT_DIR = Path("prevalence-ratio-case-study")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BANDWIDTH_OUT = OUT_DIR / "bandwidth_prevalence_ratios.csv"

PORT_OUT = OUT_DIR / "exit_accept_port_prevalence_ratios.csv"

SUMMARY_OUT = OUT_DIR / "prevalence_ratio_summary.txt"


BANDWIDTH_COLUMNS = [
    "bandwidth_avg",
    "bandwidth_burst",
    "bandwidth_observed",
]

TOP_N_PRINT = 20


# ============================================================
# Population loading
# ============================================================


def load_populations():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"].dropna().unique())

    controls = set(matching["control_fingerprint"].dropna().unique())

    # Controls should not be rejected.
    overlap = rejected & controls

    if overlap:
        print(
            f"WARNING: {len(overlap):,} fingerprints occur "
            "as both rejected and controls."
        )

        print("Removing them from the control population.")

        controls -= rejected

    return rejected, controls


def create_population_tables(
    conn,
    rejected,
    controls,
):
    conn.execute("DROP TABLE IF EXISTS temp_rejected")

    conn.execute("""
        CREATE TEMP TABLE temp_rejected (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        """
        INSERT INTO temp_rejected
        VALUES (?)
        """,
        [(fp,) for fp in rejected],
    )

    conn.execute("DROP TABLE IF EXISTS temp_controls")

    conn.execute("""
        CREATE TEMP TABLE temp_controls (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        """
        INSERT INTO temp_controls
        VALUES (?)
        """,
        [(fp,) for fp in controls],
    )


# ============================================================
# Helper
# ============================================================


def calculate_ratio(
    rejected_percentage,
    control_percentage,
):
    """
    prevalence ratio =
        rejected prevalence / control prevalence
    """

    if control_percentage == 0:
        if rejected_percentage > 0:
            return np.inf

        return np.nan

    return rejected_percentage / control_percentage


# ============================================================
# BANDWIDTH
# ============================================================


def get_bandwidth_counts(
    conn,
    population_table,
    column,
):
    """
    Count UNIQUE fingerprints that advertised
    each exact bandwidth value at least once.
    """

    return pd.read_sql_query(
        f"""
        SELECT
            sd.{column} AS value,

            COUNT(
                DISTINCT sd.fingerprint
            ) AS relay_count

        FROM server_descriptors sd

        JOIN {population_table} p
          ON p.fingerprint = sd.fingerprint

        WHERE sd.{column} IS NOT NULL

        GROUP BY sd.{column}
        """,
        conn,
    )


def analyse_bandwidth(
    conn,
    rejected_total,
    control_total,
):
    results = []

    for metric in BANDWIDTH_COLUMNS:

        print(f"Analysing {metric}...")

        rejected = get_bandwidth_counts(
            conn,
            "temp_rejected",
            metric,
        ).rename(columns={"relay_count": "rejected_relays"})

        controls = get_bandwidth_counts(
            conn,
            "temp_controls",
            metric,
        ).rename(columns={"relay_count": "control_relays"})

        # We only care about values which occur
        # in rejected relays.
        values = rejected.merge(
            controls,
            on="value",
            how="left",
        )

        values["control_relays"] = values["control_relays"].fillna(0).astype(int)

        values["rejected_relays"] = values["rejected_relays"].astype(int)

        values["rejected_prevalence"] = values["rejected_relays"] / rejected_total

        values["control_prevalence"] = values["control_relays"] / control_total

        values["rejected_percentage"] = values["rejected_prevalence"] * 100

        values["control_percentage"] = values["control_prevalence"] * 100

        values["prevalence_ratio"] = values.apply(
            lambda row: calculate_ratio(
                row["rejected_prevalence"],
                row["control_prevalence"],
            ),
            axis=1,
        )

        values["prevalence_gap_percentage_points"] = (
            values["rejected_percentage"] - values["control_percentage"]
        )

        values.insert(
            0,
            "metric",
            metric,
        )

        results.append(values)

    result = pd.concat(
        results,
        ignore_index=True,
    )

    # Most common rejected values first.
    result = result.sort_values(
        [
            "metric",
            "rejected_percentage",
            "prevalence_ratio",
        ],
        ascending=[
            True,
            False,
            False,
        ],
    )

    return result


# ============================================================
# EXIT-POLICY PORTS
# ============================================================


def detect_accept_action(conn):
    """
    Your parser has previously used numeric actions
    where 1 = accept and 0 = reject.

    This also supports databases where action is
    stored as text.
    """

    actions = pd.read_sql_query(
        """
        SELECT DISTINCT action
        FROM descriptor_exit_policy_rules
        WHERE action IS NOT NULL
        """,
        conn,
    )["action"].tolist()

    print(f"Exit-policy action values found: " f"{actions}")

    # Numeric representation used by the parser.
    if 1 in actions:
        print("Using action = 1 as ACCEPT.")

        return 1

    # String representation, if applicable.
    for value in actions:
        if isinstance(value, str) and value.lower().strip() == "accept":
            print(f"Using action = {value!r} " "as ACCEPT.")

            return value

    raise ValueError(
        "Could not determine the ACCEPT action " "in descriptor_exit_policy_rules."
    )


def load_accept_ranges(
    conn,
    population_table,
    accept_action,
):
    """
    Load distinct fingerprint + accepted port ranges.

    Address restrictions are intentionally ignored here:
    if an accept rule advertises a given port, that port
    is counted as appearing in an accept rule for that relay.
    """

    return pd.read_sql_query(
        f"""
        SELECT DISTINCT
            ep.fingerprint,
            ep.port_start,
            ep.port_end

        FROM descriptor_exit_policy_rules ep

        JOIN {population_table} p
          ON p.fingerprint = ep.fingerprint

        WHERE ep.action = ?
          AND ep.port_start IS NOT NULL
          AND ep.port_end IS NOT NULL
        """,
        conn,
        params=[accept_action],
    )


def merge_intervals(intervals):
    """
    Merge overlapping/adjacent ranges belonging
    to ONE fingerprint.

    This is important so a fingerprint is counted
    only once for each port even if several policy
    rules cover that port.
    """

    if not intervals:
        return []

    intervals = sorted(intervals)

    merged = []

    current_start, current_end = intervals[0]

    for start, end in intervals[1:]:

        if start <= current_end + 1:
            current_end = max(
                current_end,
                end,
            )

        else:
            merged.append(
                (
                    current_start,
                    current_end,
                )
            )

            current_start = start
            current_end = end

    merged.append(
        (
            current_start,
            current_end,
        )
    )

    return merged


def count_ports_by_fingerprint(
    ranges,
):
    """
    Produce the number of UNIQUE fingerprints
    having at least one ACCEPT rule covering
    each port.

    Uses a difference array, so full ranges like
    1-65535 are inexpensive.
    """

    # index 0 unused
    # index 65536 used for range-end subtraction
    diff = np.zeros(
        65537,
        dtype=np.int64,
    )

    if ranges.empty:
        return np.zeros(
            65536,
            dtype=np.int64,
        )

    ranges = ranges.copy()

    ranges["port_start"] = pd.to_numeric(
        ranges["port_start"],
        errors="coerce",
    )

    ranges["port_end"] = pd.to_numeric(
        ranges["port_end"],
        errors="coerce",
    )

    ranges = ranges.dropna(
        subset=[
            "port_start",
            "port_end",
        ]
    )

    ranges["port_start"] = ranges["port_start"].astype(int)

    ranges["port_end"] = ranges["port_end"].astype(int)

    # Process one fingerprint at a time.
    for fingerprint, group in ranges.groupby(
        "fingerprint",
        sort=False,
    ):

        intervals = []

        for row in group.itertuples():

            start = max(
                1,
                int(row.port_start),
            )

            end = min(
                65535,
                int(row.port_end),
            )

            if start > end:
                continue

            intervals.append(
                (
                    start,
                    end,
                )
            )

        # Prevent one fingerprint from being
        # counted multiple times for overlapping
        # accept rules.
        merged = merge_intervals(intervals)

        for start, end in merged:

            diff[start] += 1

            if end < 65535:
                diff[end + 1] -= 1

    counts = np.cumsum(diff)

    return counts


def analyse_ports(
    conn,
    rejected_total,
    control_total,
):
    accept_action = detect_accept_action(conn)

    print("Loading rejected ACCEPT " "exit-policy ranges...")

    rejected_ranges = load_accept_ranges(
        conn,
        "temp_rejected",
        accept_action,
    )

    print("Loading control ACCEPT " "exit-policy ranges...")

    control_ranges = load_accept_ranges(
        conn,
        "temp_controls",
        accept_action,
    )

    rejected_policy_fps = rejected_ranges["fingerprint"].nunique()

    control_policy_fps = control_ranges["fingerprint"].nunique()

    print(f"Rejected relays with >=1 ACCEPT rule: " f"{rejected_policy_fps:,}")

    print(f"Control relays with >=1 ACCEPT rule: " f"{control_policy_fps:,}")

    print("Calculating accepted-port prevalence...")

    rejected_counts = count_ports_by_fingerprint(rejected_ranges)

    control_counts = count_ports_by_fingerprint(control_ranges)

    rows = []

    # Only ports observed in at least one rejected
    # relay's accept rules.
    for port in range(
        1,
        65536,
    ):

        rejected_count = int(rejected_counts[port])

        if rejected_count == 0:
            continue

        control_count = int(control_counts[port])

        rejected_prevalence = rejected_count / rejected_total

        control_prevalence = control_count / control_total

        rows.append(
            {
                "port": port,
                "rejected_relays": rejected_count,
                "control_relays": control_count,
                "rejected_prevalence": rejected_prevalence,
                "control_prevalence": control_prevalence,
                "rejected_percentage": rejected_prevalence * 100,
                "control_percentage": control_prevalence * 100,
                "prevalence_ratio": calculate_ratio(
                    rejected_prevalence,
                    control_prevalence,
                ),
                "prevalence_gap_percentage_points": (
                    rejected_prevalence - control_prevalence
                )
                * 100,
            }
        )

    result = pd.DataFrame(rows)

    result = result.sort_values(
        [
            "rejected_percentage",
            "prevalence_ratio",
        ],
        ascending=[
            False,
            False,
        ],
    )

    return (
        result,
        rejected_policy_fps,
        control_policy_fps,
    )


# ============================================================
# Summary printing
# ============================================================


def format_ratio(value):
    if pd.isna(value):
        return "NaN"

    if np.isinf(value):
        return "inf"

    return f"{value:.2f}"


def add_bandwidth_summary(
    lines,
    bandwidth,
):
    lines.append("BANDWIDTH PREVALENCE")
    lines.append("=" * 80)

    for metric in BANDWIDTH_COLUMNS:

        subset = (
            bandwidth[bandwidth["metric"] == metric]
            .sort_values(
                "rejected_percentage",
                ascending=False,
            )
            .head(TOP_N_PRINT)
        )

        lines.append("")
        lines.append(metric)
        lines.append("-" * 80)

        lines.append(
            f"{'value':>14} "
            f"{'rej relays':>10} "
            f"{'rej %':>9} "
            f"{'ctrl relays':>11} "
            f"{'ctrl %':>9} "
            f"{'PR':>9}"
        )

        for row in subset.itertuples():

            lines.append(
                f"{int(row.value):>14} "
                f"{row.rejected_relays:>10,} "
                f"{row.rejected_percentage:>8.2f}% "
                f"{row.control_relays:>11,} "
                f"{row.control_percentage:>8.2f}% "
                f"{format_ratio(row.prevalence_ratio):>9}"
            )


def add_port_summary(
    lines,
    ports,
):
    lines.append("")
    lines.append("")
    lines.append("ACCEPTED EXIT-POLICY PORT PREVALENCE")
    lines.append("=" * 80)

    subset = ports.sort_values(
        "rejected_percentage",
        ascending=False,
    ).head(TOP_N_PRINT)

    lines.append("")
    lines.append("Most common ACCEPT ports among rejected relays:")

    lines.append(
        f"{'port':>8} "
        f"{'rej relays':>10} "
        f"{'rej %':>9} "
        f"{'ctrl relays':>11} "
        f"{'ctrl %':>9} "
        f"{'PR':>9}"
    )

    for row in subset.itertuples():

        lines.append(
            f"{row.port:>8} "
            f"{row.rejected_relays:>10,} "
            f"{row.rejected_percentage:>8.2f}% "
            f"{row.control_relays:>11,} "
            f"{row.control_percentage:>8.2f}% "
            f"{format_ratio(row.prevalence_ratio):>9}"
        )

    # Also show the strongest ratios, but require
    # some support to avoid a single relay producing
    # meaningless enormous ratios.
    supported = ports[ports["rejected_relays"] >= 5]

    strongest = supported.sort_values(
        [
            "prevalence_ratio",
            "rejected_relays",
        ],
        ascending=[
            False,
            False,
        ],
    ).head(TOP_N_PRINT)

    lines.append("")
    lines.append("Highest prevalence ratios " "(>=5 rejected relays):")

    lines.append(
        f"{'port':>8} "
        f"{'rej relays':>10} "
        f"{'rej %':>9} "
        f"{'ctrl relays':>11} "
        f"{'ctrl %':>9} "
        f"{'PR':>9}"
    )

    for row in strongest.itertuples():

        lines.append(
            f"{row.port:>8} "
            f"{row.rejected_relays:>10,} "
            f"{row.rejected_percentage:>8.2f}% "
            f"{row.control_relays:>11,} "
            f"{row.control_percentage:>8.2f}% "
            f"{format_ratio(row.prevalence_ratio):>9}"
        )


# ============================================================
# Main
# ============================================================


def main():
    rejected, controls = load_populations()

    print(f"Rejected fingerprints: " f"{len(rejected):,}")

    print(f"Control fingerprints: " f"{len(controls):,}")

    conn = sqlite3.connect(DB_PATH)

    conn.execute("PRAGMA temp_store = MEMORY")

    conn.execute("PRAGMA cache_size = -1000000")

    create_population_tables(
        conn,
        rejected,
        controls,
    )

    # ========================================================
    # Bandwidth
    # ========================================================

    bandwidth = analyse_bandwidth(
        conn,
        len(rejected),
        len(controls),
    )

    bandwidth.to_csv(
        BANDWIDTH_OUT,
        index=False,
    )

    # ========================================================
    # Exit-policy ports
    # ========================================================

    (
        ports,
        rejected_policy_fps,
        control_policy_fps,
    ) = analyse_ports(
        conn,
        len(rejected),
        len(controls),
    )

    ports.to_csv(
        PORT_OUT,
        index=False,
    )

    conn.close()

    # ========================================================
    # Summary
    # ========================================================

    lines = []

    lines.append("PREVALENCE-RATIO ANALYSIS")
    lines.append("=" * 80)

    lines.append(f"Rejected fingerprints: " f"{len(rejected):,}")

    lines.append(f"Control fingerprints: " f"{len(controls):,}")

    lines.append("")

    lines.append("Prevalence ratio = " "rejected prevalence / control prevalence")

    lines.append("PR > 1: more prevalent among rejected relays")

    lines.append("PR < 1: more prevalent among controls")

    lines.append("PR = 1: equally prevalent")

    lines.append("PR = inf: observed among rejected relays " "but not among controls")

    lines.append("")

    lines.append("All counts are DISTINCT fingerprints.")

    lines.append("")

    lines.append(
        "Exit-policy port analysis considers ports "
        "appearing in IPv4 ACCEPT rules. Address "
        "restrictions and first-match policy semantics "
        "are not resolved."
    )

    lines.append("")

    lines.append("Rejected relays with >=1 ACCEPT rule: " f"{rejected_policy_fps:,}")

    lines.append("Control relays with >=1 ACCEPT rule: " f"{control_policy_fps:,}")

    lines.append("")
    lines.append("")

    add_bandwidth_summary(
        lines,
        bandwidth,
    )

    add_port_summary(
        lines,
        ports,
    )

    text = "\n".join(lines)

    SUMMARY_OUT.write_text(text)

    print("")
    print(text)

    print("")
    print(f"Saved bandwidth prevalence: " f"{BANDWIDTH_OUT}")

    print(f"Saved port prevalence: " f"{PORT_OUT}")

    print(f"Saved summary: " f"{SUMMARY_OUT}")


if __name__ == "__main__":
    main()
