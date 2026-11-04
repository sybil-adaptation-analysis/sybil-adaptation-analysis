import sqlite3
from pathlib import Path

import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR


THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 40
SYNC_THRESHOLDS = [1, 5, 15, 30, 60]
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


def extract_restart_events(df, population):
    events = []

    for fp, group in df.groupby("fingerprint", sort=False):
        group = (
            group
            .sort_values("published")
            .drop_duplicates(["published"], keep="last")
            .copy()
        )

        group["previous_uptime"] = group["uptime"].shift()

        restarts = group[
            group["uptime"] < group["previous_uptime"]
        ]

        for row in restarts.itertuples():
            published = int(row.published)
            uptime = int(row.uptime)

            # Actual new Tor-process start inferred from
            # the post-restart descriptor.
            restart_time = published - uptime

            first_published = int(row.first_published)
            first_uptime = int(row.first_uptime)

            # Estimated original process start.
            estimated_actual_start = (
                first_published - first_uptime
            )

            events.append({
                "population": population,
                "fingerprint": fp,

                "published": published,
                "published_utc": pd.to_datetime(
                    published,
                    unit="s",
                    utc=True,
                ),

                "uptime": uptime,

                "first_descriptor_time":
                    first_published,

                "first_descriptor_uptime":
                    first_uptime,

                "estimated_actual_start":
                    estimated_actual_start,

                "restart_time":
                    restart_time,

                "restart_time_utc":
                    pd.to_datetime(
                        restart_time,
                        unit="s",
                        utc=True,
                    ),

                "hours_since_first_descriptor":
                    (
                        restart_time
                        - first_published
                    ) / 3600,

                "hours_since_actual_start":
                    (
                        restart_time
                        - estimated_actual_start
                    ) / 3600,
            })

    return pd.DataFrame(events)


def add_nearest_restart_distance(events):
    if events.empty:
        events = events.copy()
        events["nearest_other_minutes"] = pd.Series(
            dtype=float
        )
        return events

    d = (
        events
        .sort_values("restart_time")
        .reset_index(drop=True)
        .copy()
    )

    times = d["restart_time"].to_numpy()
    fps = d["fingerprint"].to_numpy()

    distances = []

    for i in range(len(d)):
        best = None

        j = i - 1
        while j >= 0:
            distance = times[i] - times[j]

            if best is not None and distance >= best:
                break

            if fps[j] != fps[i]:
                best = distance
                break

            j -= 1

        j = i + 1
        while j < len(d):
            distance = times[j] - times[i]

            if best is not None and distance >= best:
                break

            if fps[j] != fps[i]:
                best = (
                    distance
                    if best is None
                    else min(best, distance)
                )
                break

            j += 1

        distances.append(
            best / 60
            if best is not None
            else float("nan")
        )

    d["nearest_other_minutes"] = distances
    return d


def create_restart_groups(events, interval_minutes):
    """
    Create actual restart batches.

    A batch starts with the first restart event.
    Every event in that batch must occur no more than
    interval_minutes after the FIRST event in the batch.

    This prevents chaining such as:
        12:00
        12:04
        12:08
    from becoming one 5-minute group.

    Only groups containing >=2 distinct fingerprints
    are returned.
    """

    if events.empty:
        return pd.DataFrame()

    window = interval_minutes * 60
    d = events.sort_values("restart_time").reset_index(drop=True)

    raw_groups = []
    current = []
    group_start = None

    for _, row in d.iterrows():
        t = int(row["restart_time"])

        if not current:
            current = [row]
            group_start = t

        elif t - group_start <= window:
            current.append(row)

        else:
            raw_groups.append(current)
            current = [row]
            group_start = t

    if current:
        raw_groups.append(current)

    output = []
    group_number = 0

    for group in raw_groups:
        g = pd.DataFrame(group)

        if g["fingerprint"].nunique() < 2:
            continue

        group_number += 1

        # One row per fingerprint inside a batch.
        # If a fingerprint somehow has two restart events inside
        # the same short batch, keep its earliest event.
        g = (
            g.sort_values("restart_time")
            .drop_duplicates(
                "fingerprint",
                keep="first"
            )
        )

        start = int(g["restart_time"].min())
        end = int(g["restart_time"].max())
        group_size = g["fingerprint"].nunique()

        for row in g.itertuples():
            lifetime = float(
                row.hours_since_actual_start
            )

            output.append({
                "population":
                    row.population,

                "group":
                    group_number,

                "group_fingerprints":
                    group_size,

                "fingerprint":
                    row.fingerprint,

                "restart_time_utc":
                    row.restart_time_utc,

                "group_start_utc":
                    pd.to_datetime(
                        start,
                        unit="s",
                        utc=True,
                    ),

                "group_end_utc":
                    pd.to_datetime(
                        end,
                        unit="s",
                        utc=True,
                    ),

                "group_span_seconds":
                    end - start,

                # Best estimate of actual lifetime
                # before this restart.
                "lifetime_before_restart_hours":
                    lifetime,

                # Useful comparison with previous analysis.
                "hours_after_first_descriptor":
                    float(
                        row.hours_since_first_descriptor
                    ),

                # Makes things such as "many restart
                # around hour 8" easy to inspect.
                "lifetime_hour":
                    int(lifetime),

                "descriptor_published_utc":
                    row.published_utc,

                "descriptor_uptime_seconds":
                    int(row.uptime),
            })

    if not output:
        return pd.DataFrame()

    return pd.DataFrame(output)


def export_restart_groups(
    rejected_events,
    control_events,
    output_prefix,
):
    for minutes in GROUP_INTERVALS:

        # IMPORTANT:
        # Rejected are grouped ONLY with rejected.
        rejected_groups = create_restart_groups(
            rejected_events,
            minutes,
        )

        # Controls are grouped ONLY with controls.
        control_groups = create_restart_groups(
            control_events,
            minutes,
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
            / f"{output_prefix}_restart_groups_"
              f"{minutes}min.csv"
        )

        groups.to_csv(
            output_file,
            index=False,
        )

        print(
            f"Saved restart groups: {output_file}"
        )


def append_time_summary(lines, values, indent="  "):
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
    total_fps = events["fingerprint"].nunique()

    lines.append("")
    lines.append(
        "Synchronised restart participation "
        "and lifetime position:"
    )

    for threshold in SYNC_THRESHOLDS:
        synced = events[
            events["nearest_other_minutes"]
            <= threshold
        ]

        event_count = len(synced)
        unique_fps = (
            synced["fingerprint"].nunique()
        )

        event_pct = (
            event_count / total_events * 100
            if total_events else 0
        )

        fp_pct = (
            unique_fps / total_fps * 100
            if total_fps else 0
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
            f"({event_pct:.2f}%)"
        )

        lines.append(
            f"  unique fingerprints: "
            f"{unique_fps:,} / "
            f"{total_fps:,} "
            f"({fp_pct:.2f}%)"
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
            indent="      ",
        )

        lines.append(
            "    After estimated actual relay start:"
        )

        append_time_summary(
            lines,
            synced[
                "hours_since_actual_start"
            ],
            indent="      ",
        )

    return lines


def analyse_restart_groups(events):
    lines = []

    lines.append("")
    lines.append("Actual restart batches:")

    for minutes in GROUP_INTERVALS:
        groups = create_restart_groups(
            events,
            minutes,
        )

        if groups.empty:
            lines.append(
                f"  {minutes} min: no multi-node groups"
            )
            continue

        group_count = groups["group"].nunique()
        fingerprints = (
            groups["fingerprint"].nunique()
        )
        total_fps = (
            events["fingerprint"].nunique()
        )

        largest = (
            groups.groupby("group")[
                "fingerprint"
            ]
            .nunique()
            .max()
        )

        lines.append(
            f"  {minutes} min:"
        )

        lines.append(
            f"    groups: "
            f"{group_count:,}"
        )

        lines.append(
            f"    participating fingerprints: "
            f"{fingerprints:,} / "
            f"{total_fps:,} "
            f"({fingerprints / total_fps * 100:.2f}%)"
        )

        lines.append(
            f"    largest group: "
            f"{largest:,} fingerprints"
        )

    return lines


def analyse(events, name):
    lines = []

    lines.append(name)
    lines.append("-" * 55)

    if events.empty:
        lines.append("No restart events.")
        return lines

    events = add_nearest_restart_distance(
        events
    )

    total_events = len(events)
    total_fps = (
        events["fingerprint"].nunique()
    )

    lines.append(
        f"Restart events: {total_events:,}"
    )

    lines.append(
        f"Fingerprints with at least one restart: "
        f"{total_fps:,}"
    )

    first_restarts = (
        events
        .sort_values("restart_time")
        .groupby(
            "fingerprint",
            as_index=False,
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
        ],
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
        ],
    )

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
            events["nearest_other_minutes"]
            <= threshold
        ]

        event_count = len(synced)
        unique_fps = (
            synced["fingerprint"].nunique()
        )

        lines.append(
            f"  within {threshold:2d} min:"
        )

        lines.append(
            f"    restart events: "
            f"{event_count:,} "
            f"({event_count / total_events * 100:.2f}%)"
        )

        lines.append(
            f"    unique fingerprints: "
            f"{unique_fps:,} / "
            f"{total_fps:,} "
            f"({unique_fps / total_fps * 100:.2f}%)"
        )

    lines.extend(
        analyse_bulk_restart_lifetime(
            events
        )
    )

    lines.extend(
        analyse_restart_groups(
            events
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
        matching["case_fingerprint"].isin(
            rejected_fps
        )
    ].copy()

    rejected_fps = set(
        matching["case_fingerprint"]
    )

    control_fps = set(
        matching["control_fingerprint"]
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
        "Loading rejected first-40h descriptors..."
    )

    rejected_df = load_first40h(
        conn,
        rejected_fps,
    )

    print(
        "Loading control first-40h descriptors..."
    )

    control_df = load_first40h(
        conn,
        control_fps,
    )

    print("Extracting restart events...")

    rejected_events = extract_restart_events(
        rejected_df,
        "rejected",
    )

    control_events = extract_restart_events(
        control_df,
        "control",
    )

    # Synchronisation is intentionally calculated
    # independently inside each population.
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
            control_events,
        ],
        ignore_index=True,
    )

    events.to_csv(
        OUT_DIR
        / f"{output_prefix}_restart_events.csv",
        index=False,
    )

    # --------------------------------------------------
    # Actual fingerprint restart batches
    # --------------------------------------------------

    export_restart_groups(
        rejected_events,
        control_events,
        output_prefix,
    )

    # --------------------------------------------------
    # Text summary
    # --------------------------------------------------

    lines = [
        "RESTART SYNCHRONISATION DURING FIRST 40 HOURS",
        scope_name,
        "=" * 70,
        "",
    ]

    lines.extend(
        analyse(
            rejected_events,
            "REJECTED",
        )
    )

    lines.extend([
        "",
        "=" * 70,
        "",
    ])

    lines.extend(
        analyse(
            control_events,
            "MATCHED CONTROLS",
        )
    )

    text = "\n".join(lines)

    summary_file = (
        OUT_DIR
        / f"{output_prefix}_"
          f"restart_synchronisation.txt"
    )

    summary_file.write_text(text)

    print(text)
    print(f"\nSaved summary: {summary_file}")


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    conn = sqlite3.connect(DB_PATH)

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

    run_scope(
        conn,
        matching,
        load_three_hour_rejected(),

        scope_name=(
            "3H-PUBLISHING REJECTED RELAYS "
            "VS MATCHED CONTROLS"
        ),

        output_prefix="3h",
    )

    # ==================================================
    # 2. All rejected + all matched controls
    # ==================================================

    run_scope(
        conn,
        matching,
        set(matching["case_fingerprint"]),

        scope_name=(
            "ALL REJECTED RELAYS "
            "VS MATCHED CONTROLS"
        ),

        output_prefix="all",
    )

    conn.close()


if __name__ == "__main__":
    run()
