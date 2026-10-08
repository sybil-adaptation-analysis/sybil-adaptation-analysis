import sqlite3
import numpy as np
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR


def month_range(year, month):
    start = pd.Timestamp(year=int(year), month=int(month), day=1, tz="UTC")
    end = start + pd.offsets.MonthBegin(1)
    return int(start.timestamp()), int(end.timestamp())


def load_descriptors(conn, year, month, fingerprints):
    start, end = month_range(year, month)
    frames = []

    for i in range(0, len(fingerprints), 500):
        batch = fingerprints[i : i + 500]
        placeholders = ",".join("?" * len(batch))

        q = f"""
            SELECT fingerprint, published, digest
            FROM server_descriptors
            WHERE published >= ?
              AND published < ?
              AND fingerprint IN ({placeholders})
        """

        frames.append(pd.read_sql_query(q, conn, params=[start, end] + batch))

    if not frames:
        return pd.DataFrame()

    df = pd.concat(frames, ignore_index=True)

    # Prevent duplicate imports from inflating publication counts.
    return df.drop_duplicates(["fingerprint", "published", "digest"])


def analyse_fingerprint(fp, df, year, month, label):
    d = df[df["fingerprint"] == fp].sort_values("published")

    if d.empty:
        return None

    times = d["published"].drop_duplicates().to_numpy()
    n = len(times)

    # Used only for normalisation; not reported separately.
    days = pd.to_datetime(times, unit="s", utc=True).normalize().nunique()

    intervals = np.diff(times) / 3600.0

    return {
        "year": year,
        "month": month,
        "fingerprint": fp,
        "label": label,
        "descriptor_count": n,
        "descriptors_per_active_day": n / days if days else np.nan,
        "mean_interval_hours": intervals.mean() if len(intervals) else np.nan,
        "median_interval_hours": np.median(intervals) if len(intervals) else np.nan,
        "interval_std_hours": intervals.std() if len(intervals) else np.nan,
        "short_interval_lt_1h_pct": (
            (intervals < 1).mean() * 100 if len(intervals) else np.nan
        ),
        "short_interval_lt_2h_pct": (
            (intervals < 2).mean() * 100 if len(intervals) else np.nan
        ),
    }


def write_report(results):
    out = RESULTS_DIR / "descriptor_publishing.txt"

    metrics = [
        "descriptor_count",
        "descriptors_per_active_day",
        "mean_interval_hours",
        "median_interval_hours",
        "interval_std_hours",
        "short_interval_lt_1h_pct",
        "short_interval_lt_2h_pct",
    ]

    with open(out, "w") as f:
        f.write("DESCRIPTOR PUBLISHING RATE ANALYSIS\n")
        f.write("===================================\n\n")
        f.write(
            "Duplicate descriptor publications are removed using "
            "(fingerprint, published, digest).\n"
            "Intervals are calculated between consecutive descriptor "
            "publications within each matched month.\n\n"
        )

        for metric in metrics:
            f.write(f"{metric.upper()}\n")
            f.write("-" * len(metric) + "\n")

            stats = results.groupby("label")[metric].agg(
                ["count", "mean", "median", "std", "min", "max"]
            )

            f.write(stats.to_string(float_format=lambda x: f"{x:.4f}"))
            f.write("\n\n")

        f.write("YEARLY SUMMARY\n")
        f.write("--------------\n")

        yearly = results.groupby(["year", "label"])[metrics].median()
        f.write(yearly.to_string(float_format=lambda x: f"{x:.4f}"))
        f.write("\n")

    print(f"Saved: {out}")


def run():
    print("\n--- Descriptor Publishing Analysis ---")

    controls = pd.read_csv(CONTROL_GROUPS_PATH)
    conn = sqlite3.connect(DB_PATH)
    rows = []

    for (year, month), group in controls.groupby(["year", "month"]):
        year, month = int(year), int(month)
        print(f"Processing {year}-{month:02d}...")

        cases = set(group["case_fingerprint"])
        controls_fp = set(group["control_fingerprint"])
        fps = list(cases | controls_fp)

        descriptors = load_descriptors(conn, year, month, fps)

        for fp in fps:
            result = analyse_fingerprint(
                fp,
                descriptors,
                year,
                month,
                "rejected" if fp in cases else "benign",
            )

            if result is not None:
                rows.append(result)

    conn.close()

    results = pd.DataFrame(rows)

    if results.empty:
        print("No descriptor observations found.")
        return

    csv = RESULTS_DIR / "descriptor_publishing.csv"
    results.to_csv(csv, index=False)

    print(f"Saved: {csv}")
    write_report(results)
    print("Descriptor publishing analysis complete.")
