# criteria/relative_restart_groups.py

import sqlite3
from pathlib import Path

import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR


THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 40
GROUP_INTERVALS = [1, 5, 15]

OUT_DIR = Path("restart-analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_three_hour_rejected():
    with sqlite3.connect(THREE_HOUR_DB) as conn:
        df = pd.read_sql_query("""
            SELECT fingerprint
            FROM three_hour_nodes
            WHERE status = 'rejected'
        """, conn)

    return set(df["fingerprint"])


def load_first40h(conn, fps):
    conn.execute("DROP TABLE IF EXISTS temp_fps")

    conn.execute("""
        CREATE TEMP TABLE temp_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_fps VALUES (?)",
        [(fp,) for fp in fps],
    )

    return pd.read_sql_query(f"""
        WITH ranked AS (
            SELECT
                sd.fingerprint,
                sd.published,
                sd.uptime,

                ROW_NUMBER() OVER (
                    PARTITION BY sd.fingerprint
                    ORDER BY sd.published, sd.id
                ) AS rn

            FROM server_descriptors sd

            JOIN temp_fps f
              ON f.fingerprint = sd.fingerprint

            WHERE sd.uptime IS NOT NULL
        ),

        first_descriptor AS (
            SELECT
                fingerprint,
                published AS first_published,
                uptime AS first_uptime

            FROM ranked

            WHERE rn = 1
        )

        SELECT
            sd.fingerprint,
            sd.published,
            sd.uptime,
            fd.first_published,
            fd.first_uptime

        FROM first_descriptor fd

        JOIN server_descriptors sd
          ON sd.fingerprint = fd.fingerprint
         AND sd.published >= fd.first_published
         AND sd.published <=
             fd.first_published + {WINDOW_HOURS * 3600}

        WHERE sd.uptime IS NOT NULL

        ORDER BY
            sd.fingerprint,
            sd.published
    """, conn)


def extract_first_restarts(df, population):
    """
    Extract exactly ONE restart per fingerprint:
    the first detected restart.

    Estimated actual relay creation/start:
        first descriptor publication - first descriptor uptime

    Estimated restart time:
        post-restart descriptor publication - its uptime

    Relative restart age:
        restart_time - estimated_actual_start
    """

    rows = []

    for fp, group in df.groupby(
        "fingerprint",
        sort=False,
    ):
        group = (
            group
            .sort_values("published")
            .drop_duplicates(
                ["published"],
                keep="last",
            )
            .copy()
        )

        group["previous_uptime"] = (
            group["uptime"].shift()
        )

        restarts = group[
            group["uptime"]
            < group["previous_uptime"]
        ]

        if restarts.empty:
            continue

        # Only FIRST restart
        row = restarts.iloc[0]

        published = int(row["published"])
        uptime = int(row["uptime"])

        first_published = int(
            row["first_published"]
        )

        first_uptime = int(
            row["first_uptime"]
        )

        estimated_creation_time = (
            first_published
            - first_uptime
        )

        restart_time = (
            published
            - uptime
        )

        lifetime_before_first_restart_seconds = (
            restart_time
            - estimated_creation_time
        )

        rows.append({
            "population":
                population,

            "fingerprint":
                fp,

            "estimated_creation_time":
                estimated_creation_time,

            "estimated_creation_utc":
                pd.to_datetime(
                    estimated_creation_time,
                    unit="s",
                    utc=True,
                ),

            "first_restart_time":
                restart_time,

            "first_restart_time_utc":
                pd.to_datetime(
                    restart_time,
                    unit="s",
                    utc=True,
                ),

            "lifetime_before_first_restart_seconds":
                lifetime_before_first_restart_seconds,

            "lifetime_before_first_restart_minutes":
                (
                    lifetime_before_first_restart_seconds
                    / 60
                ),

            "lifetime_before_first_restart_hours":
                (
                    lifetime_before_first_restart_seconds
                    / 3600
                ),

            "first_descriptor_published_utc":
                pd.to_datetime(
                    first_published,
                    unit="s",
                    utc=True,
                ),

            "first_descriptor_uptime_seconds":
                first_uptime,

            "restart_descriptor_published_utc":
                pd.to_datetime(
                    published,
                    unit="s",
                    utc=True,
                ),

            "restart_descriptor_uptime_seconds":
                uptime,
        })

    return pd.DataFrame(rows)


def create_relative_groups(
    first_restarts,
    interval_minutes,
):
    """
    Group fingerprints according to the amount of relay
    lifetime elapsed before their FIRST restart.

    Example for 1-minute grouping:

        FP_A -> first restart after 3h 06m 10s
        FP_B -> first restart after 3h 06m 42s

    They belong to the same relative-time group.

    The group is anchored to the first/smallest lifetime
    value. All members must be within interval_minutes
    of that group's first value.

    Only groups with >=2 fingerprints are stored.
    """

    if first_restarts.empty:
        return pd.DataFrame()

    window_seconds = (
        interval_minutes * 60
    )

    d = (
        first_restarts
        .sort_values(
            "lifetime_before_first_restart_seconds"
        )
        .reset_index(drop=True)
    )

    raw_groups = []
    current = []
    group_start = None

    for _, row in d.iterrows():

        relative_time = int(
            row[
                "lifetime_before_first_restart_seconds"
            ]
        )

        if not current:
            current = [row]
            group_start = relative_time

        elif (
            relative_time
            - group_start
            <= window_seconds
        ):
            current.append(row)

        else:
            raw_groups.append(current)

            current = [row]
            group_start = relative_time

    if current:
        raw_groups.append(current)

    output = []
    group_number = 0

    for group in raw_groups:
        g = pd.DataFrame(group)

        if g["fingerprint"].nunique() < 2:
            continue

        group_number += 1

        population = (
            g["population"].iloc[0]
        )

        group_id = (
            f"{population}_{group_number}"
        )

        min_seconds = int(
            g[
                "lifetime_before_first_restart_seconds"
            ].min()
        )

        max_seconds = int(
            g[
                "lifetime_before_first_restart_seconds"
            ].max()
        )

        group_size = (
            g["fingerprint"].nunique()
        )

        for row in g.itertuples():

            output.append({
                "population":
                    row.population,

                "group":
                    group_id,

                "group_fingerprints":
                    group_size,

                "fingerprint":
                    row.fingerprint,

                "lifetime_before_first_restart_seconds":
                    int(
                        row
                        .lifetime_before_first_restart_seconds
                    ),

                "lifetime_before_first_restart_minutes":
                    float(
                        row
                        .lifetime_before_first_restart_minutes
                    ),

                "lifetime_before_first_restart_hours":
                    float(
                        row
                        .lifetime_before_first_restart_hours
                    ),

                "group_min_lifetime_hours":
                    min_seconds / 3600,

                "group_max_lifetime_hours":
                    max_seconds / 3600,

                "group_span_seconds":
                    max_seconds - min_seconds,

                "estimated_creation_utc":
                    row.estimated_creation_utc,

                "first_restart_time_utc":
                    row.first_restart_time_utc,

                "first_descriptor_published_utc":
                    row.first_descriptor_published_utc,

                "first_descriptor_uptime_seconds":
                    int(
                        row
                        .first_descriptor_uptime_seconds
                    ),

                "restart_descriptor_published_utc":
                    row.restart_descriptor_published_utc,

                "restart_descriptor_uptime_seconds":
                    int(
                        row
                        .restart_descriptor_uptime_seconds
                    ),
            })

    if not output:
        return pd.DataFrame()

    return pd.DataFrame(output)


def export_scope(
    conn,
    matching,
    rejected_fps,
    output_prefix,
):
    matching = matching[
        matching[
            "case_fingerprint"
        ].isin(
            rejected_fps
        )
    ].copy()

    rejected_fps = set(
        matching[
            "case_fingerprint"
        ]
    )

    control_fps = set(
        matching[
            "control_fingerprint"
        ]
    )

    print("")
    print("=" * 70)

    print(
        f"{output_prefix.upper()} RELATIVE "
        f"FIRST-RESTART GROUPING"
    )

    print("=" * 70)

    print(
        f"Rejected fingerprints: "
        f"{len(rejected_fps):,}"
    )

    print(
        f"Control fingerprints: "
        f"{len(control_fps):,}"
    )

    print(
        "Loading rejected descriptors..."
    )

    rejected_df = load_first40h(
        conn,
        rejected_fps,
    )

    print(
        "Loading control descriptors..."
    )

    control_df = load_first40h(
        conn,
        control_fps,
    )

    print(
        "Extracting first restarts..."
    )

    rejected = extract_first_restarts(
        rejected_df,
        "rejected",
    )

    controls = extract_first_restarts(
        control_df,
        "control",
    )

    print(
        f"Rejected fingerprints with restart: "
        f"{len(rejected):,}"
    )

    print(
        f"Control fingerprints with restart: "
        f"{len(controls):,}"
    )

    for minutes in GROUP_INTERVALS:

        # Rejected grouped only with rejected
        rejected_groups = (
            create_relative_groups(
                rejected,
                minutes,
            )
        )

        # Controls grouped only with controls
        control_groups = (
            create_relative_groups(
                controls,
                minutes,
            )
        )

        groups = pd.concat(
            [
                rejected_groups,
                control_groups,
            ],
            ignore_index=True,
        )

        output_file = (
            OUT_DIR
            / f"{output_prefix}_"
              f"relative_restart_groups_"
              f"{minutes}min.csv"
        )

        groups.to_csv(
            output_file,
            index=False,
        )

        print("")
        print(
            f"{minutes}-minute relative groups:"
        )

        if not rejected_groups.empty:
            print(
                "  rejected groups: "
                f"{rejected_groups['group'].nunique():,}"
            )

            print(
                "  rejected fingerprints: "
                f"{rejected_groups['fingerprint'].nunique():,}"
            )

            print(
                "  largest rejected group: "
                f"{rejected_groups['group_fingerprints'].max():,}"
            )

        if not control_groups.empty:
            print(
                "  control groups: "
                f"{control_groups['group'].nunique():,}"
            )

            print(
                "  control fingerprints: "
                f"{control_groups['fingerprint'].nunique():,}"
            )

            print(
                "  largest control group: "
                f"{control_groups['group_fingerprints'].max():,}"
            )

        print(
            f"  saved: {output_file}"
        )


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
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

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_sd_fp_published_uptime
        ON server_descriptors(
            fingerprint,
            published,
            uptime
        )
    """)

    conn.commit()

    # ==================================================
    # 1. 3h-publishing rejected + their controls
    # ==================================================

    export_scope(
        conn,
        matching,
        load_three_hour_rejected(),
        output_prefix="3h",
    )

    # ==================================================
    # 2. All rejected + all matched controls
    # ==================================================

    export_scope(
        conn,
        matching,
        set(
            matching[
                "case_fingerprint"
            ]
        ),
        output_prefix="all",
    )

    conn.close()


if __name__ == "__main__":
    run()
