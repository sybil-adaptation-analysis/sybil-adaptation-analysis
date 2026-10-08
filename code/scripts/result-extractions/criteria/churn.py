import sqlite3

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import (
    DB_PATH,
    CONTROL_GROUPS_PATH,
    RESULTS_DIR,
    PLOTS_DIR,
)


def load_control_groups():
    return pd.read_csv(CONTROL_GROUPS_PATH)


def get_month_range(year, month):
    start = pd.Timestamp(
        year=year,
        month=month,
        day=1,
        tz="UTC",
    )
    end = start + pd.offsets.MonthBegin(1)

    return int(start.timestamp()), int(end.timestamp())


def load_consensus_states(conn, year, month, fingerprints):
    """
    Load consensus appearances for the requested fingerprints
    during one month.
    """

    if not fingerprints:
        return pd.DataFrame(columns=["fingerprint", "consensus_time"])

    start_ts, end_ts = get_month_range(year, month)

    fingerprints = list(fingerprints)
    placeholders = ",".join("?" for _ in fingerprints)

    query = f"""
        SELECT
            fingerprint,
            consensus_time
        FROM consensus_states
        WHERE consensus_time >= ?
          AND consensus_time < ?
          AND fingerprint IN ({placeholders})
    """

    params = [start_ts, end_ts] + fingerprints

    return pd.read_sql_query(
        query,
        conn,
        params=params,
    )


def load_consensus_times(conn, year, month):
    """
    Load all consensus timestamps available during the month.

    This prevents a missing consensus file from being interpreted
    as a relay disappearing from the network.
    """

    start_ts, end_ts = get_month_range(year, month)

    query = """
        SELECT DISTINCT consensus_time
        FROM consensus_states
        WHERE consensus_time >= ?
          AND consensus_time < ?
        ORDER BY consensus_time
    """

    df = pd.read_sql_query(
        query,
        conn,
        params=[start_ts, end_ts],
    )

    return df["consensus_time"].to_numpy()


def calculate_churn(fingerprint, appearances, consensus_times):
    """
    Calculate joins, leaves and churn rate for one relay.

    Only transitions between consensuses exactly one hour apart
    are considered valid.

    churn_rate =
        (joins + leaves) / valid consensus transitions
    """

    appearances = set(appearances)

    joins = 0
    leaves = 0
    transitions = 0

    for previous, current in zip(
        consensus_times[:-1],
        consensus_times[1:],
    ):
        # Ignore gaps in the consensus archive.
        if current - previous != 3600:
            continue

        transitions += 1

        was_present = previous in appearances
        is_present = current in appearances

        if not was_present and is_present:
            joins += 1

        elif was_present and not is_present:
            leaves += 1

    churn_events = joins + leaves

    if transitions > 0:
        churn_rate = churn_events / transitions
    else:
        churn_rate = np.nan

    return {
        "fingerprint": fingerprint,
        "joins": joins,
        "leaves": leaves,
        "churn_events": churn_events,
        "transitions": transitions,
        "churn_rate": churn_rate,
    }


def analyse_month(conn, year, month, fingerprints):
    """
    Calculate churn for every requested fingerprint in one month.
    """

    fingerprints = list(set(fingerprints))

    states = load_consensus_states(
        conn,
        year,
        month,
        fingerprints,
    )

    consensus_times = load_consensus_times(
        conn,
        year,
        month,
    )

    if states.empty:
        appearances = {}
    else:
        appearances = (
            states.groupby("fingerprint")["consensus_time"].apply(list).to_dict()
        )

    results = []

    for fingerprint in fingerprints:
        result = calculate_churn(
            fingerprint,
            appearances.get(fingerprint, []),
            consensus_times,
        )

        results.append(result)

    return pd.DataFrame(results)


def run():
    print("\n--- Churn Rate Analysis ---")

    controls = load_control_groups()

    conn = sqlite3.connect(DB_PATH)

    all_results = []

    # ---------------------------------------------------------
    # Calculate monthly fingerprint churn
    # ---------------------------------------------------------

    for (year, month), group in controls.groupby(["year", "month"]):
        year = int(year)
        month = int(month)

        print(f"Processing {year}-{month:02d}...")

        case_fps = set(group["case_fingerprint"])
        control_fps = set(group["control_fingerprint"])

        fingerprints = case_fps | control_fps

        monthly = analyse_month(
            conn,
            year,
            month,
            fingerprints,
        )

        monthly["year"] = year
        monthly["month"] = month

        monthly["label"] = np.where(
            monthly["fingerprint"].isin(case_fps),
            "rejected",
            "benign",
        )

        all_results.append(monthly)

    conn.close()

    if not all_results:
        print("No churn results generated.")
        return

    results = pd.concat(
        all_results,
        ignore_index=True,
    )

    # ---------------------------------------------------------
    # Save detailed data
    # ---------------------------------------------------------

    csv_path = RESULTS_DIR / "churn_rates.csv"

    results.to_csv(
        csv_path,
        index=False,
    )

    print(f"\nSaved data: {csv_path}")

    # ---------------------------------------------------------
    # Overall statistics
    # ---------------------------------------------------------

    summary = results.groupby("label")["churn_rate"].agg(
        [
            "count",
            "mean",
            "median",
            "std",
            "min",
            "max",
        ]
    )

    # ---------------------------------------------------------
    # Percentiles
    # ---------------------------------------------------------

    percentiles = (
        results.groupby("label")["churn_rate"]
        .quantile(
            [
                0.25,
                0.50,
                0.75,
                0.90,
                0.95,
                0.99,
            ]
        )
        .unstack()
    )

    percentiles.columns = [
        "p25",
        "p50",
        "p75",
        "p90",
        "p95",
        "p99",
    ]

    # ---------------------------------------------------------
    # Zero-churn statistics
    # ---------------------------------------------------------

    zero_churn = (
        results.assign(zero_churn=results["churn_events"] == 0)
        .groupby("label")["zero_churn"]
        .agg(
            [
                "sum",
                "count",
                "mean",
            ]
        )
    )

    zero_churn["percentage"] = zero_churn["mean"] * 100

    # ---------------------------------------------------------
    # Yearly statistics
    # ---------------------------------------------------------

    yearly = (
        results.groupby(["year", "label"])["churn_rate"]
        .agg(
            [
                "count",
                "mean",
                "median",
                "std",
            ]
        )
        .reset_index()
    )

    # ---------------------------------------------------------
    # Write TXT report
    # ---------------------------------------------------------

    report_path = RESULTS_DIR / "churn.txt"

    with open(report_path, "w") as f:
        f.write("CHURN RATE ANALYSIS\n")
        f.write("===================\n\n")

        f.write(
            "Churn rate = (joins + leaves) / "
            "valid consecutive consensus transitions\n\n"
        )

        f.write("OVERALL STATISTICS\n")
        f.write("------------------\n")
        f.write(summary.to_string())
        f.write("\n\n")

        f.write("PERCENTILES\n")
        f.write("-----------\n")
        f.write(percentiles.to_string())
        f.write("\n\n")

        f.write("ZERO CHURN\n")
        f.write("----------\n")
        f.write(zero_churn.to_string())
        f.write("\n\n")

        f.write("YEARLY STATISTICS\n")
        f.write("-----------------\n")
        f.write(yearly.to_string(index=False))
        f.write("\n")

    print(f"Saved report: {report_path}")

    # Also print main results to terminal.
    print("\nOverall statistics:")
    print(summary)

    print("\nPercentiles:")
    print(percentiles)

    print("\nZero churn:")
    print(zero_churn)

    print("\nYearly statistics:")
    print(yearly.to_string(index=False))

    # ---------------------------------------------------------
    # Plot yearly median churn
    # ---------------------------------------------------------

    plot_data = yearly.pivot(
        index="year",
        columns="label",
        values="median",
    )

    ax = plot_data.plot(
        kind="bar",
        figsize=(11, 6),
    )

    ax.set_title("Median Monthly Churn Rate: " "Rejected vs Benign Relays")
    ax.set_xlabel("Year")
    ax.set_ylabel("Median churn rate")
    ax.legend(title="Relay type")

    plt.tight_layout()

    plot_path = PLOTS_DIR / "churn.png"

    plt.savefig(
        plot_path,
        dpi=300,
    )

    plt.close()

    print(f"Saved plot: {plot_path}")
    print("\nChurn analysis complete.")
