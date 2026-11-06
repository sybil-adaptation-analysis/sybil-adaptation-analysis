import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("../tor_2018_2026_full.sqlite")
CONTROL_GROUPS_PATH = Path("../control_groups_2018-2026_min5.csv")


OUT_DIR = Path(".")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TOP_VALUES_FILE = (
    OUT_DIR / "rejected_specific_bandwidth_values.csv"
)

CANDIDATES_FILE = (
    OUT_DIR / "never_rejected_bandwidth_candidates.csv"
)

SUMMARY_FILE = (
    OUT_DIR / "bandwidth_value_case_study.txt"
)

TOP_N = 10
MIN_REJECTED_RELAYS = 5

# Unix timestamp of Monday 1970-01-05 00:00 UTC.
WEEK_OFFSET = 345600
WEEK_SECONDS = 604800


def week_id_sql(column):
    return (
        f"CAST(({column} - {WEEK_OFFSET}) "
        f"/ {WEEK_SECONDS} AS INTEGER)"
    )


def week_start_utc(week_id):
    ts = (
        WEEK_OFFSET
        + int(week_id) * WEEK_SECONDS
    )

    return pd.to_datetime(
        ts,
        unit="s",
        utc=True,
    )


def create_population_tables(
    conn,
    rejected,
    controls,
):
    conn.execute(
        "DROP TABLE IF EXISTS temp_rejected"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_rejected (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_rejected VALUES (?)",
        [(fp,) for fp in rejected],
    )

    conn.execute(
        "DROP TABLE IF EXISTS temp_controls"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_controls (
            fingerprint TEXT PRIMARY KEY
        )
    """)

    conn.executemany(
        "INSERT INTO temp_controls VALUES (?)",
        [(fp,) for fp in controls],
    )


def value_counts(
    conn,
    table,
    column,
):
    return pd.read_sql_query(f"""
        SELECT
            sd.{column} AS value,
            COUNT(
                DISTINCT sd.fingerprint
            ) AS relays

        FROM server_descriptors sd

        JOIN {table} p
          ON p.fingerprint = sd.fingerprint

        WHERE sd.{column} IS NOT NULL

        GROUP BY sd.{column}
    """, conn)


def select_specific_values(
    conn,
    rejected_count,
    control_count,
):
    results = []

    for metric, column in [
        ("average", "bandwidth_avg"),
        ("burst", "bandwidth_burst"),
    ]:
        rejected = value_counts(
            conn,
            "temp_rejected",
            column,
        ).rename(
            columns={
                "relays":
                    "rejected_relays"
            }
        )

        controls = value_counts(
            conn,
            "temp_controls",
            column,
        ).rename(
            columns={
                "relays":
                    "control_relays"
            }
        )

        values = rejected.merge(
            controls,
            on="value",
            how="outer",
        ).fillna(0)

        values[
            "rejected_relays"
        ] = values[
            "rejected_relays"
        ].astype(int)

        values[
            "control_relays"
        ] = values[
            "control_relays"
        ].astype(int)

        values[
            "rejected_percentage"
        ] = (
            values["rejected_relays"]
            / rejected_count
            * 100
        )

        values[
            "control_percentage"
        ] = (
            values["control_relays"]
            / control_count
            * 100
        )

        values[
            "prevalence_gap_percentage_points"
        ] = (
            values["rejected_percentage"]
            - values["control_percentage"]
        )

        values[
            "prevalence_ratio"
        ] = (
            values["rejected_percentage"]
            / values[
                "control_percentage"
            ].replace(0, 1e-9)
        )

        # Values must actually be more common
        # among rejected relays.
        values = values[
            (
                values["rejected_relays"]
                >= MIN_REJECTED_RELAYS
            )
            & (
                values[
                    "rejected_percentage"
                ]
                >
                values[
                    "control_percentage"
                ]
            )
        ]

        values = (
            values
            .sort_values(
                [
                    "prevalence_gap_percentage_points",
                    "rejected_relays",
                ],
                ascending=False,
            )
            .head(TOP_N)
            .copy()
        )

        values.insert(
            0,
            "metric",
            metric,
        )

        results.append(values)

    return pd.concat(
        results,
        ignore_index=True,
    )


def create_selected_values_table(
    conn,
    selected,
):
    conn.execute(
        "DROP TABLE IF EXISTS temp_selected_values"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_selected_values (
            metric TEXT,
            value INTEGER,
            PRIMARY KEY (
                metric,
                value
            )
        )
    """)

    conn.executemany(
        """
        INSERT INTO temp_selected_values
        VALUES (?, ?)
        """,
        [
            (
                row.metric,
                int(row.value),
            )
            for row
            in selected.itertuples()
        ],
    )


def create_rejected_week_values(conn):
    """
    For each selected bandwidth value, determine
    the weeks in which MATCHED REJECTED relays
    advertised that value.
    """

    conn.execute(
        "DROP TABLE IF EXISTS temp_rejected_week_values"
    )

    week = week_id_sql("sd.published")

    conn.execute(f"""
        CREATE TEMP TABLE temp_rejected_week_values AS

        SELECT
            'average' AS metric,
            sd.bandwidth_avg AS value,
            {week} AS week_id,
            COUNT(
                DISTINCT sd.fingerprint
            ) AS rejected_relays_in_week

        FROM server_descriptors sd

        JOIN temp_rejected r
          ON r.fingerprint = sd.fingerprint

        JOIN temp_selected_values v
          ON v.metric = 'average'
         AND v.value = sd.bandwidth_avg

        GROUP BY
            sd.bandwidth_avg,
            week_id

        UNION ALL

        SELECT
            'burst' AS metric,
            sd.bandwidth_burst AS value,
            {week} AS week_id,
            COUNT(
                DISTINCT sd.fingerprint
            ) AS rejected_relays_in_week

        FROM server_descriptors sd

        JOIN temp_rejected r
          ON r.fingerprint = sd.fingerprint

        JOIN temp_selected_values v
          ON v.metric = 'burst'
         AND v.value = sd.bandwidth_burst

        GROUP BY
            sd.bandwidth_burst,
            week_id
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS
        temp_idx_rejected_week_values
        ON temp_rejected_week_values(
            metric,
            value,
            week_id
        )
    """)


def load_never_rejected_candidates(
    conn,
):
    """
    Find never-rejected fingerprints advertising
    the same selected value in the same week as
    rejected relays.
    """

    week = week_id_sql("sd.published")

    average = pd.read_sql_query(f"""
        SELECT
            sd.fingerprint,
            'average' AS metric,
            sd.bandwidth_avg AS value,
            {week} AS week_id,

            COUNT(*) AS descriptors_in_week,

            MIN(sd.published)
                AS first_published_in_week,

            MAX(sd.published)
                AS last_published_in_week,

            rw.rejected_relays_in_week

        FROM server_descriptors sd

        JOIN temp_rejected_week_values rw
          ON rw.metric = 'average'
         AND rw.value = sd.bandwidth_avg
         AND rw.week_id = {week}

        LEFT JOIN rejected_fingerprints rejected
          ON rejected.fingerprint = sd.fingerprint

        WHERE rejected.fingerprint IS NULL

        GROUP BY
            sd.fingerprint,
            sd.bandwidth_avg,
            week_id,
            rw.rejected_relays_in_week
    """, conn)

    burst = pd.read_sql_query(f"""
        SELECT
            sd.fingerprint,
            'burst' AS metric,
            sd.bandwidth_burst AS value,
            {week} AS week_id,

            COUNT(*) AS descriptors_in_week,

            MIN(sd.published)
                AS first_published_in_week,

            MAX(sd.published)
                AS last_published_in_week,

            rw.rejected_relays_in_week

        FROM server_descriptors sd

        JOIN temp_rejected_week_values rw
          ON rw.metric = 'burst'
         AND rw.value = sd.bandwidth_burst
         AND rw.week_id = {week}

        LEFT JOIN rejected_fingerprints rejected
          ON rejected.fingerprint = sd.fingerprint

        WHERE rejected.fingerprint IS NULL

        GROUP BY
            sd.fingerprint,
            sd.bandwidth_burst,
            week_id,
            rw.rejected_relays_in_week
    """, conn)

    return pd.concat(
        [average, burst],
        ignore_index=True,
    )


def add_control_status(
    candidates,
    controls,
):
    candidates[
        "is_matched_control"
    ] = candidates[
        "fingerprint"
    ].isin(controls)

    return candidates


def create_candidate_keys(
    conn,
    candidates,
):
    conn.execute(
        "DROP TABLE IF EXISTS temp_candidate_values"
    )

    conn.execute("""
        CREATE TEMP TABLE temp_candidate_values (
            fingerprint TEXT,
            metric TEXT,
            value INTEGER,
            PRIMARY KEY (
                fingerprint,
                metric,
                value
            )
        )
    """)

    keys = (
        candidates[
            [
                "fingerprint",
                "metric",
                "value",
            ]
        ]
        .drop_duplicates()
    )

    conn.executemany(
        """
        INSERT INTO temp_candidate_values
        VALUES (?, ?, ?)
        """,
        [
            (
                row.fingerprint,
                row.metric,
                int(row.value),
            )
            for row
            in keys.itertuples()
        ],
    )


def load_all_candidate_months(conn):
    """
    For each candidate/value pair, determine every
    month in which that relay advertised the same value.
    """

    average = pd.read_sql_query("""
        SELECT
            sd.fingerprint,
            'average' AS metric,
            sd.bandwidth_avg AS value,

            GROUP_CONCAT(
                DISTINCT strftime(
                    '%Y-%m',
                    sd.published,
                    'unixepoch'
                )
            ) AS all_months_same_value

        FROM server_descriptors sd

        JOIN temp_candidate_values c
          ON c.fingerprint = sd.fingerprint
         AND c.metric = 'average'
         AND c.value = sd.bandwidth_avg

        GROUP BY
            sd.fingerprint,
            sd.bandwidth_avg
    """, conn)

    burst = pd.read_sql_query("""
        SELECT
            sd.fingerprint,
            'burst' AS metric,
            sd.bandwidth_burst AS value,

            GROUP_CONCAT(
                DISTINCT strftime(
                    '%Y-%m',
                    sd.published,
                    'unixepoch'
                )
            ) AS all_months_same_value

        FROM server_descriptors sd

        JOIN temp_candidate_values c
          ON c.fingerprint = sd.fingerprint
         AND c.metric = 'burst'
         AND c.value = sd.bandwidth_burst

        GROUP BY
            sd.fingerprint,
            sd.bandwidth_burst
    """, conn)

    return pd.concat(
        [average, burst],
        ignore_index=True,
    )


def enrich_month_information(
    candidates,
    all_months,
):
    candidates = candidates.merge(
        all_months,
        on=[
            "fingerprint",
            "metric",
            "value",
        ],
        how="left",
    )

    candidates[
        "week_start_utc"
    ] = candidates[
        "week_id"
    ].apply(week_start_utc)

    candidates[
        "week_end_utc"
    ] = (
        candidates[
            "week_start_utc"
        ]
        + pd.Timedelta(days=7)
        - pd.Timedelta(seconds=1)
    )

    candidates[
        "matching_month"
    ] = candidates[
        "week_start_utc"
    ].dt.strftime("%Y-%m")

    def other_months(row):
        if pd.isna(
            row["all_months_same_value"]
        ):
            return ""

        months = set(
            str(
                row[
                    "all_months_same_value"
                ]
            ).split(",")
        )

        months.discard(
            row["matching_month"]
        )

        return ";".join(
            sorted(months)
        )

    candidates[
        "other_months_same_value"
    ] = candidates.apply(
        other_months,
        axis=1,
    )

    candidates[
        "seen_same_value_other_months"
    ] = (
        candidates[
            "other_months_same_value"
        ]
        .str.len()
        > 0
    )

    candidates[
        "first_published_in_week_utc"
    ] = pd.to_datetime(
        candidates[
            "first_published_in_week"
        ],
        unit="s",
        utc=True,
    )

    candidates[
        "last_published_in_week_utc"
    ] = pd.to_datetime(
        candidates[
            "last_published_in_week"
        ],
        unit="s",
        utc=True,
    )

    return candidates


def main():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    rejected = set(
        matching[
            "case_fingerprint"
        ]
        .dropna()
        .unique()
    )

    controls = set(
        matching[
            "control_fingerprint"
        ]
        .dropna()
        .unique()
    )

    print(
        f"Matched rejected relays: "
        f"{len(rejected):,}"
    )

    print(
        f"Matched control relays: "
        f"{len(controls):,}"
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

    create_population_tables(
        conn,
        rejected,
        controls,
    )

    # ==================================================
    # 1. Find top rejected-specific bandwidth values
    # ==================================================

    print(
        "Calculating relay counts "
        "for bandwidth values..."
    )

    selected = (
        select_specific_values(
            conn,
            len(rejected),
            len(controls),
        )
    )

    selected.to_csv(
        TOP_VALUES_FILE,
        index=False,
    )

    print("")
    print(
        "Selected rejected-specific values:"
    )

    print(
        selected[
            [
                "metric",
                "value",
                "rejected_relays",
                "control_relays",
                "rejected_percentage",
                "control_percentage",
                "prevalence_gap_percentage_points",
            ]
        ].to_string(
            index=False,
        )
    )

    # ==================================================
    # 2. Determine when rejected relays use those values
    # ==================================================

    create_selected_values_table(
        conn,
        selected,
    )

    print("")
    print(
        "Finding rejected weeks "
        "for selected values..."
    )

    create_rejected_week_values(
        conn
    )

    # ==================================================
    # 3. Search all never-rejected relays
    # ==================================================

    print(
        "Searching never-rejected relays "
        "using the same values in the same weeks..."
    )

    candidates = (
        load_never_rejected_candidates(
            conn
        )
    )

    candidates = add_control_status(
        candidates,
        controls,
    )

    # ==================================================
    # 4. Check other months
    # ==================================================

    print(
        "Checking whether candidates "
        "use the same values in other months..."
    )

    create_candidate_keys(
        conn,
        candidates,
    )

    all_months = (
        load_all_candidate_months(
            conn
        )
    )

    conn.close()

    candidates = enrich_month_information(
        candidates,
        all_months,
    )

    # Add selected-value statistics to each candidate.
    candidates = candidates.merge(
        selected[
            [
                "metric",
                "value",
                "rejected_relays",
                "control_relays",
                "rejected_percentage",
                "control_percentage",
                "prevalence_gap_percentage_points",
            ]
        ],
        on=[
            "metric",
            "value",
        ],
        how="left",
    )

    columns = [
        "metric",
        "value",

        "rejected_relays",
        "control_relays",
        "rejected_percentage",
        "control_percentage",
        "prevalence_gap_percentage_points",

        "fingerprint",
        "is_matched_control",

        "week_start_utc",
        "week_end_utc",
        "rejected_relays_in_week",

        "descriptors_in_week",
        "first_published_in_week_utc",
        "last_published_in_week_utc",

        "matching_month",

        "seen_same_value_other_months",
        "other_months_same_value",
        "all_months_same_value",
    ]

    candidates = candidates[
        columns
    ]

    candidates = candidates.sort_values(
        [
            "metric",
            "value",
            "week_start_utc",
            "fingerprint",
        ]
    )

    candidates.to_csv(
        CANDIDATES_FILE,
        index=False,
    )

    # ==================================================
    # Summary
    # ==================================================

    unique_candidates = (
        candidates[
            "fingerprint"
        ].nunique()
    )

    matched_controls = (
        candidates.loc[
            candidates[
                "is_matched_control"
            ],
            "fingerprint",
        ]
        .nunique()
    )

    repeat_other_months = (
        candidates.loc[
            candidates[
                "seen_same_value_other_months"
            ],
            "fingerprint",
        ]
        .nunique()
    )

    lines = []

    lines.append(
        "CASE STUDY: REJECTED-SPECIFIC "
        "BANDWIDTH VALUES"
    )

    lines.append("=" * 70)

    lines.append(
        "Bandwidth-value counts use DISTINCT "
        "relay fingerprints, not descriptor counts."
    )

    lines.append(
        "Candidates are fingerprints that have never "
        "appeared in rejected_fingerprints and advertise "
        "the same selected bandwidth value during the "
        "same UTC week as matched rejected relays."
    )

    lines.append("")

    lines.append(
        f"Selected values: "
        f"{len(selected):,}"
    )

    lines.append(
        f"Unique never-rejected candidates: "
        f"{unique_candidates:,}"
    )

    lines.append(
        f"Candidates that are matched controls: "
        f"{matched_controls:,}"
    )

    lines.append(
        "Candidates using the same value "
        "again in other months: "
        f"{repeat_other_months:,}"
    )

    if unique_candidates:
        lines.append(
            "Percentage repeating the value "
            "in other months: "
            f"{repeat_other_months / unique_candidates * 100:.2f}%"
        )

    text = "\n".join(
        lines
    )

    SUMMARY_FILE.write_text(
        text
    )

    print("")
    print(text)

    print("")
    print(
        f"Saved selected values: "
        f"{TOP_VALUES_FILE}"
    )

    print(
        f"Saved candidates: "
        f"{CANDIDATES_FILE}"
    )

    print(
        f"Saved summary: "
        f"{SUMMARY_FILE}"
    )


if __name__ == "__main__":
    main()
