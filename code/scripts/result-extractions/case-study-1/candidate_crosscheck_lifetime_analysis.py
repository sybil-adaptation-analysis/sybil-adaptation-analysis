import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = "../tor_2018_2026_full.sqlite"

INPUT_FILE = Path(
    "potentially_missed_restart_relays_ip_crosscheck.csv"
)

GROUPS_FILE = Path(
    "../restart-analysis/all_restart_groups_5min.csv"
)

OUT_DIR = Path(".")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_FILE = (
    OUT_DIR
    / "potentially_missed_restart_relays_lifetime.csv"
)


def to_utc(series):
    return pd.to_datetime(
        series,
        unit="s",
        utc=True,
        errors="coerce",
    )


def load_descriptor_lifetimes(
    conn,
    fingerprints,
):
    conn.execute(
        "DROP TABLE IF EXISTS temp_candidates"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_candidates (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_candidates VALUES (?)",
        [(fp,) for fp in fingerprints],
    )

    return pd.read_sql_query("""
        WITH first_times AS (
            SELECT
                sd.fingerprint,
                MIN(sd.published) AS first_published,
                MAX(sd.published) AS last_published,
                COUNT(*) AS descriptor_count
            FROM server_descriptors sd
            JOIN temp_candidates c
              ON c.fingerprint = sd.fingerprint
            GROUP BY sd.fingerprint
        ),

        first_descriptor AS (
            SELECT
                ft.fingerprint,
                ft.first_published,
                ft.last_published,
                ft.descriptor_count,
                sd.uptime AS first_uptime,
                sd.ipv4_address AS first_ipv4
            FROM first_times ft
            JOIN server_descriptors sd
              ON sd.fingerprint = ft.fingerprint
             AND sd.published = ft.first_published
            WHERE sd.uptime IS NOT NULL
            GROUP BY ft.fingerprint
        ),

        last_descriptor AS (
            SELECT
                ft.fingerprint,
                sd.uptime AS last_uptime,
                sd.ipv4_address AS last_ipv4
            FROM first_times ft
            JOIN server_descriptors sd
              ON sd.fingerprint = ft.fingerprint
             AND sd.published = ft.last_published
            GROUP BY ft.fingerprint
        )

        SELECT
            f.fingerprint,
            f.first_published,
            f.first_uptime,
            f.first_ipv4,
            f.last_published,
            l.last_uptime,
            l.last_ipv4,
            f.descriptor_count

        FROM first_descriptor f

        LEFT JOIN last_descriptor l
          ON l.fingerprint = f.fingerprint
    """, conn)


def load_consensus_lifetimes(conn):
    return pd.read_sql_query("""
        SELECT
            cs.fingerprint,
            MIN(cs.consensus_time) AS first_consensus,
            MAX(cs.consensus_time) AS last_consensus,
            COUNT(*) AS consensus_observations

        FROM consensus_states cs

        JOIN temp_candidates c
          ON c.fingerprint = cs.fingerprint

        GROUP BY cs.fingerprint
    """, conn)


def load_group_lifetimes(conn):
    groups = pd.read_csv(
        GROUPS_FILE
    )

    groups = groups[
        groups["population"] == "rejected"
    ].copy()

    group_fps = (
        groups["fingerprint"]
        .dropna()
        .unique()
    )

    conn.execute(
        "DROP TABLE IF EXISTS temp_group_fps"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_group_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_group_fps VALUES (?)",
        [(fp,) for fp in group_fps],
    )

    lifetime = pd.read_sql_query("""
        WITH bounds AS (
            SELECT
                sd.fingerprint,
                MIN(sd.published) AS first_published,
                MAX(sd.published) AS last_published
            FROM server_descriptors sd
            JOIN temp_group_fps t
              ON t.fingerprint = sd.fingerprint
            GROUP BY sd.fingerprint
        ),

        first_descriptor AS (
            SELECT
                b.fingerprint,
                b.first_published,
                b.last_published,
                sd.uptime AS first_uptime
            FROM bounds b
            JOIN server_descriptors sd
              ON sd.fingerprint = b.fingerprint
             AND sd.published = b.first_published
            WHERE sd.uptime IS NOT NULL
            GROUP BY b.fingerprint
        )

        SELECT
            fingerprint,
            first_published,
            first_uptime,
            last_published

        FROM first_descriptor
    """, conn)

    lifetime[
        "estimated_creation_time"
    ] = (
        lifetime["first_published"]
        - lifetime["first_uptime"]
    )

    lifetime[
        "estimated_lifetime_seconds"
    ] = (
        lifetime["last_published"]
        - lifetime["estimated_creation_time"]
    )

    lifetime[
        "estimated_lifetime_hours"
    ] = (
        lifetime[
            "estimated_lifetime_seconds"
        ] / 3600
    )

    lifetime[
        "estimated_lifetime_days"
    ] = (
        lifetime[
            "estimated_lifetime_seconds"
        ] / 86400
    )

    groups = groups.merge(
        lifetime[
            [
                "fingerprint",
                "estimated_lifetime_hours",
                "estimated_lifetime_days",
            ]
        ],
        on="fingerprint",
        how="left",
    )

    return (
        groups
        .groupby("group")
        .agg(
            group_lifetime_fingerprints=(
                "estimated_lifetime_days",
                "count",
            ),

            group_average_lifetime_hours=(
                "estimated_lifetime_hours",
                "mean",
            ),

            group_average_lifetime_days=(
                "estimated_lifetime_days",
                "mean",
            ),

            group_median_lifetime_hours=(
                "estimated_lifetime_hours",
                "median",
            ),

            group_median_lifetime_days=(
                "estimated_lifetime_days",
                "median",
            ),
        )
        .reset_index()
    )


def main():
    candidates = pd.read_csv(
        INPUT_FILE
    )

    fingerprints = sorted(
        candidates[
            "candidate_fingerprint"
        ]
        .dropna()
        .unique()
    )

    print(
        f"Unique candidate fingerprints: "
        f"{len(fingerprints):,}"
    )

    conn = sqlite3.connect(
        DB_PATH
    )

    conn.execute(
        "PRAGMA temp_store = MEMORY"
    )

    conn.execute(
        "PRAGMA cache_size = -1000000"
    )

    # --------------------------------------------------
    # Candidate descriptor lifetimes
    # --------------------------------------------------

    print(
        "Loading candidate descriptor lifetime data..."
    )

    descriptors = load_descriptor_lifetimes(
        conn,
        fingerprints,
    )

    # --------------------------------------------------
    # Candidate consensus lifetimes
    # --------------------------------------------------

    print(
        "Loading candidate consensus lifetime data..."
    )

    consensuses = load_consensus_lifetimes(
        conn
    )

    # --------------------------------------------------
    # Original rejected-group lifetimes
    # --------------------------------------------------

    print(
        "Calculating original restart-group lifetimes..."
    )

    group_lifetimes = (
        load_group_lifetimes(
            conn
        )
    )

    conn.close()

    # ==================================================
    # Candidate descriptor-derived lifetime
    # ==================================================

    descriptors[
        "estimated_creation_time"
    ] = (
        descriptors["first_published"]
        - descriptors["first_uptime"]
    )

    descriptors[
        "descriptor_observation_span_seconds"
    ] = (
        descriptors["last_published"]
        - descriptors["first_published"]
    )

    descriptors[
        "descriptor_observation_span_hours"
    ] = (
        descriptors[
            "descriptor_observation_span_seconds"
        ] / 3600
    )

    descriptors[
        "descriptor_observation_span_days"
    ] = (
        descriptors[
            "descriptor_observation_span_seconds"
        ] / 86400
    )

    descriptors[
        "estimated_total_lifetime_seconds"
    ] = (
        descriptors["last_published"]
        - descriptors["estimated_creation_time"]
    )

    descriptors[
        "estimated_total_lifetime_hours"
    ] = (
        descriptors[
            "estimated_total_lifetime_seconds"
        ] / 3600
    )

    descriptors[
        "estimated_total_lifetime_days"
    ] = (
        descriptors[
            "estimated_total_lifetime_seconds"
        ] / 86400
    )

    descriptors[
        "first_descriptor_utc"
    ] = to_utc(
        descriptors["first_published"]
    )

    descriptors[
        "last_descriptor_utc"
    ] = to_utc(
        descriptors["last_published"]
    )

    descriptors[
        "estimated_creation_utc"
    ] = to_utc(
        descriptors[
            "estimated_creation_time"
        ]
    )

    # ==================================================
    # Candidate consensus-derived lifetime
    # ==================================================

    consensuses[
        "consensus_observation_span_seconds"
    ] = (
        consensuses["last_consensus"]
        - consensuses["first_consensus"]
    )

    consensuses[
        "consensus_observation_span_hours"
    ] = (
        consensuses[
            "consensus_observation_span_seconds"
        ] / 3600
    )

    consensuses[
        "consensus_observation_span_days"
    ] = (
        consensuses[
            "consensus_observation_span_seconds"
        ] / 86400
    )

    consensuses[
        "first_consensus_utc"
    ] = to_utc(
        consensuses["first_consensus"]
    )

    consensuses[
        "last_consensus_utc"
    ] = to_utc(
        consensuses["last_consensus"]
    )

    # ==================================================
    # Merge candidate data
    # ==================================================

    result = candidates.merge(
        descriptors,
        left_on="candidate_fingerprint",
        right_on="fingerprint",
        how="left",
    )

    result = result.merge(
        consensuses,
        left_on="candidate_fingerprint",
        right_on="fingerprint",
        how="left",
        suffixes=("", "_consensus"),
    )

    # Add average/median lifetime of the
    # original rejected group.
    result = result.merge(
        group_lifetimes,
        on="group",
        how="left",
    )

    # --------------------------------------------------
    # Candidate lifetime at matching restart
    # --------------------------------------------------

    result[
        "candidate_restart_time_utc"
    ] = pd.to_datetime(
        result[
            "candidate_restart_time_utc"
        ],
        utc=True,
    )

    restart_epoch = (
        result[
            "candidate_restart_time_utc"
        ]
        .astype("int64")
        // 1_000_000_000
    )

    result[
        "lifetime_at_group_restart_seconds"
    ] = (
        restart_epoch
        - result["estimated_creation_time"]
    )

    result[
        "lifetime_at_group_restart_hours"
    ] = (
        result[
            "lifetime_at_group_restart_seconds"
        ] / 3600
    )

    result[
        "lifetime_at_group_restart_days"
    ] = (
        result[
            "lifetime_at_group_restart_seconds"
        ] / 86400
    )

    result[
        "hours_after_first_descriptor_at_restart"
    ] = (
        restart_epoch
        - result["first_published"]
    ) / 3600

    # --------------------------------------------------
    # Candidate vs group lifetime differences
    # --------------------------------------------------

    result[
        "candidate_minus_group_average_lifetime_days"
    ] = (
        result[
            "estimated_total_lifetime_days"
        ]
        - result[
            "group_average_lifetime_days"
        ]
    )

    result[
        "candidate_minus_group_median_lifetime_days"
    ] = (
        result[
            "estimated_total_lifetime_days"
        ]
        - result[
            "group_median_lifetime_days"
        ]
    )

    # ==================================================
    # Final output columns
    # ==================================================

    columns = [
        "group",

        "candidate_fingerprint",
        "candidate_restart_time_utc",

        "candidate_ipv4",
        "candidate_prefix_24",
        "candidate_prefix_in_group",

        "is_control",
        "is_rejected",

        "estimated_creation_utc",
        "lifetime_at_group_restart_hours",
        "estimated_total_lifetime_days",

        "group_average_lifetime_days",
        "group_median_lifetime_days",
    ]

    result = result[
        [
            c
            for c in columns
            if c in result.columns
        ]
    ]

    result = result.sort_values(
        [
            "group",
            "candidate_restart_time_utc",
            "candidate_fingerprint",
        ]
    )

    result.to_csv(
        OUT_FILE,
        index=False,
    )

    # ==================================================
    # Summary
    # ==================================================

    print("")
    print(
        f"Candidate/group rows: "
        f"{len(result):,}"
    )

    print(
        "Unique candidate fingerprints: "
        f"{result['candidate_fingerprint'].nunique():,}"
    )

    print(
        "Median candidate total lifetime: "
        f"{result['estimated_total_lifetime_days'].median():.2f} days"
    )

    print(
        "Median candidate lifetime "
        "at matching restart: "
        f"{result['lifetime_at_group_restart_hours'].median():.2f} h"
    )

    print(
        "Median original-group lifetime: "
        f"{result['group_median_lifetime_days'].median():.2f} days"
    )

    print(
        "Mean original-group lifetime: "
        f"{result['group_average_lifetime_days'].mean():.2f} days"
    )

    print("")
    print(
        f"Saved: {OUT_FILE}"
    )


if __name__ == "__main__":
    main()
