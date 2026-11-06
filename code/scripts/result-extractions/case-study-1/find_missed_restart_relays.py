import sqlite3
from pathlib import Path

import pandas as pd

#from config import DB_PATH, CONTROL_GROUPS_PATH

DB_PATH = "../tor_2018_2026_full.sqlite"
CONTROL_GROUPS_PATH = "../control_groups_2018-2026_min5.csv"
GROUPS_FILE = Path(
    "../restart-analysis/all_restart_groups_5min.csv"
)

OUT_DIR = Path(".")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_FILE = (
    OUT_DIR
    / "potentially_missed_restart_relays_5min.csv"
)

MIN_GROUP_SIZE = 10


def load_target_groups():
    df = pd.read_csv(GROUPS_FILE)

    df = df[
        (df["population"] == "rejected")
        & (df["group_fingerprints"] > MIN_GROUP_SIZE)
    ].copy()

    df["restart_time_utc"] = pd.to_datetime(
        df["restart_time_utc"],
        utc=True,
    )

    df["group_start_utc"] = pd.to_datetime(
        df["group_start_utc"],
        utc=True,
    )

    df["group_end_utc"] = pd.to_datetime(
        df["group_end_utc"],
        utc=True,
    )

    groups = []

    for group_id, g in df.groupby("group"):
        start = int(
            g["group_start_utc"]
            .iloc[0]
            .timestamp()
        )

        end = int(
            g["group_end_utc"]
            .iloc[0]
            .timestamp()
        )

        groups.append({
            "group":
                group_id,

            "original_group_fingerprints":
                g["fingerprint"].nunique(),

            "start":
                start,

            "end":
                end,

            "start_utc":
                pd.to_datetime(
                    start,
                    unit="s",
                    utc=True,
                ),

            "end_utc":
                pd.to_datetime(
                    end,
                    unit="s",
                    utc=True,
                ),

            "existing_fingerprints":
                set(g["fingerprint"]),
        })

    groups.sort(
        key=lambda x: x["start"]
    )

    return groups


def load_control_info():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    control_cases = (
        matching
        .groupby("control_fingerprint")[
            "case_fingerprint"
        ]
        .agg(
            lambda x:
            sorted(set(x))
        )
        .to_dict()
    )

    return control_cases


def load_rejected_fingerprints(conn):
    rows = conn.execute("""
        SELECT DISTINCT fingerprint
        FROM rejected_fingerprints
    """)

    return {
        row[0]
        for row in rows
    }


def matching_groups(
    restart_time,
    groups,
):
    """
    Return rejected groups whose actual observed
    restart window contains restart_time.

    A candidate restart must satisfy:

        group_start <= restart_time <= group_end
    """

    matches = []

    for group in groups:

        if restart_time < group["start"]:
            break

        if (
            group["start"]
            <= restart_time
            <= group["end"]
        ):
            matches.append(group)

    return matches


def scan_global_restarts(
    conn,
    groups,
    control_cases,
    rejected_fps,
):
    overall_start = min(
        g["start"]
        for g in groups
    )

    overall_end = max(
        g["end"]
        for g in groups
    )

    output = []

    cursor = conn.execute("""
        SELECT
            fingerprint,
            published,
            uptime

        FROM server_descriptors

        WHERE uptime IS NOT NULL

        ORDER BY
            fingerprint,
            published,
            id
    """)

    current_fp = None
    previous_uptime = None
    previous_published = None

    first_published = None
    first_uptime = None

    scanned = 0
    restart_events = 0

    for (
        fingerprint,
        published,
        uptime,
    ) in cursor:

        scanned += 1

        published = int(published)
        uptime = int(uptime)

        if fingerprint != current_fp:
            current_fp = fingerprint

            previous_uptime = None
            previous_published = None

            first_published = published
            first_uptime = uptime

        # Match behaviour of previous scripts:
        # duplicate descriptor publication timestamps
        # are not treated as separate observations.
        if (
            previous_published is not None
            and published == previous_published
        ):
            previous_uptime = uptime
            continue

        if (
            previous_uptime is not None
            and uptime < previous_uptime
        ):
            restart_events += 1

            restart_time = (
                published - uptime
            )

            if (
                overall_start
                <= restart_time
                <= overall_end
            ):
                matched_groups = matching_groups(
                    restart_time,
                    groups,
                )

                if matched_groups:

                    estimated_creation = (
                        first_published
                        - first_uptime
                    )

                    lifetime_seconds = (
                        restart_time
                        - estimated_creation
                    )

                    cases = control_cases.get(
                        fingerprint,
                        []
                    )

                    for group in matched_groups:

                        # Skip relays already belonging
                        # to the original rejected group.
                        if (
                            fingerprint
                            in group[
                                "existing_fingerprints"
                            ]
                        ):
                            continue

                        output.append({
                            "group":
                                group["group"],

                            "original_group_fingerprints":
                                group[
                                    "original_group_fingerprints"
                                ],

                            "fingerprint":
                                fingerprint,

                            "candidate_restart_time_utc":
                                pd.to_datetime(
                                    restart_time,
                                    unit="s",
                                    utc=True,
                                ),

                            "group_window_start_utc":
                                group["start_utc"],

                            "group_window_end_utc":
                                group["end_utc"],

                            "group_window_span_seconds":
                                (
                                    group["end"]
                                    - group["start"]
                                ),

                            "seconds_after_group_start":
                                (
                                    restart_time
                                    - group["start"]
                                ),

                            "seconds_before_group_end":
                                (
                                    group["end"]
                                    - restart_time
                                ),

                            "descriptor_published_utc":
                                pd.to_datetime(
                                    published,
                                    unit="s",
                                    utc=True,
                                ),

                            "descriptor_uptime_seconds":
                                uptime,

                            "previous_descriptor_uptime_seconds":
                                previous_uptime,

                            "estimated_creation_utc":
                                pd.to_datetime(
                                    estimated_creation,
                                    unit="s",
                                    utc=True,
                                ),

                            "lifetime_before_restart_seconds":
                                lifetime_seconds,

                            "lifetime_before_restart_hours":
                                lifetime_seconds / 3600,

                            "is_control":
                                bool(cases),

                            "matched_control_for_count":
                                len(cases),

                            "matched_control_for_cases":
                                ";".join(cases),

                            "is_rejected":
                                (
                                    fingerprint
                                    in rejected_fps
                                ),
                        })

        previous_uptime = uptime
        previous_published = published

        if scanned % 1_000_000 == 0:
            print(
                f"Scanned {scanned:,} descriptors..."
            )

    print(
        f"Descriptors scanned: "
        f"{scanned:,}"
    )

    print(
        f"Restart events detected: "
        f"{restart_events:,}"
    )

    return pd.DataFrame(output)


def main():
    groups = load_target_groups()

    print(
        f"Rejected groups with >"
        f"{MIN_GROUP_SIZE} fingerprints: "
        f"{len(groups):,}"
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

    control_cases = (
        load_control_info()
    )

    rejected_fps = (
        load_rejected_fingerprints(
            conn
        )
    )

    result = scan_global_restarts(
        conn,
        groups,
        control_cases,
        rejected_fps,
    )

    conn.close()

    if result.empty:
        print(
            "No potentially missed relays found."
        )

        result.to_csv(
            OUT_FILE,
            index=False,
        )

        return

    result = (
        result
        .drop_duplicates(
            [
                "group",
                "fingerprint",
                "candidate_restart_time_utc",
            ]
        )
        .sort_values(
            [
                "group",
                "candidate_restart_time_utc",
                "fingerprint",
            ]
        )
    )

    result.to_csv(
        OUT_FILE,
        index=False,
    )

    print("")
    print(
        "Potentially missed fingerprint/group "
        f"matches: {len(result):,}"
    )

    print(
        "Unique potentially missed fingerprints: "
        f"{result['fingerprint'].nunique():,}"
    )

    print(
        "Of these, matched controls: "
        f"{result.loc[
            result['is_control'],
            'fingerprint'
        ].nunique():,}"
    )

    print(
        "Of these, rejected fingerprints: "
        f"{result.loc[
            result['is_rejected'],
            'fingerprint'
        ].nunique():,}"
    )

    print(
        f"Saved: {OUT_FILE}"
    )


if __name__ == "__main__":
    main()
