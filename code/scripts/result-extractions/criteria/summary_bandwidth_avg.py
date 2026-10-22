import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH

METRIC = "bandwidth_avg"
TITLE = "Average Descriptor Bandwidth"
OUT = Path("bandwidth-results-summaries/summary_bandwidth_avg.pdf")
WINDOW_HOURS = 48


def month_bounds(y, m):
    s = pd.Timestamp(y, m, 1, tz="UTC")
    return int(s.timestamp()), int((s + pd.offsets.MonthBegin(1)).timestamp())


def load_desc(conn, fps, start, end):
    ph = ",".join("?" * len(fps))
    return pd.read_sql_query(
        f"""
        SELECT fingerprint, published, uptime, {METRIC}
        FROM server_descriptors
        WHERE fingerprint IN ({ph})
          AND published BETWEEN ? AND ?
    """,
        conn,
        params=list(fps) + [start, end],
    )


def trajectory(df, anchor):
    if df.empty:
        return pd.Series(dtype=float)

    df = df.copy()
    df["hour"] = np.floor((df["published"] - anchor) / 3600).astype(int)
    return df.groupby("hour")[METRIC].median() / 1000


def run():
    controls = pd.read_csv(CONTROL_GROUPS_PATH)
    conn = sqlite3.connect(DB_PATH)
    rejected, benign = [], []

    for (year, month, case), g in controls.groupby(
        ["year", "month", "case_fingerprint"]
    ):
        start, month_end = month_bounds(int(year), int(month))
        case_all = load_desc(conn, [case], start, month_end)
        young = case_all[case_all["uptime"] <= 86400]

        if young.empty:
            continue

        anchor = int(young["published"].min())
        end = min(anchor + WINDOW_HOURS * 3600, month_end)
        control_fps = list(set(g["control_fingerprint"]))

        case_df = load_desc(conn, [case], anchor, end)
        ctrl_df = load_desc(conn, control_fps, anchor, end)

        rejected.append(trajectory(case_df, anchor))

        if not ctrl_df.empty:
            per_control = [
                trajectory(x, anchor) for _, x in ctrl_df.groupby("fingerprint")
            ]
            benign.append(pd.concat(per_control, axis=1).median(axis=1))

    conn.close()
    plot(rejected, benign)


def plot(rejected, benign):
    plt.figure(figsize=(10, 6))

    for data, label in [(rejected, "Rejected"), (benign, "Matched controls")]:
        d = pd.concat(data, axis=1).T
        med, q25, q75 = d.median(), d.quantile(0.25), d.quantile(0.75)

        plt.plot(med.index, med, label=f"{label} median")
        plt.fill_between(med.index, q25, q75, alpha=0.2)

    plt.yscale("log")
    plt.xlim(0, WINDOW_HOURS)
    plt.xlabel("Hours since first descriptor with uptime ≤ 24 h")
    plt.ylabel("Bandwidth (kB/s, log scale)")
    plt.title(TITLE)
    plt.legend()
    plt.grid(alpha=0.25)
    plt.tight_layout()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUT, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    run()
