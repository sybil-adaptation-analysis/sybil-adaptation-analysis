import sqlite3
from pathlib import Path

import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 40

OUT_FILE = Path(
    "restart-analysis/three_hour_first40h_restarts.txt"
)
OUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)


def load_three_hour_rejected():
    conn = sqlite3.connect(THREE_HOUR_DB)

    df = pd.read_sql_query("""
        SELECT fingerprint
        FROM three_hour_nodes
        WHERE status = 'rejected'
    """, conn)

    conn.close()

    return set(df["fingerprint"])


def load_first40h_descriptors(conn, fps):
    conn.execute(
        "DROP TABLE IF EXISTS temp_fps"
    )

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


def restart_counts(df):
    result = {}

    for fp, group in df.groupby(
        "fingerprint",
        sort=False
    ):
        group = group.sort_values(
            "published"
        )

        previous = (
            group["uptime"]
            .shift()
        )

        restarts = (
            group["uptime"] < previous
        ).sum()

        result[fp] = int(restarts)

    return result


def control_case_counts(
    matching,
    control_counts
):
    values = []

    for _, group in matching.groupby(
        "case_fingerprint"
    ):
        counts = [
            control_counts[fp]
            for fp in
            group["control_fingerprint"].unique()
            if fp in control_counts
        ]

        if counts:
            values.append(
                pd.Series(counts).median()
            )

    return pd.Series(
        values,
        dtype=float
    )


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    three_hour_rejected = (
        load_three_hour_rejected()
    )

    matching = matching[
        matching["case_fingerprint"].isin(
            three_hour_rejected
        )
    ].copy()

    rejected_fps = set(
        matching["case_fingerprint"]
    )

    control_fps = set(
        matching["control_fingerprint"]
    )

    print(
        f"3h rejected relays: "
        f"{len(rejected_fps):,}"
    )

    print(
        f"Matched controls: "
        f"{len(control_fps):,}"
    )

    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        idx_sd_fp_published
        ON server_descriptors(
            fingerprint,
            published
        )
    """)

    conn.commit()

    print(
        "Loading 3h rejected first 40h..."
    )

    rejected_df = (
        load_first40h_descriptors(
            conn,
            rejected_fps
        )
    )

    print(
        "Loading matched controls "
        "first 40h..."
    )

    control_df = (
        load_first40h_descriptors(
            conn,
            control_fps
        )
    )

    conn.close()

    rejected_counts = restart_counts(
        rejected_df
    )

    control_counts = restart_counts(
        control_df
    )

    rejected = pd.Series(
        [
            rejected_counts[fp]
            for fp in rejected_fps
            if fp in rejected_counts
        ],
        dtype=float,
    )

    controls = control_case_counts(
        matching,
        control_counts
    )

    lines = []

    lines.append(
        "RESTARTS DURING FIRST 40 HOURS"
    )
    lines.append(
        "3H-PUBLISHING REJECTED RELAYS "
        "VS MATCHED CONTROLS"
    )
    lines.append("=" * 55)

    for name, values in [
        (
            "3h rejected",
            rejected
        ),
        (
            "Matched controls",
            controls
        ),
    ]:

        lines.append("")
        lines.append(name)
        lines.append("-" * 30)

        lines.append(
            f"Relays/cases: "
            f"{len(values):,}"
        )

        lines.append(
            f"At least one restart: "
            f"{(values > 0).sum():,} "
            f"("
            f"{(values > 0).mean() * 100:.2f}%"
            f")"
        )

        lines.append(
            f"Mean restart count: "
            f"{values.mean():.3f}"
        )

        lines.append(
            f"Median restart count: "
            f"{values.median():.3f}"
        )

        lines.append(
            f"Maximum restart count: "
            f"{values.max():.0f}"
        )

        dist = (
            values
            .value_counts()
            .sort_index()
        )

        lines.append("")
        lines.append(
            "Restart count distribution:"
        )

        lines.append(
            "restarts | count | percentage"
        )

        for restart, count in dist.items():
            lines.append(
                f"{restart:8.1f} | "
                f"{count:5,} | "
                f"{count / len(values) * 100:6.2f}%"
            )

    text = "\n".join(lines)

    print(text)

    OUT_FILE.write_text(text)

    print(
        f"\nSaved to: {OUT_FILE}"
    )


if __name__ == "__main__":
    run()
