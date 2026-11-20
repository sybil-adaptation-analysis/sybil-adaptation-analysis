import sqlite3
from pathlib import Path

import pandas as pd

DB_PATH = "../tor_2018_2026_full.sqlite"



CANDIDATES_FILE = (
    "../case-study-1/"
    "potentially_missed_benign_only_1min.csv"
)

GROUPS_FILE = Path("../restart-analysis/all_restart_groups_1min.csv")

OUT_FILE = (
    "candidate_group_detailed_analysis.txt"
)


# ============================================================
# Helpers
# ============================================================

def ts_to_utc(ts):
    if pd.isna(ts):
        return "N/A"

    return pd.to_datetime(
        int(ts),
        unit="s",
        utc=True,
    ).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )


def seconds_to_human(seconds):
    if pd.isna(seconds):
        return "N/A"

    seconds = float(seconds)

    days = seconds / 86400
    hours = seconds / 3600

    return (
        f"{days:.2f} days "
        f"({hours:.2f} hours)"
    )


# ============================================================
# Load candidates + groups
# ============================================================

def load_candidates():
    df = pd.read_csv(
        CANDIDATES_FILE
    )

    required = [
        "candidate_fingerprint",
        "group",
    ]

    for col in required:
        if col not in df.columns:
            raise ValueError(
                f"Missing required column "
                f"{col!r} in {CANDIDATES_FILE}"
            )

    return df


def load_rejected_groups():
    df = pd.read_csv(
        GROUPS_FILE
    )

    if "population" in df.columns:
        df = df[
            df["population"] == "rejected"
        ].copy()

    return df


# ============================================================
# DB loading
# ============================================================

def create_relevant_fp_table(
    conn,
    fingerprints,
):
    conn.execute(
        "DROP TABLE IF EXISTS temp_relevant_fps"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_relevant_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        """
        INSERT INTO temp_relevant_fps
        VALUES (?)
        """,
        [
            (fp,)
            for fp in fingerprints
        ],
    )


def load_descriptors(conn):
    return pd.read_sql_query("""
        SELECT
            sd.fingerprint,
            sd.published,
            sd.uptime,
            sd.ipv4_address

        FROM server_descriptors sd

        JOIN temp_relevant_fps r
          ON r.fingerprint = sd.fingerprint

        ORDER BY
            sd.fingerprint,
            sd.published
    """, conn)


# ============================================================
# Relay analysis
# ============================================================

def analyse_relay(
    descriptors,
    fingerprint,
):
    relay = (
        descriptors[
            descriptors["fingerprint"]
            == fingerprint
        ]
        .sort_values("published")
        .copy()
    )

    if relay.empty:
        return {
            "fingerprint":
                fingerprint,

            "first_seen":
                None,

            "last_seen":
                None,

            "lifetime_seconds":
                None,

            "descriptor_count":
                0,

            "ips":
                [],

            "restarts":
                [],
        }

    first_seen = int(
        relay["published"].min()
    )

    last_seen = int(
        relay["published"].max()
    )

    lifetime_seconds = (
        last_seen - first_seen
    )

    ips = (
        relay[
            "ipv4_address"
        ]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    # ========================================================
    # Restart detection
    #
    # A restart is inferred when uptime decreases between
    # consecutive descriptors.
    #
    # Exact estimated restart/process start:
    #
    #     descriptor published - descriptor uptime
    # ========================================================

    valid = relay[
        relay["uptime"].notna()
    ].copy()

    valid[
        "previous_uptime"
    ] = (
        valid["uptime"]
        .shift()
    )

    restart_rows = valid[
        valid["previous_uptime"].notna()
        &
        (
            valid["uptime"]
            <
            valid["previous_uptime"]
        )
    ].copy()

    restarts = []

    for row in restart_rows.itertuples():

        restart_time = (
            int(row.published)
            - int(row.uptime)
        )

        restarts.append({
            "restart_time":
                restart_time,

            "descriptor_published":
                int(row.published),

            "uptime":
                int(row.uptime),

            "previous_uptime":
                int(row.previous_uptime),

            "ipv4_address":
                row.ipv4_address,
        })

    return {
        "fingerprint":
            fingerprint,

        "first_seen":
            first_seen,

        "last_seen":
            last_seen,

        "lifetime_seconds":
            lifetime_seconds,

        "descriptor_count":
            len(relay),

        "ips":
            ips,

        "restarts":
            restarts,
    }


# ============================================================
# Text formatting
# ============================================================

def add_relay(
    lines,
    relay,
    label,
):
    lines.append(
        f"{label}"
    )

    lines.append(
        "-" * 80
    )

    lines.append(
        f"Fingerprint: "
        f"{relay['fingerprint']}"
    )

    lines.append(
        f"First seen: "
        f"{ts_to_utc(relay['first_seen'])}"
    )

    lines.append(
        f"Last seen:  "
        f"{ts_to_utc(relay['last_seen'])}"
    )

    lines.append(
        f"Observed lifetime: "
        f"{seconds_to_human(relay['lifetime_seconds'])}"
    )

    lines.append(
        f"Descriptors: "
        f"{relay['descriptor_count']:,}"
    )

    lines.append("")

    # --------------------------------------------------------
    # IPs
    # --------------------------------------------------------

    lines.append(
        "Observed IPv4 addresses:"
    )

    if relay["ips"]:
        for ip in relay["ips"]:
            lines.append(
                f"  {ip}"
            )
    else:
        lines.append(
            "  None"
        )

    lines.append("")

    # --------------------------------------------------------
    # Restarts
    # --------------------------------------------------------

    lines.append(
        f"Inferred restarts: "
        f"{len(relay['restarts']):,}"
    )

    if not relay["restarts"]:
        lines.append(
            "  None detected"
        )

    else:
        for i, restart in enumerate(
            relay["restarts"],
            start=1,
        ):

            lines.append(
                f"  Restart {i}:"
            )

            lines.append(
                f"    inferred restart time: "
                f"{ts_to_utc(restart['restart_time'])}"
            )

            lines.append(
                f"    descriptor published:  "
                f"{ts_to_utc(restart['descriptor_published'])}"
            )

            lines.append(
                f"    uptime after restart:   "
                f"{restart['uptime']:,} s"
            )

            lines.append(
                f"    previous uptime:        "
                f"{restart['previous_uptime']:,} s"
            )

            lines.append(
                f"    descriptor IPv4:        "
                f"{restart['ipv4_address']}"
            )

    lines.append("")


# ============================================================
# Main
# ============================================================

def main():

    candidates = (
        load_candidates()
    )

    groups = (
        load_rejected_groups()
    )

    candidate_fps = set(
        candidates[
            "candidate_fingerprint"
        ]
        .dropna()
        .unique()
    )

    print(
        f"Unique candidates: "
        f"{len(candidate_fps):,}"
    )

    # --------------------------------------------------------
    # Find every rejected group member associated
    # with one of these candidates
    # --------------------------------------------------------

    candidate_groups = set(
        candidates[
            "group"
        ]
        .dropna()
        .unique()
    )

    relevant_groups = groups[
        groups["group"].isin(
            candidate_groups
        )
    ]

    rejected_group_fps = set(
        relevant_groups[
            "fingerprint"
        ]
        .dropna()
        .unique()
    )

    all_fps = (
        candidate_fps
        | rejected_group_fps
    )

    print(
        f"Relevant rejected group members: "
        f"{len(rejected_group_fps):,}"
    )

    print(
        f"Total fingerprints to load: "
        f"{len(all_fps):,}"
    )

    # ========================================================
    # Load descriptors
    # ========================================================

    conn = sqlite3.connect(
        DB_PATH
    )

    conn.execute(
        "PRAGMA temp_store = MEMORY"
    )

    conn.execute(
        "PRAGMA cache_size = -1000000"
    )

    create_relevant_fp_table(
        conn,
        all_fps,
    )

    print(
        "Loading descriptors..."
    )

    descriptors = (
        load_descriptors(
            conn
        )
    )

    conn.close()

    # ========================================================
    # Cache relay analysis
    # ========================================================

    relay_cache = {}

    for fp in all_fps:
        relay_cache[fp] = (
            analyse_relay(
                descriptors,
                fp,
            )
        )

    # ========================================================
    # Generate report
    # ========================================================

    lines = []

    lines.append(
        "DETAILED ANALYSIS OF POTENTIALLY MISSED "
        "BENIGN RESTART CANDIDATES"
    )

    lines.append(
        "=" * 100
    )

    lines.append(
        f"Unique candidates: "
        f"{len(candidate_fps):,}"
    )

    lines.append("")

    lines.append(
        "Lifetime definition:"
    )

    lines.append(
        "  last observed descriptor publication "
        "- first observed descriptor publication"
    )

    lines.append("")

    lines.append(
        "Restart definition:"
    )

    lines.append(
        "  A restart is inferred when descriptor uptime "
        "drops relative to the previous descriptor."
    )

    lines.append(
        "  Inferred restart time = "
        "descriptor publication - descriptor uptime."
    )

    lines.append("")
    lines.append(
        "=" * 100
    )

    # ========================================================
    # One section per candidate/group relation
    # ========================================================

    candidate_counter = 0

    for candidate_fp in sorted(
        candidate_fps
    ):

        candidate_counter += 1

        candidate_rows = candidates[
            candidates[
                "candidate_fingerprint"
            ]
            == candidate_fp
        ]

        assigned_groups = (
            candidate_rows[
                "group"
            ]
            .dropna()
            .unique()
        )

        lines.append("")
        lines.append("")
        lines.append(
            "#" * 100
        )

        lines.append(
            f"CANDIDATE {candidate_counter}: "
            f"{candidate_fp}"
        )

        lines.append(
            "#" * 100
        )

        lines.append(
            f"Assigned rejected groups: "
            f"{', '.join(map(str, assigned_groups))}"
        )

        lines.append("")

        # ----------------------------------------------------
        # Candidate itself
        # ----------------------------------------------------

        candidate_relay = (
            relay_cache[
                candidate_fp
            ]
        )

        add_relay(
            lines,
            candidate_relay,
            "CANDIDATE RELAY",
        )

        # ----------------------------------------------------
        # Each assigned group
        # ----------------------------------------------------

        for group_id in assigned_groups:

            lines.append("")
            lines.append(
                "=" * 100
            )

            lines.append(
                f"ASSIGNED REJECTED GROUP: "
                f"{group_id}"
            )

            lines.append(
                "=" * 100
            )

            group_rows = groups[
                groups["group"]
                == group_id
            ]

            group_fps = (
                group_rows[
                    "fingerprint"
                ]
                .dropna()
                .unique()
            )

            lines.append(
                f"Rejected group members: "
                f"{len(group_fps):,}"
            )

            lines.append("")

            # ------------------------------------------------
            # Lifetime comparison summary
            # ------------------------------------------------

            lines.append(
                "LIFETIME COMPARISON"
            )

            lines.append(
                "-" * 80
            )

            lines.append(
                f"Candidate:"
            )

            lines.append(
                f"  {candidate_fp}"
            )

            lines.append(
                f"  {seconds_to_human(candidate_relay['lifetime_seconds'])}"
            )

            lines.append("")

            lines.append(
                "Rejected group members:"
            )

            for fp in group_fps:

                relay = (
                    relay_cache[
                        fp
                    ]
                )

                lines.append(
                    f"  {fp}  "
                    f"{seconds_to_human(relay['lifetime_seconds'])}"
                )

            # ------------------------------------------------
            # Group statistics
            # ------------------------------------------------

            group_lifetimes = [
                relay_cache[fp][
                    "lifetime_seconds"
                ]
                for fp in group_fps
                if relay_cache[fp][
                    "lifetime_seconds"
                ]
                is not None
            ]

            if group_lifetimes:

                series = pd.Series(
                    group_lifetimes
                )

                lines.append("")

                lines.append(
                    "Group lifetime summary:"
                )

                lines.append(
                    f"  mean:   "
                    f"{seconds_to_human(series.mean())}"
                )

                lines.append(
                    f"  median: "
                    f"{seconds_to_human(series.median())}"
                )

            lines.append("")
            lines.append("")

            # ------------------------------------------------
            # Full rejected member details
            # ------------------------------------------------

            lines.append(
                "REJECTED GROUP MEMBER DETAILS"
            )

            lines.append(
                "=" * 80
            )

            for i, fp in enumerate(
                group_fps,
                start=1,
            ):

                add_relay(
                    lines,
                    relay_cache[fp],
                    (
                        f"GROUP MEMBER {i} / "
                        f"{len(group_fps)}"
                    ),
                )

            lines.append("")
            lines.append(
                "=" * 100
            )

    # ========================================================
    # Save
    # ========================================================

    text = "\n".join(
        lines
    )

    Path(
        OUT_FILE
    ).write_text(
        text,
        encoding="utf-8",
    )

    print("")
    print(
        f"Saved detailed analysis to:"
    )

    print(
        OUT_FILE
    )


if __name__ == "__main__":
    main()
