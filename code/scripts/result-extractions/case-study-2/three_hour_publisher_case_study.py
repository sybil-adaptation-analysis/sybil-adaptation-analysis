import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("../tor_2018_2026_full.sqlite")

CONTROL_GROUPS_PATH = Path("../control_groups_2018-2026_min5.csv")

THREE_HOUR_DB = "../results/three_hour_nodes.sqlite"

OUT_DIR = Path(".")

OUT_FILE = OUT_DIR / "three_hour_publisher_case_study.txt"
RELAY_FILE = OUT_DIR / "three_hour_publisher_relays.csv"

SHORT_LIVED_HOURS = 24


def load_populations():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(
        matching["case_fingerprint"].dropna().unique()
    )

    controls = set(
        matching["control_fingerprint"].dropna().unique()
    )

    return rejected, controls


def load_three_hour_publishers():
    with sqlite3.connect(THREE_HOUR_DB) as conn:
        df = pd.read_sql_query("""
            SELECT DISTINCT fingerprint
            FROM three_hour_nodes
        """, conn)

    return set(df["fingerprint"])


def create_relevant_table(conn, fingerprints):
    conn.execute("DROP TABLE IF EXISTS temp_relevant_fps")

    conn.execute("""
        CREATE TEMP TABLE temp_relevant_fps (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_relevant_fps VALUES (?)",
        [(fp,) for fp in fingerprints],
    )


def load_descriptor_lifetimes(conn):
    """
    Estimated actual creation:
        first descriptor publication - first descriptor uptime

    Estimated lifetime:
        last observed descriptor publication - estimated creation
    """

    return pd.read_sql_query("""
        WITH bounds AS (
            SELECT
                sd.fingerprint,
                MIN(sd.published) AS first_published,
                MAX(sd.published) AS last_published,
                COUNT(*) AS descriptor_count

            FROM server_descriptors sd

            JOIN temp_relevant_fps r
              ON r.fingerprint = sd.fingerprint

            WHERE sd.uptime IS NOT NULL

            GROUP BY sd.fingerprint
        ),

        first_descriptor AS (
            SELECT
                b.fingerprint,
                b.first_published,
                b.last_published,
                b.descriptor_count,
                sd.uptime AS first_uptime

            FROM bounds b

            JOIN server_descriptors sd
              ON sd.fingerprint = b.fingerprint
             AND sd.published = b.first_published

            WHERE sd.uptime IS NOT NULL

            GROUP BY b.fingerprint
        )

        SELECT
            fingerprint,
            first_published,
            first_uptime,
            last_published,
            descriptor_count,

            first_published - first_uptime
                AS estimated_creation_time,

            last_published
                - (first_published - first_uptime)
                AS estimated_lifetime_seconds

        FROM first_descriptor
    """, conn)


def load_consensus_data(conn):
    """
    Also calculate consensus-observed lifetime and
    counts for each Guard/Exit role.
    """

    return pd.read_sql_query("""
        SELECT
            cs.fingerprint,

            MIN(cs.consensus_time)
                AS first_consensus,

            MAX(cs.consensus_time)
                AS last_consensus,

            COUNT(*)
                AS consensus_count,

            SUM(
                CASE
                    WHEN flag_guard = 0
                     AND flag_exit = 0
                    THEN 1 ELSE 0
                END
            ) AS middle_count,

            SUM(
                CASE
                    WHEN flag_guard = 1
                     AND flag_exit = 0
                    THEN 1 ELSE 0
                END
            ) AS guard_count,

            SUM(
                CASE
                    WHEN flag_guard = 0
                     AND flag_exit = 1
                    THEN 1 ELSE 0
                END
            ) AS exit_count,

            SUM(
                CASE
                    WHEN flag_guard = 1
                     AND flag_exit = 1
                    THEN 1 ELSE 0
                END
            ) AS guard_exit_count

        FROM consensus_states cs

        JOIN temp_relevant_fps r
          ON r.fingerprint = cs.fingerprint

        GROUP BY cs.fingerprint
    """, conn)


def dominant_role(row):
    roles = {
        "Middle": row["middle_count"],
        "Guard": row["guard_count"],
        "Exit": row["exit_count"],
        "Guard+Exit": row["guard_exit_count"],
    }

    roles = {
        k: 0 if pd.isna(v) else v
        for k, v in roles.items()
    }

    if sum(roles.values()) == 0:
        return "Unknown"

    return max(
        roles,
        key=roles.get,
    )


def build_dataset(
    descriptors,
    consensus,
    rejected,
    controls,
    three_hour,
):
    df = descriptors.merge(
        consensus,
        on="fingerprint",
        how="left",
    )

    df["is_three_hour"] = (
        df["fingerprint"].isin(three_hour)
    )

    def population(fp):
        if fp in rejected:
            return "rejected"

        if fp in controls:
            return "control"

        return "other"

    df["population"] = (
        df["fingerprint"].map(population)
    )

    df["estimated_lifetime_hours"] = (
        df["estimated_lifetime_seconds"]
        / 3600
    )

    df["estimated_lifetime_days"] = (
        df["estimated_lifetime_seconds"]
        / 86400
    )

    df["short_lived"] = (
        df["estimated_lifetime_hours"]
        <= SHORT_LIVED_HOURS
    )

    df["consensus_lifetime_hours"] = (
        df["last_consensus"]
        - df["first_consensus"]
    ) / 3600

    df["consensus_lifetime_days"] = (
        df["consensus_lifetime_hours"]
        / 24
    )

    df["dominant_role"] = (
        df.apply(
            dominant_role,
            axis=1,
        )
    )

    return df


def pct(n, total):
    if not total:
        return 0

    return n / total * 100


def add_population_summary(
    lines,
    df,
    name,
):
    lines.append(name)
    lines.append("-" * 60)

    total = len(df)

    publishers = df[
        df["is_three_hour"]
    ]

    non_publishers = df[
        ~df["is_three_hour"]
    ]

    short = df[
        df["short_lived"]
    ]

    short_3h = publishers[
        publishers["short_lived"]
    ]

    short_non3h = non_publishers[
        non_publishers["short_lived"]
    ]

    lines.append(
        f"Relays: {total:,}"
    )

    lines.append(
        f"3h publishers: "
        f"{len(publishers):,} "
        f"({pct(len(publishers), total):.2f}%)"
    )

    lines.append("")

    lines.append(
        "Estimated lifetime of ALL relays:"
    )

    lines.append(
        f"  mean: "
        f"{df['estimated_lifetime_days'].mean():.2f} days"
    )

    lines.append(
        f"  median: "
        f"{df['estimated_lifetime_days'].median():.2f} days"
    )

    lines.append("")

    lines.append(
        "Estimated lifetime of 3h publishers:"
    )

    lines.append(
        f"  mean: "
        f"{publishers['estimated_lifetime_days'].mean():.2f} days"
    )

    lines.append(
        f"  median: "
        f"{publishers['estimated_lifetime_days'].median():.2f} days"
    )

    lines.append("")

    lines.append(
        "Estimated lifetime of non-3h publishers:"
    )

    lines.append(
        f"  mean: "
        f"{non_publishers['estimated_lifetime_days'].mean():.2f} days"
    )

    lines.append(
        f"  median: "
        f"{non_publishers['estimated_lifetime_days'].median():.2f} days"
    )

    lines.append("")

    lines.append(
        f"Short-lived relays "
        f"(<= {SHORT_LIVED_HOURS}h): "
        f"{len(short):,} / {total:,} "
        f"({pct(len(short), total):.2f}%)"
    )

    lines.append(
        "Short-lived among 3h publishers: "
        f"{len(short_3h):,} / "
        f"{len(publishers):,} "
        f"({pct(len(short_3h), len(publishers)):.2f}%)"
    )

    lines.append(
        "Short-lived among non-3h publishers: "
        f"{len(short_non3h):,} / "
        f"{len(non_publishers):,} "
        f"({pct(len(short_non3h), len(non_publishers)):.2f}%)"
    )

    lines.append("")


def add_role_summary(
    lines,
    df,
    name,
):
    lines.append(name)
    lines.append("-" * 60)

    total = len(df)

    roles = (
        df["dominant_role"]
        .value_counts()
    )

    for role, count in roles.items():
        lines.append(
            f"{role:12s}: "
            f"{count:6,} "
            f"({pct(count, total):6.2f}%)"
        )

    lines.append("")


def main():
    rejected, controls = load_populations()
    three_hour = load_three_hour_publishers()

    relevant = (
        rejected
        | controls
        | three_hour
    )

    print(
        f"Rejected relays: "
        f"{len(rejected):,}"
    )

    print(
        f"Unique controls: "
        f"{len(controls):,}"
    )

    print(
        f"All 3h publishers: "
        f"{len(three_hour):,}"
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

    create_relevant_table(
        conn,
        relevant,
    )

    print(
        "Loading descriptor lifetimes..."
    )

    descriptors = (
        load_descriptor_lifetimes(
            conn
        )
    )

    print(
        "Loading consensus roles/lifetimes..."
    )

    consensus = (
        load_consensus_data(
            conn
        )
    )

    conn.close()

    df = build_dataset(
        descriptors,
        consensus,
        rejected,
        controls,
        three_hour,
    )

    # --------------------------------------------------
    # Save relay-level data for later analysis
    # --------------------------------------------------

    relay_columns = [
        "fingerprint",
        "population",
        "is_three_hour",
        "short_lived",
        "estimated_lifetime_hours",
        "estimated_lifetime_days",
        "consensus_lifetime_days",
        "dominant_role",
    ]

    df[
        relay_columns
    ].to_csv(
        RELAY_FILE,
        index=False,
    )

    rejected_df = df[
        df["population"] == "rejected"
    ]

    control_df = df[
        df["population"] == "control"
    ]

    all_3h = df[
        df["is_three_hour"]
    ]

    rejected_3h = all_3h[
        all_3h["population"] == "rejected"
    ]

    control_3h = all_3h[
        all_3h["population"] == "control"
    ]

    other_3h = all_3h[
        all_3h["population"] == "other"
    ]

    lines = []

    lines.append(
        "CASE STUDY: 3-HOUR DESCRIPTOR PUBLISHERS"
    )

    lines.append("=" * 70)

    lines.append(
        f"Short-lived threshold: "
        f"{SHORT_LIVED_HOURS} hours"
    )

    lines.append(
        "Lifetime definition: estimated process start "
        "= first descriptor publication - first descriptor uptime; "
        "lifetime ends at last observed descriptor."
    )

    lines.append("")

    # ==================================================
    # Percentage of rejected / controls that are 3h
    # ==================================================

    lines.append(
        "1. HOW COMMON ARE 3H PUBLISHERS?"
    )
    lines.append("=" * 70)

    rejected_3h_count = (
        rejected_df[
            "is_three_hour"
        ].sum()
    )

    control_3h_count = (
        control_df[
            "is_three_hour"
        ].sum()
    )

    lines.append(
        "Rejected:"
    )

    lines.append(
        f"  {rejected_3h_count:,} / "
        f"{len(rejected_df):,} "
        f"({pct(rejected_3h_count, len(rejected_df)):.2f}%) "
        f"are 3h publishers"
    )

    lines.append(
        "Controls:"
    )

    lines.append(
        f"  {control_3h_count:,} / "
        f"{len(control_df):,} "
        f"({pct(control_3h_count, len(control_df)):.2f}%) "
        f"are 3h publishers"
    )

    lines.append("")

    # ==================================================
    # Lifetime comparison
    # ==================================================

    lines.append(
        "2. LIFETIME AND SHORT-LIVED RELAYS"
    )
    lines.append("=" * 70)

    add_population_summary(
        lines,
        rejected_df,
        "REJECTED",
    )

    add_population_summary(
        lines,
        control_df,
        "CONTROLS",
    )

    # ==================================================
    # All 3h publisher lifetime
    # ==================================================

    lines.append(
        "3. ALL 3H PUBLISHERS"
    )
    lines.append("=" * 70)

    lines.append(
        f"Total 3h publishers analysed: "
        f"{len(all_3h):,}"
    )

    lines.append(
        f"Mean lifetime: "
        f"{all_3h['estimated_lifetime_days'].mean():.2f} days"
    )

    lines.append(
        f"Median lifetime: "
        f"{all_3h['estimated_lifetime_days'].median():.2f} days"
    )

    lines.append(
        f"Short-lived <= {SHORT_LIVED_HOURS}h: "
        f"{all_3h['short_lived'].sum():,} / "
        f"{len(all_3h):,} "
        f"({pct(all_3h['short_lived'].sum(), len(all_3h)):.2f}%)"
    )

    lines.append("")

    for name, subset in [
        ("Rejected 3h publishers", rejected_3h),
        ("Control 3h publishers", control_3h),
        ("Other 3h publishers", other_3h),
    ]:
        lines.append(name + ":")

        lines.append(
            f"  relays: {len(subset):,}"
        )

        lines.append(
            f"  mean lifetime: "
            f"{subset['estimated_lifetime_days'].mean():.2f} days"
        )

        lines.append(
            f"  median lifetime: "
            f"{subset['estimated_lifetime_days'].median():.2f} days"
        )

        lines.append(
            f"  short-lived: "
            f"{subset['short_lived'].sum():,} / "
            f"{len(subset):,} "
            f"({pct(subset['short_lived'].sum(), len(subset)):.2f}%)"
        )

        lines.append("")

    # ==================================================
    # Is short lifetime specifically associated with
    # rejected status?
    # ==================================================

    lines.append(
        "4. SHORT-LIVED: REJECTED VS CONTROL"
    )
    lines.append("=" * 70)

    rejected_short = (
        rejected_df["short_lived"].sum()
    )

    control_short = (
        control_df["short_lived"].sum()
    )

    lines.append(
        f"Rejected short-lived: "
        f"{rejected_short:,} / "
        f"{len(rejected_df):,} "
        f"({pct(rejected_short, len(rejected_df)):.2f}%)"
    )

    lines.append(
        f"Control short-lived: "
        f"{control_short:,} / "
        f"{len(control_df):,} "
        f"({pct(control_short, len(control_df)):.2f}%)"
    )

    lines.append("")

    lines.append(
        "Among 3h publishers:"
    )

    lines.append(
        f"  rejected short-lived: "
        f"{rejected_3h['short_lived'].sum():,} / "
        f"{len(rejected_3h):,} "
        f"({pct(rejected_3h['short_lived'].sum(), len(rejected_3h)):.2f}%)"
    )

    lines.append(
        f"  control short-lived: "
        f"{control_3h['short_lived'].sum():,} / "
        f"{len(control_3h):,} "
        f"({pct(control_3h['short_lived'].sum(), len(control_3h)):.2f}%)"
    )

    lines.append("")

    # ==================================================
    # Roles
    # ==================================================

    lines.append(
        "5. DOMINANT ROLES OF 3H PUBLISHERS"
    )
    lines.append("=" * 70)

    add_role_summary(
        lines,
        all_3h,
        "ALL 3H PUBLISHERS",
    )

    add_role_summary(
        lines,
        rejected_3h,
        "REJECTED 3H PUBLISHERS",
    )

    add_role_summary(
        lines,
        control_3h,
        "CONTROL 3H PUBLISHERS",
    )

    add_role_summary(
        lines,
        other_3h,
        "OTHER 3H PUBLISHERS",
    )

    # ==================================================
    # Consensus lifetime as validation
    # ==================================================

    lines.append(
        "6. CONSENSUS-OBSERVED LIFETIME CHECK"
    )
    lines.append("=" * 70)

    for name, subset in [
        ("All 3h", all_3h),
        ("Rejected 3h", rejected_3h),
        ("Control 3h", control_3h),
    ]:
        values = (
            subset[
                "consensus_lifetime_days"
            ]
            .dropna()
        )

        lines.append(
            f"{name}:"
        )

        lines.append(
            f"  mean: "
            f"{values.mean():.2f} days"
        )

        lines.append(
            f"  median: "
            f"{values.median():.2f} days"
        )

    text = "\n".join(lines)

    OUT_FILE.write_text(text)

    print("")
    print(text)

    print("")
    print(
        f"Saved summary: {OUT_FILE}"
    )

    print(
        f"Saved relay-level data: {RELAY_FILE}"
    )


if __name__ == "__main__":
    main()
