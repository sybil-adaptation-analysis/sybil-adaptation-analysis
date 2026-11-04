import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

OUT_DIR = Path("bandwidth-results")
OUT_DIR.mkdir(parents=True, exist_ok=True)

WINDOW_HOURS = 24

DESC_METRICS = [
    ("bandwidth_avg", "Average Descriptor Bandwidth", "avg"),
    ("bandwidth_burst", "Burst Descriptor Bandwidth", "burst"),
    ("bandwidth_observed", "Observed Descriptor Bandwidth", "observed"),
]


def ensure_indexes(conn):
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_sd_fp_published
        ON server_descriptors(fingerprint, published)
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_cs_fp_time_bw
        ON consensus_states(
            fingerprint,
            consensus_time,
            bandwidth
        )
    """)

    conn.commit()


def load_three_hour_rejected():
    conn = sqlite3.connect(THREE_HOUR_DB)

    df = pd.read_sql_query("""
        SELECT fingerprint
        FROM three_hour_nodes
        WHERE status = 'rejected'
    """, conn)

    conn.close()

    return set(df["fingerprint"])


def create_relevant_fps_table(conn, fingerprints):
    conn.execute("DROP TABLE IF EXISTS temp_relevant_fps")

    conn.execute("""
        CREATE TEMP TABLE temp_relevant_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT OR IGNORE INTO temp_relevant_fps VALUES (?)",
        [(fp,) for fp in fingerprints],
    )


def create_first24_table(conn):
    conn.execute("DROP TABLE IF EXISTS temp_first24")

    conn.execute(f"""
        CREATE TEMP TABLE temp_first24 AS
        SELECT
            sd.fingerprint,
            MIN(sd.published) AS start_time,
            MIN(sd.published) + {WINDOW_HOURS * 3600} AS end_time
        FROM server_descriptors sd
        JOIN temp_relevant_fps r
          ON r.fingerprint = sd.fingerprint
        GROUP BY sd.fingerprint
    """)

    conn.execute("""
        CREATE UNIQUE INDEX temp_idx_first24_fp
        ON temp_first24(fingerprint)
    """)


def load_first24_descriptors(conn):
    return pd.read_sql_query("""
        SELECT
            d.fingerprint,
            d.published,
            d.bandwidth_avg,
            d.bandwidth_burst,
            d.bandwidth_observed,
            w.start_time
        FROM temp_first24 w
        JOIN server_descriptors d
          ON d.fingerprint = w.fingerprint
         AND d.published >= w.start_time
         AND d.published <= w.end_time
        ORDER BY d.fingerprint, d.published
    """, conn)


def load_first24_consensus(conn):
    return pd.read_sql_query("""
        SELECT
            c.fingerprint,
            c.consensus_time,
            c.bandwidth,
            w.start_time
        FROM temp_first24 w
        JOIN consensus_states c
          ON c.fingerprint = w.fingerprint
         AND c.consensus_time >= w.start_time
         AND c.consensus_time <= w.end_time
        WHERE c.bandwidth > 0
        ORDER BY c.fingerprint, c.consensus_time
    """, conn)


def build_descriptor_trajectories(df, metric):
    trajectories = {}

    for fp, group in df.groupby("fingerprint", sort=False):
        start = group["start_time"].iloc[0]

        hours = np.floor(
            (group["published"] - start) / 3600
        ).astype(int)

        s = (
            pd.Series(group[metric].values, index=hours)
            .groupby(level=0)
            .last()
            / 1000
        )

        trajectories[fp] = (
            s.reindex(range(WINDOW_HOURS + 1))
            .ffill()
        )

    return trajectories


def build_consensus_trajectories(df):
    trajectories = {}

    for fp, group in df.groupby("fingerprint", sort=False):
        start = group["start_time"].iloc[0]

        hours = np.floor(
            (group["consensus_time"] - start) / 3600
        ).astype(int)

        s = (
            pd.Series(group["bandwidth"].values, index=hours)
            .groupby(level=0)
            .median()
        )

        trajectories[fp] = s.reindex(
            range(WINDOW_HOURS + 1)
        )

    return trajectories


def rejected_trajectories(trajectories, rejected_fps):
    return [
        trajectories[fp]
        for fp in rejected_fps
        if fp in trajectories
    ]


def control_trajectories(trajectories, matching, rejected_fps):
    result = []

    grouped = (
        matching[
            matching["case_fingerprint"].isin(rejected_fps)
        ]
        .groupby("case_fingerprint")
    )

    for _, group in grouped:
        controls = group["control_fingerprint"].unique()

        series = [
            trajectories[fp]
            for fp in controls
            if fp in trajectories
        ]

        if not series:
            continue

        result.append(
            pd.concat(series, axis=1)
            .median(axis=1)
        )

    return result


def plot_summary(
    rejected,
    controls,
    title,
    ylabel,
    filename,
    step=False,
):
    plt.figure(figsize=(9, 5.5))

    for data, label, colour in [
        (rejected, "Rejected", "blue"),
        (controls, "Matched controls", "gold"),
    ]:
        if not data:
            continue

        matrix = pd.concat(data, axis=1).T

        median = matrix.median()
        q25 = matrix.quantile(0.25)
        q75 = matrix.quantile(0.75)

        if step:
            plt.step(
                median.index,
                median,
                where="post",
                color=colour,
                label=label,
            )

            plt.fill_between(
                median.index,
                q25,
                q75,
                step="post",
                color=colour,
                alpha=0.2,
            )

        else:
            plt.plot(
                median.index,
                median,
                color=colour,
                label=label,
            )

            plt.fill_between(
                median.index,
                q25,
                q75,
                color=colour,
                alpha=0.2,
            )

    plt.yscale("log")
    plt.xlim(0, WINDOW_HOURS)

    plt.xlabel("Hours since relay's first descriptor")
    plt.ylabel(ylabel)
    plt.title(title)

    plt.legend()
    plt.grid(alpha=0.25)
    plt.tight_layout()

    plt.savefig(
        OUT_DIR / filename,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()


def run_scope(conn, matching, rejected_fps, prefix, title_prefix):
    matching = matching[
        matching["case_fingerprint"].isin(rejected_fps)
    ].copy()

    rejected_fps = set(
        matching["case_fingerprint"]
    )

    control_fps = set(
        matching["control_fingerprint"]
    )

    all_fps = rejected_fps | control_fps

    print(f"\n{title_prefix}")
    print(f"Rejected: {len(rejected_fps):,}")
    print(f"Controls: {len(control_fps):,}")
    print(f"Total unique: {len(all_fps):,}")

    create_relevant_fps_table(
        conn,
        all_fps
    )

    create_first24_table(conn)

    print("Loading descriptor rows...")
    desc = load_first24_descriptors(conn)

    print(
        f"Descriptor rows: {len(desc):,}"
    )

    print("Loading consensus rows...")
    consensus = load_first24_consensus(conn)

    print(
        f"Consensus rows: {len(consensus):,}"
    )

    for metric, title, short_name in DESC_METRICS:
        print(f"Aggregating {metric}...")

        trajectories = (
            build_descriptor_trajectories(
                desc,
                metric
            )
        )

        rejected = rejected_trajectories(
            trajectories,
            rejected_fps
        )

        controls = control_trajectories(
            trajectories,
            matching,
            rejected_fps
        )

        plot_summary(
            rejected,
            controls,
            f"{title_prefix}: {title}",
            "Bandwidth (kB/s, log scale)",
            f"{prefix}_{short_name}.pdf",
            step=True,
        )

    print("Aggregating consensus bandwidth...")

    trajectories = build_consensus_trajectories(
        consensus
    )

    rejected = rejected_trajectories(
        trajectories,
        rejected_fps
    )

    controls = control_trajectories(
        trajectories,
        matching,
        rejected_fps
    )

    plot_summary(
        rejected,
        controls,
        f"{title_prefix}: Consensus Bandwidth",
        "Consensus bandwidth (KB/s, log scale)",
        f"{prefix}_consensus.pdf",
        step=False,
    )


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    conn = sqlite3.connect(DB_PATH)

    ensure_indexes(conn)

    conn.execute(
        "PRAGMA temp_store = MEMORY"
    )

    conn.execute(
        "PRAGMA cache_size = -1000000"
    )

    # --------------------------------------------------
    # 3h rejected publishers + their controls
    # --------------------------------------------------

    three_hour_rejected = (
        load_three_hour_rejected()
    )

    run_scope(
        conn,
        matching,
        three_hour_rejected,
        prefix="3h_first24",
        title_prefix="3h Publishers",
    )

    # --------------------------------------------------
    # All rejected + all matched controls
    # --------------------------------------------------

    all_rejected = set(
        matching["case_fingerprint"]
    )

    run_scope(
        conn,
        matching,
        all_rejected,
        prefix="all_first24",
        title_prefix="All Rejected Relays",
    )

    conn.close()

    print(
        f"\nSaved PDFs to: {OUT_DIR}/"
    )


if __name__ == "__main__":
    run()
