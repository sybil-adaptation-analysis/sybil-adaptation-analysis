import argparse
import math
import sqlite3
from collections import defaultdict
from pathlib import Path

import pandas as pd

DB_PATH = "../tor_2018_2026_full.sqlite"


DEFAULT_PR_FILE = "prevalence-ratio-case-study-all-population/bandwidth_prevalence_ratios_all_benign.csv"

SELECTED_VALUES = {
    "bandwidth_avg": [
        302080,
        12500000,
        353280,
        250880,
        199680,
    ],
    "bandwidth_burst": [
        607232,
        12500000,
    ],
}

VALID_METRICS = set(SELECTED_VALUES)


# =============================================================================
# HELPERS
# =============================================================================

def unix_to_datetime(series):
    return pd.to_datetime(series, unit="s", utc=True)


def get_selected_pr_rows(pr_csv):
    df = pd.read_csv(pr_csv)

    mask = pd.Series(False, index=df.index)

    for metric, values in SELECTED_VALUES.items():
        mask |= (
            (df["metric"] == metric)
            & (df["value"].isin(values))
        )

    selected = df[mask].copy()

    selected = selected.sort_values(
        ["metric", "prevalence_ratio"],
        ascending=[True, False],
    )

    return selected


# =============================================================================
# GET RELAY LIFETIMES
# =============================================================================

def get_lifetimes(conn, metric, value, rejected):
    if metric not in VALID_METRICS:
        raise ValueError(f"Invalid bandwidth metric: {metric}")

    if rejected:
        rejection_condition = """
            EXISTS (
                SELECT 1
                FROM rejected_fingerprints rf
                WHERE rf.fingerprint = sd.fingerprint
            )
        """
    else:
        rejection_condition = """
            NOT EXISTS (
                SELECT 1
                FROM rejected_fingerprints rf
                WHERE rf.fingerprint = sd.fingerprint
            )
        """

    sql = f"""
        WITH selected_fingerprints AS (
            SELECT DISTINCT
                sd.fingerprint

            FROM server_descriptors sd

            WHERE sd.{metric} = ?
              AND {rejection_condition}
        )

        SELECT
            sd.fingerprint,

            MIN(sd.published) AS first_seen,
            MAX(sd.published) AS last_seen,

            MIN(
                CASE
                    WHEN sd.{metric} = ?
                    THEN sd.published
                END
            ) AS first_advertised_value,

            MAX(
                CASE
                    WHEN sd.{metric} = ?
                    THEN sd.published
                END
            ) AS last_advertised_value,

            SUM(
                CASE
                    WHEN sd.{metric} = ?
                    THEN 1
                    ELSE 0
                END
            ) AS descriptors_with_value

        FROM server_descriptors sd

        INNER JOIN selected_fingerprints sf
            ON sf.fingerprint = sd.fingerprint

        GROUP BY sd.fingerprint

        ORDER BY first_seen
    """

    df = pd.read_sql_query(
        sql,
        conn,
        params=(value, value, value, value),
    )

    if df.empty:
        return df

    for col in [
        "first_seen",
        "last_seen",
        "first_advertised_value",
        "last_advertised_value",
    ]:
        df[col] = unix_to_datetime(df[col])

    df["lifetime_days"] = (
        df["last_seen"] - df["first_seen"]
    ).dt.total_seconds() / 86400.0

    return df


# =============================================================================
# CONCURRENCY
# =============================================================================

def calculate_max_concurrency(lifetimes):
    if lifetimes.empty:
        return 0, None

    starts = defaultdict(int)
    ends = defaultdict(int)

    for row in lifetimes.itertuples():
        starts[row.first_seen] += 1
        ends[row.last_seen] += 1

    timestamps = sorted(set(starts) | set(ends))

    current = 0
    maximum = 0
    maximum_time = None

    for ts in timestamps:
        current += starts[ts]

        if current > maximum:
            maximum = current
            maximum_time = ts

        current -= ends[ts]

    return maximum, maximum_time


# =============================================================================
# TEMPORAL ANALYSIS
# =============================================================================

def analyse_lifetimes(lifetimes):
    if lifetimes.empty:
        return {
            "count": 0,

            "earliest_first_seen": None,
            "latest_first_seen": None,
            "first_seen_spread_days": None,

            "earliest_last_seen": None,
            "latest_last_seen": None,

            "median_lifetime_days": None,

            "all_relays_overlap": False,
            "common_overlap_hours": 0.0,

            "max_concurrent": 0,
            "max_concurrent_fraction": 0.0,
            "max_concurrent_time": None,

            "first_value_advertisement": None,
            "last_value_advertisement": None,
        }

    n = len(lifetimes)

    earliest_first = lifetimes["first_seen"].min()
    latest_first = lifetimes["first_seen"].max()

    earliest_last = lifetimes["last_seen"].min()
    latest_last = lifetimes["last_seen"].max()

    first_seen_spread_days = (
        latest_first - earliest_first
    ).total_seconds() / 86400.0

    # Interval during which ALL relays were simultaneously alive
    common_start = latest_first
    common_end = earliest_last

    if common_end >= common_start:
        all_overlap = True
        common_overlap_hours = (
            common_end - common_start
        ).total_seconds() / 3600.0
    else:
        all_overlap = False
        common_overlap_hours = 0.0

    max_concurrent, max_concurrent_time = (
        calculate_max_concurrency(lifetimes)
    )

    return {
        "count": n,

        "earliest_first_seen": earliest_first,
        "latest_first_seen": latest_first,
        "first_seen_spread_days": first_seen_spread_days,

        "earliest_last_seen": earliest_last,
        "latest_last_seen": latest_last,

        "median_lifetime_days":
            lifetimes["lifetime_days"].median(),

        "all_relays_overlap": all_overlap,
        "common_overlap_hours": common_overlap_hours,

        "max_concurrent": max_concurrent,
        "max_concurrent_fraction":
            max_concurrent / n,

        "max_concurrent_time":
            max_concurrent_time,

        "first_value_advertisement":
            lifetimes["first_advertised_value"].min(),

        "last_value_advertisement":
            lifetimes["last_advertised_value"].max(),
    }


# =============================================================================
# COMBINED CSV
# =============================================================================

def make_combined_dataframe(
    rejected_lifetimes,
    benign_lifetimes,
):
    rejected = rejected_lifetimes.copy()
    benign = benign_lifetimes.copy()

    if not rejected.empty:
        rejected["status"] = "rejected"

    if not benign.empty:
        benign["status"] = "benign"

    combined = pd.concat(
        [
            rejected,
            benign,
        ],
        ignore_index=True,
    )

    if combined.empty:
        return combined

    combined = combined[
        [
            "fingerprint",
            "status",
            "first_seen",
            "last_seen",
            "lifetime_days",
            "first_advertised_value",
            "last_advertised_value",
            "descriptors_with_value",
        ]
    ]

    combined = combined.sort_values(
        [
            "status",
            "first_seen",
            "fingerprint",
        ]
    )

    return combined


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pr-file",
        default=DEFAULT_PR_FILE,
        help="Prevalence-ratio CSV",
    )

    parser.add_argument(
        "--output-dir",
        default="selected-bandwidth-temporal-analysis",
    )

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    selected = get_selected_pr_rows(args.pr_file)

    if selected.empty:
        print("No selected bandwidth values found in PR CSV.")
        return

    conn = sqlite3.connect(DB_PATH)

    summaries = []

    for row in selected.itertuples():

        metric = row.metric
        value = row.value

        print()
        print("=" * 100)
        print(f"{metric} = {value}")
        print(f"PR = {row.prevalence_ratio:.2f}")
        print("=" * 100)

        # ---------------------------------------------------------------------
        # Rejected relays
        # ---------------------------------------------------------------------

        rejected_lifetimes = get_lifetimes(
            conn,
            metric,
            value,
            rejected=True,
        )

        rejected_temporal = analyse_lifetimes(
            rejected_lifetimes
        )

        # ---------------------------------------------------------------------
        # Benign candidates
        # ---------------------------------------------------------------------

        benign_lifetimes = get_lifetimes(
            conn,
            metric,
            value,
            rejected=False,
        )

        benign_temporal = analyse_lifetimes(
            benign_lifetimes
        )

        # ---------------------------------------------------------------------
        # Combined CSV
        # ---------------------------------------------------------------------

        combined = make_combined_dataframe(
            rejected_lifetimes,
            benign_lifetimes,
        )

        safe_value = str(value).replace(".", "_")

        combined_path = (
            output_dir
            / f"{metric}_{safe_value}_combined.csv"
        )

        combined.to_csv(
            combined_path,
            index=False,
        )

        # ---------------------------------------------------------------------
        # Master summary row
        # ---------------------------------------------------------------------

        summary = {
            "metric": metric,
            "value": value,

            "prevalence_ratio":
                row.prevalence_ratio,

            "rejected_relays_pr_csv":
                row.rejected_relays,

            "benign_relays_pr_csv":
                row.benign_relays,

            "rejected_prevalence_pct":
                row.rejected_percentage,

            "benign_prevalence_pct":
                row.benign_percentage,

            # -------------------------------------------------------------
            # Rejected timing
            # -------------------------------------------------------------

            "rejected_count":
                rejected_temporal["count"],

            "rejected_earliest_first_seen":
                rejected_temporal[
                    "earliest_first_seen"
                ],

            "rejected_latest_first_seen":
                rejected_temporal[
                    "latest_first_seen"
                ],

            "rejected_first_seen_spread_days":
                rejected_temporal[
                    "first_seen_spread_days"
                ],

            "rejected_earliest_last_seen":
                rejected_temporal[
                    "earliest_last_seen"
                ],

            "rejected_latest_last_seen":
                rejected_temporal[
                    "latest_last_seen"
                ],

            "rejected_median_lifetime_days":
                rejected_temporal[
                    "median_lifetime_days"
                ],

            "rejected_all_overlap":
                rejected_temporal[
                    "all_relays_overlap"
                ],

            "rejected_common_overlap_hours":
                rejected_temporal[
                    "common_overlap_hours"
                ],

            "rejected_max_concurrent":
                rejected_temporal[
                    "max_concurrent"
                ],

            "rejected_max_concurrent_fraction":
                rejected_temporal[
                    "max_concurrent_fraction"
                ],

            "rejected_max_concurrent_time":
                rejected_temporal[
                    "max_concurrent_time"
                ],

            "rejected_first_value_advertisement":
                rejected_temporal[
                    "first_value_advertisement"
                ],

            "rejected_last_value_advertisement":
                rejected_temporal[
                    "last_value_advertisement"
                ],

            # -------------------------------------------------------------
            # Benign timing
            # -------------------------------------------------------------

            "benign_count":
                benign_temporal["count"],

            "benign_earliest_first_seen":
                benign_temporal[
                    "earliest_first_seen"
                ],

            "benign_latest_first_seen":
                benign_temporal[
                    "latest_first_seen"
                ],

            "benign_first_seen_spread_days":
                benign_temporal[
                    "first_seen_spread_days"
                ],

            "benign_earliest_last_seen":
                benign_temporal[
                    "earliest_last_seen"
                ],

            "benign_latest_last_seen":
                benign_temporal[
                    "latest_last_seen"
                ],

            "benign_median_lifetime_days":
                benign_temporal[
                    "median_lifetime_days"
                ],

            "benign_all_overlap":
                benign_temporal[
                    "all_relays_overlap"
                ],

            "benign_common_overlap_hours":
                benign_temporal[
                    "common_overlap_hours"
                ],

            "benign_max_concurrent":
                benign_temporal[
                    "max_concurrent"
                ],

            "benign_max_concurrent_fraction":
                benign_temporal[
                    "max_concurrent_fraction"
                ],

            "benign_max_concurrent_time":
                benign_temporal[
                    "max_concurrent_time"
                ],

            "benign_first_value_advertisement":
                benign_temporal[
                    "first_value_advertisement"
                ],

            "benign_last_value_advertisement":
                benign_temporal[
                    "last_value_advertisement"
                ],
        }

        summaries.append(summary)

        # ---------------------------------------------------------------------
        # Console summary
        # ---------------------------------------------------------------------

        print(
            f"Rejected: "
            f"{rejected_temporal['count']}"
        )

        print(
            f"Benign:   "
            f"{benign_temporal['count']}"
        )

        print(
            f"Rejected first-seen range: "
            f"{rejected_temporal['earliest_first_seen']} "
            f"-> "
            f"{rejected_temporal['latest_first_seen']}"
        )

        print(
            f"Rejected max concurrent: "
            f"{rejected_temporal['max_concurrent']}/"
            f"{rejected_temporal['count']} "
            f"({rejected_temporal['max_concurrent_fraction']:.1%})"
        )

        print(
            f"Combined CSV: {combined_path}"
        )

    conn.close()

    # =========================================================================
    # MASTER SUMMARY CSV
    # =========================================================================

    summary_df = pd.DataFrame(summaries)

    summary_df = summary_df.sort_values(
        [
            "metric",
            "prevalence_ratio",
        ],
        ascending=[
            True,
            False,
        ],
    )

    summary_path = (
        output_dir
        / "selected_bandwidth_temporal_summary.csv"
    )

    summary_df.to_csv(
        summary_path,
        index=False,
    )

    print()
    print("=" * 100)
    print("OUTPUT")
    print("=" * 100)

    print(
        f"Master summary: "
        f"{summary_path}"
    )

    print(
        f"Combined relay files: "
        f"{output_dir}/<metric>_<value>_combined.csv"
    )


if __name__ == "__main__":
    main()
