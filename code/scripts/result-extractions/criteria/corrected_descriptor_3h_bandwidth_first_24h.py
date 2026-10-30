import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR, PLOTS_DIR


THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

WINDOW_HOURS = 24

DESC_METRICS = [
    (
        "bandwidth_avg",
        "Average Descriptor Bandwidth",
        "three_hour_first24_avg.pdf",
    ),
    (
        "bandwidth_burst",
        "Burst Descriptor Bandwidth",
        "three_hour_first24_burst.pdf",
    ),
    (
        "bandwidth_observed",
        "Observed Descriptor Bandwidth",
        "three_hour_first24_observed.pdf",
    ),
]


def ensure_indexes(conn):
    print("Checking indexes...")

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
    conn.execute("""
        DROP TABLE IF EXISTS temp_relevant_fps
    """)

    conn.execute("""
        CREATE TEMP TABLE temp_relevant_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        """
        INSERT OR IGNORE INTO temp_relevant_fps
        VALUES (?)
        """,
        [(fp,) for fp in fingerprints],
    )


def create_first24_table(conn):
    print("Finding first descriptor of each relay...")

    conn.execute("""
        DROP TABLE IF EXISTS temp_first24
    """)

    conn.execute(f"""
        CREATE TEMP TABLE temp_first24 AS

        SELECT
            sd.fingerprint,
            MIN(sd.published) AS start_time,
            MIN(sd.published)
                + {WINDOW_HOURS * 3600} AS end_time

        FROM server_descriptors sd

        JOIN temp_relevant_fps r
          ON r.fingerprint = sd.fingerprint

        GROUP BY sd.fingerprint
    """)

    conn.execute("""
        CREATE UNIQUE INDEX temp_idx_first24_fp
        ON temp_first24(fingerprint)
    """)


def load_anchors(conn):
    return pd.read_sql_query("""
        SELECT
            fingerprint,
            start_time,
            end_time
        FROM temp_first24
    """, conn)


def load_first24_descriptors(conn):
    print("Loading first 24h descriptor bandwidth...")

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

        ORDER BY
            d.fingerprint,
            d.published
    """, conn)


def load_first24_consensus(conn):
    print("Loading first 24h consensus bandwidth...")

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

        ORDER BY
            c.fingerprint,
            c.consensus_time
    """, conn)


def build_descriptor_trajectories(df, metric):
    """
    Returns:
        fingerprint -> Series indexed 0..24

    Descriptor values are forward-filled because a descriptor's
    advertised value remains valid until the next descriptor.
    """

    trajectories = {}

    if df.empty:
        return trajectories

    for fp, group in df.groupby(
        "fingerprint",
        sort=False
    ):
        start = group["start_time"].iloc[0]

        hours = np.floor(
            (group["published"] - start) / 3600
        ).astype(int)

        s = (
            pd.Series(
                group[metric].values,
                index=hours
            )
            .groupby(level=0)
            .last()
        )

        # Descriptor bandwidth is bytes/s.
        s = s / 1000

        trajectories[fp] = (
            s.reindex(range(WINDOW_HOURS + 1))
            .ffill()
        )

    return trajectories


def build_consensus_trajectories(df):
    trajectories = {}

    if df.empty:
        return trajectories

    for fp, group in df.groupby(
        "fingerprint",
        sort=False
    ):
        start = group["start_time"].iloc[0]

        hours = np.floor(
            (
                group["consensus_time"]
                - start
            ) / 3600
        ).astype(int)

        s = (
            pd.Series(
                group["bandwidth"].values,
                index=hours
            )
            .groupby(level=0)
            .median()
        )

        trajectories[fp] = s.reindex(
            range(WINDOW_HOURS + 1)
        )

    return trajectories


def rejected_trajectories(
    trajectories,
    rejected_fps
):
    return [
        trajectories[fp]
        for fp in rejected_fps
        if fp in trajectories
    ]


def control_trajectories(
    trajectories,
    matching,
    rejected_fps
):
    """
    Each rejected case gets one control trajectory.

    If a rejected relay has several matched controls,
    take the median of those controls first.

    This prevents rejected cases with more controls from
    receiving more weight in the final population aggregate.
    """

    result = []

    grouped = (
        matching[
            matching["case_fingerprint"].isin(
                rejected_fps
            )
        ]
        .groupby("case_fingerprint")
    )

    for _, group in grouped:
        controls = group[
            "control_fingerprint"
        ].unique()

        series = [
            trajectories[fp]
            for fp in controls
            if fp in trajectories
        ]

        if not series:
            continue

        control_matrix = pd.concat(
            series,
            axis=1
        )

        result.append(
            control_matrix.median(axis=1)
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
        (
            rejected,
            "Rejected (~3h publishers)",
            "blue",
        ),
        (
            controls,
            "Matched controls",
            "gold",
        ),
    ]:

        if not data:
            continue

        matrix = pd.concat(
            data,
            axis=1
        ).T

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

    plt.xlabel(
        "Hours since relay's first descriptor"
    )

    plt.ylabel(ylabel)
    plt.title(title)

    plt.legend()
    plt.grid(alpha=0.25)

    plt.tight_layout()

    plt.savefig(
        PLOTS_DIR / filename,
        format="pdf",
        bbox_inches="tight",
    )

    plt.close()


def run():
    # --------------------------------------------------
    # Get 3h rejected relays
    # --------------------------------------------------

    three_hour_rejected = (
        load_three_hour_rejected()
    )

    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    # Only mappings belonging to 3h rejected cases.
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

    all_fps = (
        rejected_fps
        | control_fps
    )

    print(
        f"3h rejected relays: "
        f"{len(rejected_fps):,}"
    )

    print(
        f"Matched control relays: "
        f"{len(control_fps):,}"
    )

    print(
        f"Total unique relays: "
        f"{len(all_fps):,}"
    )

    # --------------------------------------------------
    # Database setup
    # --------------------------------------------------

    conn = sqlite3.connect(DB_PATH)

    ensure_indexes(conn)

    # Faster large sequential reads.
    conn.execute(
        "PRAGMA temp_store = MEMORY"
    )

    conn.execute(
        "PRAGMA cache_size = -1000000"
    )

    create_relevant_fps_table(
        conn,
        all_fps
    )

    create_first24_table(conn)

    anchors = load_anchors(conn)

    print(
        f"Relays with descriptor anchor: "
        f"{len(anchors):,}"
    )

    # --------------------------------------------------
    # Bulk reads
    # --------------------------------------------------

    desc = load_first24_descriptors(
        conn
    )

    print(
        f"Descriptor rows loaded: "
        f"{len(desc):,}"
    )

    consensus = load_first24_consensus(
        conn
    )

    print(
        f"Consensus rows loaded: "
        f"{len(consensus):,}"
    )

    conn.close()

    # --------------------------------------------------
    # Descriptor bandwidth plots
    # --------------------------------------------------

    for metric, title, filename in DESC_METRICS:

        print(
            f"Aggregating {metric}..."
        )

        trajectories = (
            build_descriptor_trajectories(
                desc,
                metric
            )
        )

        rejected = (
            rejected_trajectories(
                trajectories,
                rejected_fps
            )
        )

        controls = (
            control_trajectories(
                trajectories,
                matching,
                rejected_fps
            )
        )

        print(
            f"  rejected trajectories: "
            f"{len(rejected):,}"
        )

        print(
            f"  matched case-control "
            f"trajectories: "
            f"{len(controls):,}"
        )

        plot_summary(
            rejected,
            controls,
            title,
            "Bandwidth (kB/s, log scale)",
            filename,
            step=True,
        )

    # --------------------------------------------------
    # Consensus bandwidth
    # --------------------------------------------------

    print(
        "Aggregating consensus bandwidth..."
    )

    trajectories = (
        build_consensus_trajectories(
            consensus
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

    print(
        f"  rejected trajectories: "
        f"{len(rejected):,}"
    )

    print(
        f"  matched case-control trajectories: "
        f"{len(controls):,}"
    )

    plot_summary(
        rejected,
        controls,
        "Consensus Bandwidth",
        "Consensus bandwidth (KB/s, log scale)",
        "three_hour_first24_consensus.pdf",
        step=False,
    )

    print("Done.")


if __name__ == "__main__":
    run()
