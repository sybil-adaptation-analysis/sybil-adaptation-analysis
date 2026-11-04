# criteria/restart_synchronisation_combined.py

import sqlite3
from pathlib import Path

import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR


THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 40
SYNC_THRESHOLDS = [1, 5, 15, 30, 60]

OUT_DIR = Path("restart-analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_three_hour_rejected():
    conn = sqlite3.connect(THREE_HOUR_DB)

    df = pd.read_sql_query("""
        SELECT fingerprint
        FROM three_hour_nodes
        WHERE status = 'rejected'
    """, conn)

    conn.close()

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
        WITH first_seen AS (
            SELECT
                sd.fingerprint,
                MIN(sd.published) AS first_published
            FROM server_descriptors sd
            JOIN temp_fps f
              ON f.fingerprint = sd.fingerprint
            GROUP BY sd.fingerprint
        ),

        first_descriptor AS (
            SELECT
                fs.fingerprint,
                fs.first_published,
                MIN(sd.uptime) AS first_uptime
            FROM first_seen fs
            JOIN server_descriptors sd
              ON sd.fingerprint = fs.fingerprint
             AND sd.published = fs.first_published
            WHERE sd.uptime IS NOT NULL
            GROUP BY
                fs.fingerprint,
                fs.first_published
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


def extract_restart_events(df, population):
    events = []

    for fp, group in df.groupby(
        "fingerprint",
        sort=False
    ):
        group = (
            group
            .sort_values("published")
            .drop_duplicates(
                ["published"],
                keep="last"
            )
        )

        group["previous_uptime"] = (
            group["uptime"].shift()
        )

        restarts = group[
            group["uptime"]
            < group["previous_uptime"]
        ]

        for row in restarts.itertuples():

            restart_time = (
                int(row.published)
                - int(row.uptime)
            )

            first_descriptor_time = int(
                row.first_published
            )

            estimated_actual_start = (
                first_descriptor_time
                - int(row.first_uptime)
            )

            hours_since_first_descriptor = (
                restart_time
                - first_descriptor_time
            ) / 3600

            hours_since_actual_start = (
                restart_time
                - estimated_actual_start
            ) / 3600

            events.append({
                "population":
                    population,

                "fingerprint":
                    fp,

                "published":
                    int(row.published),

                "uptime":
                    int(row.uptime),

                "first_descriptor_time":
                    first_descriptor_time,

                "first_descriptor_uptime":
                    int(row.first_uptime),

                "estimated_actual_start":
                    estimated_actual_start,

                "restart_time":
                    restart_time,

                "restart_time_utc":
                    pd.to_datetime(
                        restart_time,
                        unit="s",
                        utc=True
                    ),

                "hours_since_first_descriptor":
                    hours_since_first_descriptor,

                "hours_since_actual_start":
                    hours_since_actual_start,
            })

    return pd.DataFrame(events)


def add_nearest_restart_distance(events):
    if events.empty:
        events = events.copy()

        events["nearest_other_minutes"] = (
            pd.Series(dtype=float)
        )

        return events

    d = (
        events
        .sort_values("restart_time")
        .reset_index(drop=True)
        .copy()
    )

    times = d[
        "restart_time"
    ].to_numpy()

    fps = d[
        "fingerprint"
    ].to_numpy()

    distances = []

    for i in range(len(d)):
        best = None

        # Search backwards
        j = i - 1

        while j >= 0:
            distance = (
                times[i]
                - times[j]
            )

            if (
                best is not None
                and distance >= best
            ):
                break

            if fps[j] != fps[i]:
                best = distance
                break

            j -= 1

        # Search forwards
        j = i + 1

        while j < len(d):
            distance = (
                times[j]
                - times[i]
            )

            if (
                best is not None
                and distance >= best
            ):
                break

            if fps[j] != fps[i]:
                if best is None:
                    best = distance
                else:
                    best = min(
                        best,
                        distance
                    )

                break

            j += 1

        if best is None:
            distances.append(
                float("nan")
            )
        else:
            distances.append(
                best / 60
            )

    d["nearest_other_minutes"] = (
        distances
    )

    return d


def clustering_table(events):
    rows = []

    for minutes in SYNC_THRESHOLDS:
        seconds = minutes * 60

        d = events.copy()

        d["bin"] = (
            d["restart_time"]
            // seconds
        )

        clusters = (
            d.groupby("bin")
            .agg(
                events=(
                    "restart_time",
                    "size"
                ),
                fingerprints=(
                    "fingerprint",
                    "nunique"
                ),
            )
        )

        multi = clusters[
            clusters["fingerprints"] >= 2
        ]

        clustered_bins = set(
            multi.index
        )

        clustered_events = d[
            d["bin"].isin(
                clustered_bins
            )
        ]

        clustered_fps = (
            clustered_events[
                "fingerprint"
            ].nunique()
        )

        total_fps = (
            events[
                "fingerprint"
            ].nunique()
        )

        rows.append({
            "window_minutes":
                minutes,

            "multi_node_clusters":
                len(multi),

            "events_in_clusters":
                len(clustered_events),

            "event_percentage":
                (
                    len(clustered_events)
                    / len(d)
                    * 100
                    if len(d)
                    else 0
                ),

            "fingerprints_in_clusters":
                clustered_fps,

            "fingerprint_percentage":
                (
                    clustered_fps
                    / total_fps
                    * 100
                    if total_fps
                    else 0
                ),

            "largest_cluster_fingerprints":
                (
                    int(
                        multi[
                            "fingerprints"
                        ].max()
                    )
                    if not multi.empty
                    else 0
                ),
        })

    return pd.DataFrame(rows)


def append_time_summary(
    lines,
    values,
    indent="  "
):
    lines.append(
        f"{indent}median: "
        f"{values.median():.2f} h"
    )

    lines.append(
        f"{indent}mean: "
        f"{values.mean():.2f} h"
    )

    lines.append(
        f"{indent}Q25: "
        f"{values.quantile(0.25):.2f} h"
    )

    lines.append(
        f"{indent}Q75: "
        f"{values.quantile(0.75):.2f} h"
    )


def analyse_bulk_restart_lifetime(events):
    lines = []

    total_events = len(events)

    total_restarting_fps = (
        events[
            "fingerprint"
        ].nunique()
    )

    lines.append("")
    lines.append(
        "Synchronised restart participation "
        "and lifetime position:"
    )

    for threshold in SYNC_THRESHOLDS:

        synced = events[
            events[
                "nearest_other_minutes"
            ] <= threshold
        ]

        event_count = len(
            synced
        )

        unique_fps = (
            synced[
                "fingerprint"
            ].nunique()
        )

        event_percentage = (
            event_count
            / total_events
            * 100
            if total_events
            else 0
        )

        fp_percentage = (
            unique_fps
            / total_restarting_fps
            * 100
            if total_restarting_fps
            else 0
        )

        lines.append("")
        lines.append(
            f"Within {threshold} min "
            f"of another fingerprint:"
        )

        lines.append(
            f"  restart events: "
            f"{event_count:,} / "
            f"{total_events:,} "
            f"({event_percentage:.2f}%)"
        )

        lines.append(
            f"  unique fingerprints: "
            f"{unique_fps:,} / "
            f"{total_restarting_fps:,} "
            f"({fp_percentage:.2f}%)"
        )

        if synced.empty:
            continue

        lines.append(
            "  Lifetime position:"
        )

        lines.append(
            "    After first observed "
            "descriptor publication:"
        )

        append_time_summary(
            lines,
            synced[
                "hours_since_first_descriptor"
            ],
            indent="      "
        )

        lines.append(
            "    After estimated "
            "actual relay start:"
        )

        append_time_summary(
            lines,
            synced[
                "hours_since_actual_start"
            ],
            indent="      "
        )

    return lines


def analyse(events, name):
    lines = []

    lines.append(name)
    lines.append("-" * 55)

    if events.empty:
        lines.append(
            "No restart events."
        )
        return lines

    events = (
        add_nearest_restart_distance(
            events
        )
    )

    total_events = len(events)

    total_fps = (
        events[
            "fingerprint"
        ].nunique()
    )

    lines.append(
        f"Restart events: "
        f"{total_events:,}"
    )

    lines.append(
        f"Fingerprints with "
        f"at least one restart: "
        f"{total_fps:,}"
    )

    # --------------------------------------------------
    # First restart per fingerprint
    # --------------------------------------------------

    first_restarts = (
        events
        .sort_values("restart_time")
        .groupby(
            "fingerprint",
            as_index=False
        )
        .first()
    )

    lines.append("")
    lines.append(
        "First restart after first observed "
        "descriptor publication:"
    )

    append_time_summary(
        lines,
        first_restarts[
            "hours_since_first_descriptor"
        ]
    )

    lines.append("")
    lines.append(
        "First restart after estimated "
        "actual relay start:"
    )

    append_time_summary(
        lines,
        first_restarts[
            "hours_since_actual_start"
        ]
    )

    # --------------------------------------------------
    # Absolute restart synchronisation
    # --------------------------------------------------

    nearest = events[
        "nearest_other_minutes"
    ].dropna()

    lines.append("")
    lines.append(
        "Nearest restart of another fingerprint "
        "in absolute time:"
    )

    lines.append(
        f"  median distance: "
        f"{nearest.median():.2f} minutes"
    )

    lines.append(
        f"  mean distance: "
        f"{nearest.mean():.2f} minutes"
    )

    for threshold in SYNC_THRESHOLDS:

        synced = events[
            events[
                "nearest_other_minutes"
            ] <= threshold
        ]

        event_count = len(
            synced
        )

        unique_fps = (
            synced[
                "fingerprint"
            ].nunique()
        )

        event_percentage = (
            event_count
            / total_events
            * 100
        )

        fp_percentage = (
            unique_fps
            / total_fps
            * 100
        )

        lines.append(
            f"  within {threshold:2d} min:"
        )

        lines.append(
            f"    restart events: "
            f"{event_count:,} "
            f"({event_percentage:.2f}%)"
        )

        lines.append(
            f"    unique fingerprints: "
            f"{unique_fps:,} / "
            f"{total_fps:,} "
            f"({fp_percentage:.2f}%)"
        )

    # --------------------------------------------------
    # When in relay lifetime does synchronisation occur?
    # --------------------------------------------------

    lines.extend(
        analyse_bulk_restart_lifetime(
            events
        )
    )

    # --------------------------------------------------
    # Fixed wall-clock clustering
    # --------------------------------------------------

    lines.append("")
    lines.append(
        "Fixed-window clustering:"
    )

    table = clustering_table(
        events
    )

    lines.append(
        table.to_string(
            index=False,
            formatters={
                "event_percentage":
                    lambda x:
                    f"{x:.2f}%",

                "fingerprint_percentage":
                    lambda x:
                    f"{x:.2f}%"
            }
        )
    )

    return lines


def run_scope(
    conn,
    matching,
    rejected_fps,
    scope_name,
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
    print(scope_name)
    print("=" * 70)

    print(
        f"Rejected fingerprints: "
        f"{len(rejected_fps):,}"
    )

    print(
        f"Matched control fingerprints: "
        f"{len(control_fps):,}"
    )

    print(
        "Loading rejected "
        "first-40h descriptors..."
    )

    rejected_df = load_first40h(
        conn,
        rejected_fps
    )

    print(
        "Loading control "
        "first-40h descriptors..."
    )

    control_df = load_first40h(
        conn,
        control_fps
    )

    print(
        "Extracting restart events..."
    )

    rejected_events = (
        extract_restart_events(
            rejected_df,
            "rejected"
        )
    )

    control_events = (
        extract_restart_events(
            control_df,
            "control"
        )
    )

    # Synchronisation is calculated separately
    # within each population.
    rejected_events = (
        add_nearest_restart_distance(
            rejected_events
        )
    )

    control_events = (
        add_nearest_restart_distance(
            control_events
        )
    )

    events = pd.concat(
        [
            rejected_events,
            control_events
        ],
        ignore_index=True
    )

    events_file = (
        OUT_DIR
        / f"{output_prefix}_restart_events.csv"
    )

    events.to_csv(
        events_file,
        index=False
    )

    lines = []

    lines.append(
        "RESTART SYNCHRONISATION "
        "DURING FIRST 40 HOURS"
    )

    lines.append(
        scope_name
    )

    lines.append("=" * 70)
    lines.append("")

    lines.extend(
        analyse(
            rejected_events,
            "REJECTED"
        )
    )

    lines.append("")
    lines.append("=" * 70)
    lines.append("")

    lines.extend(
        analyse(
            control_events,
            "MATCHED CONTROLS"
        )
    )

    text = "\n".join(
        lines
    )

    summary_file = (
        OUT_DIR
        / f"{output_prefix}_"
          f"restart_synchronisation.txt"
    )

    summary_file.write_text(
        text
    )

    print(text)

    print(
        f"\nSaved summary: "
        f"{summary_file}"
    )

    print(
        f"Saved events: "
        f"{events_file}"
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

    three_hour_rejected = (
        load_three_hour_rejected()
    )

    run_scope(
        conn,
        matching,
        three_hour_rejected,

        scope_name=(
            "3H-PUBLISHING REJECTED RELAYS "
            "VS MATCHED CONTROLS"
        ),

        output_prefix="3h",
    )

    # ==================================================
    # 2. All rejected + all matched controls
    # ==================================================

    all_rejected = set(
        matching[
            "case_fingerprint"
        ]
    )

    run_scope(
        conn,
        matching,
        all_rejected,

        scope_name=(
            "ALL REJECTED RELAYS "
            "VS MATCHED CONTROLS"
        ),

        output_prefix="all",
    )

    conn.close()

    print(
        f"\nAll results saved under "
        f"{OUT_DIR}/"
    )


if __name__ == "__main__":
    run()
