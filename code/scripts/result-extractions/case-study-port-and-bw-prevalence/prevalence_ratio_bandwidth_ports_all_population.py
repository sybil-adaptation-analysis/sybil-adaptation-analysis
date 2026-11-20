# criteria/prevalence_ratio_bandwidth_ports.py

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

DB_PATH = Path("../tor_2018_2026_full.sqlite")

OUT_DIR = Path("prevalence-ratio-case-study-all-population")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BANDWIDTH_OUT = (
    OUT_DIR / "bandwidth_prevalence_ratios_all_benign.csv"
)

PORT_OUT = (
    OUT_DIR / "exit_accept_port_prevalence_ratios_all_benign.csv"
)

SUMMARY_OUT = (
    OUT_DIR / "prevalence_ratio_summary_all_benign.txt"
)


BANDWIDTH_COLUMNS = [
    "bandwidth_avg",
    "bandwidth_burst",
    "bandwidth_observed",
]

TOP_N_PRINT = 20


# ============================================================
# Population creation
# ============================================================

def create_population_tables(conn):
    """
    Rejected:
        fingerprints occurring in server_descriptors
        AND rejected_fingerprints.

    Benign:
        fingerprints occurring in server_descriptors
        that NEVER occur in rejected_fingerprints.
    """

    conn.execute(
        "DROP TABLE IF EXISTS temp_rejected"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_rejected AS

        SELECT DISTINCT sd.fingerprint
        FROM server_descriptors sd

        INNER JOIN rejected_fingerprints rf
            ON rf.fingerprint = sd.fingerprint
    """)

    conn.execute("""
        CREATE UNIQUE INDEX
        temp_idx_rejected_fp
        ON temp_rejected(fingerprint)
    """)

    conn.execute(
        "DROP TABLE IF EXISTS temp_benign"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_benign AS

        SELECT DISTINCT sd.fingerprint
        FROM server_descriptors sd

        WHERE NOT EXISTS (
            SELECT 1
            FROM rejected_fingerprints rf
            WHERE rf.fingerprint = sd.fingerprint
        )
    """)

    conn.execute("""
        CREATE UNIQUE INDEX
        temp_idx_benign_fp
        ON temp_benign(fingerprint)
    """)

    rejected_total = conn.execute("""
        SELECT COUNT(*)
        FROM temp_rejected
    """).fetchone()[0]

    benign_total = conn.execute("""
        SELECT COUNT(*)
        FROM temp_benign
    """).fetchone()[0]

    return (
        rejected_total,
        benign_total,
    )


# ============================================================
# General helper
# ============================================================

def calculate_ratio(
    rejected_prevalence,
    benign_prevalence,
):
    """
    prevalence ratio =
        rejected prevalence / benign prevalence
    """

    if benign_prevalence == 0:

        if rejected_prevalence > 0:
            return np.inf

        return np.nan

    return (
        rejected_prevalence
        / benign_prevalence
    )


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

    Descriptor frequency is irrelevant here.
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
    benign_total,
):
    results = []

    for metric in BANDWIDTH_COLUMNS:

        print(
            f"Analysing {metric}..."
        )

        rejected = get_bandwidth_counts(
            conn,
            "temp_rejected",
            metric,
        ).rename(
            columns={
                "relay_count":
                    "rejected_relays"
            }
        )

        benign = get_bandwidth_counts(
            conn,
            "temp_benign",
            metric,
        ).rename(
            columns={
                "relay_count":
                    "benign_relays"
            }
        )

        # Only bandwidth values that occur among
        # rejected relays are relevant.
        values = rejected.merge(
            benign,
            on="value",
            how="left",
        )

        values[
            "benign_relays"
        ] = (
            values[
                "benign_relays"
            ]
            .fillna(0)
            .astype(int)
        )

        values[
            "rejected_relays"
        ] = values[
            "rejected_relays"
        ].astype(int)

        # ----------------------------------------------------
        # Prevalence
        # ----------------------------------------------------

        values[
            "rejected_prevalence"
        ] = (
            values[
                "rejected_relays"
            ]
            / rejected_total
        )

        values[
            "benign_prevalence"
        ] = (
            values[
                "benign_relays"
            ]
            / benign_total
        )

        values[
            "rejected_percentage"
        ] = (
            values[
                "rejected_prevalence"
            ]
            * 100
        )

        values[
            "benign_percentage"
        ] = (
            values[
                "benign_prevalence"
            ]
            * 100
        )

        # ----------------------------------------------------
        # Ratio
        # ----------------------------------------------------

        values[
            "prevalence_ratio"
        ] = values.apply(
            lambda row:
                calculate_ratio(
                    row[
                        "rejected_prevalence"
                    ],
                    row[
                        "benign_prevalence"
                    ],
                ),
            axis=1,
        )

        values[
            "prevalence_gap_percentage_points"
        ] = (
            values[
                "rejected_percentage"
            ]
            - values[
                "benign_percentage"
            ]
        )

        values.insert(
            0,
            "metric",
            metric,
        )

        results.append(
            values
        )

    result = pd.concat(
        results,
        ignore_index=True,
    )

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
# EXIT POLICY PORTS
# ============================================================

def detect_accept_action(conn):
    """
    Determine how ACCEPT is stored.

    Your current database normally uses:
        1 = accept
        0 = reject
    """

    actions = pd.read_sql_query(
        """
        SELECT DISTINCT action
        FROM descriptor_exit_policy_rules
        WHERE action IS NOT NULL
        """,
        conn,
    )["action"].tolist()

    print(
        f"Exit-policy action values found: "
        f"{actions}"
    )

    if 1 in actions:
        print(
            "Using action = 1 as ACCEPT."
        )

        return 1

    for value in actions:

        if (
            isinstance(value, str)
            and value.strip().lower()
            == "accept"
        ):

            print(
                f"Using action = {value!r} "
                "as ACCEPT."
            )

            return value

    raise ValueError(
        "Could not determine ACCEPT action."
    )


def load_accept_ranges(
    conn,
    population_table,
    accept_action,
):
    """
    Load unique fingerprint + ACCEPT port ranges.

    Current schema:
        port_start
        port_end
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
        params=[
            accept_action
        ],
    )


def merge_intervals(intervals):
    """
    Merge overlapping / adjacent ACCEPT ranges for
    one fingerprint.

    This prevents a relay from being counted twice
    for a single port.
    """

    if not intervals:
        return []

    intervals = sorted(
        intervals
    )

    merged = []

    current_start, current_end = (
        intervals[0]
    )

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
    Count how many UNIQUE fingerprints advertise
    each TCP port in at least one ACCEPT rule.

    Uses a difference array to efficiently process
    ranges such as 1-65535.
    """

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

    ranges[
        "port_start"
    ] = pd.to_numeric(
        ranges[
            "port_start"
        ],
        errors="coerce",
    )

    ranges[
        "port_end"
    ] = pd.to_numeric(
        ranges[
            "port_end"
        ],
        errors="coerce",
    )

    ranges = ranges.dropna(
        subset=[
            "port_start",
            "port_end",
        ]
    )

    ranges[
        "port_start"
    ] = ranges[
        "port_start"
    ].astype(int)

    ranges[
        "port_end"
    ] = ranges[
        "port_end"
    ].astype(int)

    # --------------------------------------------------------
    # Process each relay independently
    # --------------------------------------------------------

    for fingerprint, group in ranges.groupby(
        "fingerprint",
        sort=False,
    ):

        intervals = []

        for row in group.itertuples():

            start = max(
                1,
                int(
                    row.port_start
                ),
            )

            end = min(
                65535,
                int(
                    row.port_end
                ),
            )

            if start > end:
                continue

            intervals.append(
                (
                    start,
                    end,
                )
            )

        merged = merge_intervals(
            intervals
        )

        for start, end in merged:

            diff[start] += 1

            if end < 65535:

                diff[
                    end + 1
                ] -= 1

    return np.cumsum(
        diff
    )


def analyse_ports(
    conn,
    rejected_total,
    benign_total,
):
    accept_action = (
        detect_accept_action(
            conn
        )
    )

    print(
        "Loading rejected ACCEPT "
        "exit-policy ranges..."
    )

    rejected_ranges = (
        load_accept_ranges(
            conn,
            "temp_rejected",
            accept_action,
        )
    )

    print(
        "Loading benign ACCEPT "
        "exit-policy ranges..."
    )

    benign_ranges = (
        load_accept_ranges(
            conn,
            "temp_benign",
            accept_action,
        )
    )

    rejected_policy_fps = (
        rejected_ranges[
            "fingerprint"
        ].nunique()
    )

    benign_policy_fps = (
        benign_ranges[
            "fingerprint"
        ].nunique()
    )

    print(
        f"Rejected relays with >=1 ACCEPT rule: "
        f"{rejected_policy_fps:,}"
    )

    print(
        f"Benign relays with >=1 ACCEPT rule: "
        f"{benign_policy_fps:,}"
    )

    print(
        "Calculating accepted-port prevalence..."
    )

    rejected_counts = (
        count_ports_by_fingerprint(
            rejected_ranges
        )
    )

    benign_counts = (
        count_ports_by_fingerprint(
            benign_ranges
        )
    )

    rows = []

    # --------------------------------------------------------
    # Only ports occurring among rejected relays
    # --------------------------------------------------------

    for port in range(
        1,
        65536,
    ):

        rejected_count = int(
            rejected_counts[
                port
            ]
        )

        if rejected_count == 0:
            continue

        benign_count = int(
            benign_counts[
                port
            ]
        )

        rejected_prevalence = (
            rejected_count
            / rejected_total
        )

        benign_prevalence = (
            benign_count
            / benign_total
        )

        rows.append({
            "port":
                port,

            "rejected_relays":
                rejected_count,

            "benign_relays":
                benign_count,

            "rejected_prevalence":
                rejected_prevalence,

            "benign_prevalence":
                benign_prevalence,

            "rejected_percentage":
                rejected_prevalence
                * 100,

            "benign_percentage":
                benign_prevalence
                * 100,

            "prevalence_ratio":
                calculate_ratio(
                    rejected_prevalence,
                    benign_prevalence,
                ),

            "prevalence_gap_percentage_points":
                (
                    rejected_prevalence
                    - benign_prevalence
                )
                * 100,
        })

    result = pd.DataFrame(
        rows
    )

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
        benign_policy_fps,
    )


# ============================================================
# Output helpers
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
    lines.append(
        "BANDWIDTH PREVALENCE"
    )

    lines.append(
        "=" * 88
    )

    for metric in BANDWIDTH_COLUMNS:

        subset = (
            bandwidth[
                bandwidth["metric"]
                == metric
            ]
            .sort_values(
                "rejected_percentage",
                ascending=False,
            )
            .head(
                TOP_N_PRINT
            )
        )

        lines.append("")
        lines.append(
            metric
        )

        lines.append(
            "-" * 88
        )

        lines.append(
            f"{'value':>14} "
            f"{'rej relays':>10} "
            f"{'rej %':>9} "
            f"{'benign relays':>13} "
            f"{'benign %':>10} "
            f"{'PR':>9}"
        )

        for row in subset.itertuples():

            lines.append(
                f"{int(row.value):>14} "
                f"{row.rejected_relays:>10,} "
                f"{row.rejected_percentage:>8.2f}% "
                f"{row.benign_relays:>13,} "
                f"{row.benign_percentage:>9.2f}% "
                f"{format_ratio(row.prevalence_ratio):>9}"
            )


def add_port_summary(
    lines,
    ports,
):
    lines.append("")
    lines.append("")

    lines.append(
        "ACCEPTED EXIT-POLICY PORT PREVALENCE"
    )

    lines.append(
        "=" * 88
    )

    # --------------------------------------------------------
    # Most common among rejected
    # --------------------------------------------------------

    subset = (
        ports
        .sort_values(
            "rejected_percentage",
            ascending=False,
        )
        .head(
            TOP_N_PRINT
        )
    )

    lines.append("")
    lines.append(
        "Most common ACCEPT ports among rejected relays:"
    )

    lines.append(
        f"{'port':>8} "
        f"{'rej relays':>10} "
        f"{'rej %':>9} "
        f"{'benign relays':>13} "
        f"{'benign %':>10} "
        f"{'PR':>9}"
    )

    for row in subset.itertuples():

        lines.append(
            f"{row.port:>8} "
            f"{row.rejected_relays:>10,} "
            f"{row.rejected_percentage:>8.2f}% "
            f"{row.benign_relays:>13,} "
            f"{row.benign_percentage:>9.2f}% "
            f"{format_ratio(row.prevalence_ratio):>9}"
        )

    # --------------------------------------------------------
    # Strongest ratios
    #
    # Require >=5 rejected fingerprints so that one
    # isolated relay does not dominate the result.
    # --------------------------------------------------------

    supported = ports[
        ports[
            "rejected_relays"
        ] >= 5
    ]

    strongest = (
        supported
        .sort_values(
            [
                "prevalence_ratio",
                "rejected_relays",
            ],
            ascending=[
                False,
                False,
            ],
        )
        .head(
            TOP_N_PRINT
        )
    )

    lines.append("")
    lines.append(
        "Highest prevalence ratios "
        "(>=5 rejected relays):"
    )

    lines.append(
        f"{'port':>8} "
        f"{'rej relays':>10} "
        f"{'rej %':>9} "
        f"{'benign relays':>13} "
        f"{'benign %':>10} "
        f"{'PR':>9}"
    )

    for row in strongest.itertuples():

        lines.append(
            f"{row.port:>8} "
            f"{row.rejected_relays:>10,} "
            f"{row.rejected_percentage:>8.2f}% "
            f"{row.benign_relays:>13,} "
            f"{row.benign_percentage:>9.2f}% "
            f"{format_ratio(row.prevalence_ratio):>9}"
        )


# ============================================================
# Main
# ============================================================

def main():

    conn = sqlite3.connect(
        DB_PATH
    )

    conn.execute(
        "PRAGMA temp_store = MEMORY"
    )

    conn.execute(
        "PRAGMA cache_size = -1000000"
    )

    print(
        "Building rejected and benign populations..."
    )

    (
        rejected_total,
        benign_total,
    ) = create_population_tables(
        conn
    )

    print("")
    print(
        f"Rejected fingerprints: "
        f"{rejected_total:,}"
    )

    print(
        f"Never-rejected benign fingerprints: "
        f"{benign_total:,}"
    )

    # ========================================================
    # Bandwidth
    # ========================================================

    print("")
    print(
        "Analysing bandwidth values..."
    )

    bandwidth = (
        analyse_bandwidth(
            conn,
            rejected_total,
            benign_total,
        )
    )

    bandwidth.to_csv(
        BANDWIDTH_OUT,
        index=False,
    )

    # ========================================================
    # Ports
    # ========================================================

    print("")
    print(
        "Analysing exit-policy ACCEPT ports..."
    )

    (
        ports,
        rejected_policy_fps,
        benign_policy_fps,
    ) = analyse_ports(
        conn,
        rejected_total,
        benign_total,
    )

    ports.to_csv(
        PORT_OUT,
        index=False,
    )

    conn.close()

    # ========================================================
    # Text summary
    # ========================================================

    lines = []

    lines.append(
        "PREVALENCE-RATIO ANALYSIS"
    )

    lines.append(
        "=" * 88
    )

    lines.append(
        f"Rejected fingerprints: "
        f"{rejected_total:,}"
    )

    lines.append(
        f"Never-rejected benign fingerprints: "
        f"{benign_total:,}"
    )

    lines.append("")

    lines.append(
        "Population definitions:"
    )

    lines.append(
        "  Rejected = fingerprint appears in "
        "rejected_fingerprints."
    )

    lines.append(
        "  Benign = fingerprint appears in "
        "server_descriptors and never appears in "
        "rejected_fingerprints."
    )

    lines.append("")

    lines.append(
        "Prevalence ratio = "
        "rejected prevalence / benign prevalence"
    )

    lines.append(
        "  PR > 1  -> more prevalent among rejected relays"
    )

    lines.append(
        "  PR < 1  -> more prevalent among benign relays"
    )

    lines.append(
        "  PR = 1  -> equally prevalent"
    )

    lines.append(
        "  PR = inf -> present among rejected relays "
        "but absent from benign relays"
    )

    lines.append("")

    lines.append(
        "All counts use DISTINCT fingerprints, "
        "not descriptor counts."
    )

    lines.append("")

    lines.append(
        f"Rejected relays with >=1 ACCEPT rule: "
        f"{rejected_policy_fps:,}"
    )

    lines.append(
        f"Benign relays with >=1 ACCEPT rule: "
        f"{benign_policy_fps:,}"
    )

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

    text = "\n".join(
        lines
    )

    SUMMARY_OUT.write_text(
        text,
        encoding="utf-8",
    )

    print("")
    print(text)

    print("")
    print(
        f"Saved bandwidth prevalence: "
        f"{BANDWIDTH_OUT}"
    )

    print(
        f"Saved port prevalence: "
        f"{PORT_OUT}"
    )

    print(
        f"Saved summary: "
        f"{SUMMARY_OUT}"
    )


if __name__ == "__main__":
    main()
