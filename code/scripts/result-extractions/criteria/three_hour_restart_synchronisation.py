import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 40
OUT_DIR = Path("restart-analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_FILE = OUT_DIR / "three_hour_restart_synchronisation.txt"
EVENTS_FILE = OUT_DIR / "three_hour_restart_events.csv"

BIN_MINUTES = [1, 5, 15, 30, 60]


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
                MIN(sd.published) AS start_time
            FROM server_descriptors sd
            JOIN temp_fps f
              ON f.fingerprint = sd.fingerprint
            GROUP BY sd.fingerprint
        )

        SELECT
            sd.fingerprint,
            sd.published,
            sd.uptime,
            fs.start_time

        FROM first_seen fs

        JOIN server_descriptors sd
          ON sd.fingerprint = fs.fingerprint
         AND sd.published >= fs.start_time
         AND sd.published <=
             fs.start_time + {WINDOW_HOURS * 3600}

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
        ].copy()

        for row in restarts.itertuples():
            # Estimated Tor process start time
            restart_time = (
                int(row.published)
                - int(row.uptime)
            )

            events.append({
                "population": population,
                "fingerprint": fp,
                "published": int(row.published),
                "uptime": int(row.uptime),
                "restart_time": restart_time,
                "restart_time_utc":
                    pd.to_datetime(
                        restart_time,
                        unit="s",
                        utc=True
                    ),
            })

    return pd.DataFrame(events)


def nearest_other_restart(events):
    """
    For every restart, calculate distance to the restart
    of the nearest DIFFERENT fingerprint.
    """
    if len(events) < 2:
        return pd.Series(dtype=float)

    events = events.sort_values(
        "restart_time"
    ).reset_index(drop=True)

    times = events["restart_time"].to_numpy()
    fps = events["fingerprint"].to_numpy()

    distances = []

    for i in range(len(events)):
        best = None

        # Search left
        j = i - 1

        while j >= 0:
            distance = times[i] - times[j]

            if (
                best is not None
                and distance >= best
            ):
                break

            if fps[j] != fps[i]:
                best = distance
                break

            j -= 1

        # Search right
        j = i + 1

        while j < len(events):
            distance = times[j] - times[i]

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

        if best is not None:
            distances.append(
                best / 60
            )

    return pd.Series(
        distances,
        dtype=float
    )


def clustering_table(events):
    rows = []

    for minutes in BIN_MINUTES:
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

        # Only actual multi-node clusters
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

        rows.append({
            "window_minutes": minutes,

            "multi_node_clusters":
                len(multi),

            "events_in_clusters":
                len(clustered_events),

            "event_percentage":
                (
                    len(clustered_events)
                    / len(d) * 100
                    if len(d)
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


def analyse(events, name):
    lines = []

    lines.append(name)
    lines.append("-" * 55)

    if events.empty:
        lines.append("No restart events.")
        return lines

    nearest = nearest_other_restart(
        events
    )

    lines.append(
        f"Restart events: "
        f"{len(events):,}"
    )

    lines.append(
        f"Fingerprints with restart: "
        f"{events['fingerprint'].nunique():,}"
    )

    lines.append("")

    lines.append(
        "Nearest restart of another fingerprint:"
    )

    lines.append(
        f"  median distance: "
        f"{nearest.median():.2f} minutes"
    )

    lines.append(
        f"  mean distance: "
        f"{nearest.mean():.2f} minutes"
    )

    for threshold in [1, 5, 15, 30, 60]:

        percentage = (
            nearest.le(threshold).mean()
            * 100
        )

        lines.append(
            f"  within {threshold:2d} min: "
            f"{percentage:.2f}%"
        )

    lines.append("")
    lines.append(
        "Fixed-window clustering:"
    )

    table = clustering_table(events)

    lines.append(
        table.to_string(
            index=False,
            formatters={
                "event_percentage":
                    lambda x:
                    f"{x:.2f}%"
            }
        )
    )

    return lines


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    three_hour = (
        load_three_hour_rejected()
    )

    matching = matching[
        matching[
            "case_fingerprint"
        ].isin(three_hour)
    ].copy()

    rejected_fps = set(
        matching["case_fingerprint"]
    )

    control_fps = set(
        matching["control_fingerprint"]
    )

    conn = sqlite3.connect(DB_PATH)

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

    print("Loading rejected descriptors...")

    rejected_df = load_first40h(
        conn,
        rejected_fps
    )

    print("Loading control descriptors...")

    control_df = load_first40h(
        conn,
        control_fps
    )

    conn.close()

    rejected_events = extract_restart_events(
        rejected_df,
        "rejected"
    )

    control_events = extract_restart_events(
        control_df,
        "control"
    )

    events = pd.concat(
        [
            rejected_events,
            control_events
        ],
        ignore_index=True
    )

    events.to_csv(
        EVENTS_FILE,
        index=False
    )

    lines = []

    lines.append(
        "RESTART SYNCHRONISATION DURING FIRST 40 HOURS"
    )

    lines.append(
        "3H-PUBLISHING REJECTED RELAYS VS THEIR CONTROLS"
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

    text = "\n".join(lines)

    print(text)

    OUT_FILE.write_text(text)

    print(
        f"\nSaved summary: {OUT_FILE}"
    )

    print(
        f"Saved restart events: {EVENTS_FILE}"
    )


if __name__ == "__main__":
    run()
