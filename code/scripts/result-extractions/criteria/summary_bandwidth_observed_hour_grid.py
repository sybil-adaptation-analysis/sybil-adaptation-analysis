import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH

METRIC = "bandwidth_observed"
TITLE = "Observed Descriptor Bandwidth"
OUT = Path("bandwidth-results/summary_bandwidth_observed_hour_grid.pdf")
WINDOW_HOURS = 48


def bounds(y, m):
    s = pd.Timestamp(y, m, 1, tz="UTC")
    return int(s.timestamp()), int((s + pd.offsets.MonthBegin(1)).timestamp())


def load(conn, fps, start, end):
    ph = ",".join("?" * len(fps))
    return pd.read_sql_query(
        f"""
        SELECT fingerprint, published, uptime, {METRIC}
        FROM server_descriptors
        WHERE fingerprint IN ({ph})
          AND published BETWEEN ? AND ?
        ORDER BY fingerprint, published
        """,
        conn,
        params=list(fps) + [start, end],
    )


def traj(df, anchor):
    if df.empty:
        return pd.Series(dtype=float)

    df = df.copy()
    df["hour"] = np.floor((df["published"] - anchor) / 3600).astype(int)

    s = df.groupby("hour")[METRIC].last() / 1000
    return s.reindex(range(WINDOW_HOURS + 1)).ffill()


def run():
    groups = pd.read_csv(CONTROL_GROUPS_PATH)
    conn = sqlite3.connect(DB_PATH)

    rejected, controls = [], []

    for (y, m, case), g in groups.groupby(["year", "month", "case_fingerprint"]):
        start, month_end = bounds(int(y), int(m))

        case_all = load(conn, [case], start, month_end)
        young = case_all[case_all["uptime"] <= 86400]

        if young.empty:
            continue

        anchor = int(young["published"].min())
        end = min(anchor + WINDOW_HOURS * 3600, month_end)

        rejected.append(traj(load(conn, [case], anchor, end), anchor))

        ctrl = load(conn, list(set(g["control_fingerprint"])), anchor, end)

        if not ctrl.empty:
            per_ctrl = [traj(x, anchor) for _, x in ctrl.groupby("fingerprint")]
            controls.append(pd.concat(per_ctrl, axis=1).median(axis=1))

    conn.close()

    plt.figure(figsize=(10, 6))

    for values, label in [(rejected, "Rejected"), (controls, "Matched controls")]:
        d = pd.concat(values, axis=1).T
        d = d.reindex(sorted(d.columns), axis=1)

        med = d.median()
        q25 = d.quantile(0.25)
        q75 = d.quantile(0.75)

        plt.step(med.index, med, where="post", label=f"{label} median")
        plt.fill_between(med.index, q25, q75, step="post", alpha=0.2)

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


if __name__ == "__main__":
    run()
