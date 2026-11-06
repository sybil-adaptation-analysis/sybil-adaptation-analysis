import ipaddress
import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = "../tor_2018_2026_full.sqlite"


GROUPS_FILE = Path(
    "../restart-analysis/all_restart_groups_5min.csv"
)

MISSED_FILE = Path(
    "potentially_missed_restart_relays_5min.csv"
)

OUT_DIR = Path(".")
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUT_FILE = (
    OUT_DIR
    / "potentially_missed_restart_relays_ip_crosscheck.csv"
)

MIN_GROUP_SIZE = 10


def to_prefix24(ip):
    if pd.isna(ip):
        return None

    try:
        addr = ipaddress.ip_address(
            str(ip)
        )

        if addr.version != 4:
            return None

        return str(
            ipaddress.ip_network(
                f"{addr}/24",
                strict=False,
            )
        )

    except ValueError:
        return None


def utc_to_epoch(value):
    return int(
        pd.Timestamp(value).timestamp()
    )


def load_original_groups():
    df = pd.read_csv(
        GROUPS_FILE
    )

    df = df[
        (df["population"] == "rejected")
        & (
            df["group_fingerprints"]
            > MIN_GROUP_SIZE
        )
    ].copy()

    df["descriptor_published"] = (
        df[
            "descriptor_published_utc"
        ]
        .apply(utc_to_epoch)
    )

    return df


def load_missed():
    df = pd.read_csv(
        MISSED_FILE
    )

    df["descriptor_published"] = (
        df[
            "descriptor_published_utc"
        ]
        .apply(utc_to_epoch)
    )

    return df


def load_ips(
    conn,
    observations,
):
    """
    Retrieve the IPv4 address from the descriptor
    involved in the relevant restart observation.
    """

    conn.execute(
        "DROP TABLE IF EXISTS temp_observations"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_observations (
            fingerprint TEXT,
            published INTEGER
        )
    """)

    rows = list(
        observations[
            [
                "fingerprint",
                "descriptor_published",
            ]
        ]
        .drop_duplicates()
        .itertuples(
            index=False,
            name=None,
        )
    )

    conn.executemany("""
        INSERT INTO temp_observations
        VALUES (?, ?)
    """, rows)

    return pd.read_sql_query("""
        SELECT
            o.fingerprint,
            o.published,
            sd.ipv4_address

        FROM temp_observations o

        LEFT JOIN server_descriptors sd
          ON sd.fingerprint = o.fingerprint
         AND sd.published = o.published

        GROUP BY
            o.fingerprint,
            o.published
    """, conn)


def add_ips(
    df,
    ip_data,
):
    result = df.merge(
        ip_data,

        left_on=[
            "fingerprint",
            "descriptor_published",
        ],

        right_on=[
            "fingerprint",
            "published",
        ],

        how="left",
    )

    result["ipv4_prefix_24"] = (
        result[
            "ipv4_address"
        ]
        .apply(to_prefix24)
    )

    return result


def main():
    groups = load_original_groups()
    missed = load_missed()

    print(
        "Rejected groups analysed: "
        f"{groups['group'].nunique():,}"
    )

    print(
        "Original group fingerprints: "
        f"{groups['fingerprint'].nunique():,}"
    )

    print(
        "Potentially missed fingerprints: "
        f"{missed['fingerprint'].nunique():,}"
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
    # Original rejected-group IPs
    # --------------------------------------------------

    print(
        "Loading original group IP addresses..."
    )

    group_ips = load_ips(
        conn,
        groups,
    )

    groups = add_ips(
        groups,
        group_ips,
    )

    # --------------------------------------------------
    # Potentially missed relay IPs
    # --------------------------------------------------

    print(
        "Loading candidate IP addresses..."
    )

    missed_ips = load_ips(
        conn,
        missed,
    )

    missed = add_ips(
        missed,
        missed_ips,
    )

    conn.close()

    # --------------------------------------------------
    # Build group-level /24 information
    # --------------------------------------------------

    group_prefixes = (
        groups
        .dropna(
            subset=["ipv4_prefix_24"]
        )
        .groupby("group")[
            "ipv4_prefix_24"
        ]
        .agg(
            lambda x:
            sorted(set(x))
        )
        .to_dict()
    )

    prefix_members = (
        groups
        .dropna(
            subset=["ipv4_prefix_24"]
        )
        .groupby(
            [
                "group",
                "ipv4_prefix_24",
            ]
        )["fingerprint"]
        .agg(
            lambda x:
            sorted(set(x))
        )
        .to_dict()
    )

    # Optional:
    # group -> number of original fingerprints
    group_sizes = (
        groups
        .groupby("group")[
            "fingerprint"
        ]
        .nunique()
        .to_dict()
    )

    # --------------------------------------------------
    # Cross-check candidates against group prefixes
    # --------------------------------------------------

    output = []

    for row in missed.itertuples():

        candidate_prefix = (
            row.ipv4_prefix_24
        )

        prefixes = (
            group_prefixes.get(
                row.group,
                [],
            )
        )

        prefix_match = (
            candidate_prefix is not None
            and candidate_prefix in prefixes
        )

        matching_fps = []

        if prefix_match:
            matching_fps = (
                prefix_members.get(
                    (
                        row.group,
                        candidate_prefix,
                    ),
                    [],
                )
            )

        output.append({
            "group":
                row.group,

            "original_group_fingerprints":
                group_sizes.get(
                    row.group,
                    row.original_group_fingerprints,
                ),

            "group_prefix_count":
                len(prefixes),

            "group_prefixes_24":
                ";".join(prefixes),

            "candidate_fingerprint":
                row.fingerprint,

            "candidate_restart_time_utc":
                row.candidate_restart_time_utc,

            "candidate_ipv4":
                row.ipv4_address,

            "candidate_prefix_24":
                candidate_prefix,

            "candidate_prefix_in_group":
                prefix_match,

            "matching_group_fingerprint_count":
                len(matching_fps),

            "matching_group_fingerprints":
                ";".join(matching_fps),

            "group_window_start_utc":
                row.group_window_start_utc,

            "group_window_end_utc":
                row.group_window_end_utc,

            "descriptor_published_utc":
                row.descriptor_published_utc,

            "descriptor_uptime_seconds":
                row.descriptor_uptime_seconds,

            "lifetime_before_restart_hours":
                row.lifetime_before_restart_hours,

            "is_control":
                row.is_control,

            "is_rejected":
                row.is_rejected,

            "matched_control_for_count":
                row.matched_control_for_count,

            "matched_control_for_cases":
                row.matched_control_for_cases,
        })

    result = pd.DataFrame(
        output
    )

    # Put strongest network relationships first
    result = result.sort_values(
        [
            "candidate_prefix_in_group",
            "matching_group_fingerprint_count",
            "group",
            "candidate_restart_time_utc",
        ],

        ascending=[
            False,
            False,
            True,
            True,
        ],
    )

    result.to_csv(
        OUT_FILE,
        index=False,
    )

    # --------------------------------------------------
    # Summary
    # --------------------------------------------------

    total_candidates = (
        result[
            "candidate_fingerprint"
        ].nunique()
    )

    matched_candidates = (
        result.loc[
            result[
                "candidate_prefix_in_group"
            ],
            "candidate_fingerprint",
        ]
        .nunique()
    )

    matched_rows = (
        result[
            "candidate_prefix_in_group"
        ].sum()
    )

    print("")
    print(
        "Unique candidate fingerprints: "
        f"{total_candidates:,}"
    )

    print(
        "Unique candidates sharing a /24 "
        "with their rejected restart group: "
        f"{matched_candidates:,}"
    )

    if total_candidates:
        print(
            "Percentage sharing a /24: "
            f"{matched_candidates / total_candidates * 100:.2f}%"
        )

    print(
        "Candidate/group matches sharing a /24: "
        f"{matched_rows:,}"
    )

    print("")
    print(
        f"Saved: {OUT_FILE}"
    )


if __name__ == "__main__":
    main()
