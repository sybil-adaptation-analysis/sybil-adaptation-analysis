import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH

OUT = Path("bandwidth-results-summaries/summary_consensus_bandwidth.pdf")
WINDOW_HOURS = 48


def bounds(y, m):
    s = pd.Timestamp(y, m, 1, tz="UTC")
    return int(s.timestamp()), int((s + pd.offsets.MonthBegin(1)).timestamp())


def anchor_for_case(conn, fp, start, end):
    row = conn.execute(
        """
        SELECT MIN(published)
        FROM server_descriptors
        WHERE fingerprint = ?
          AND published BETWEEN ? AND ?
          AND uptime <= 86400
    """,
        (fp, start, end),
    ).fetchone()

    return row[0]


def load_consensus(conn, fps, start, end):
    ph = ",".join("?" * len(fps))
    return pd.read_sql_query(
        f"""
        SELECT fingerprint, consensus_time, bandwidth
        FROM consensus_states
        WHERE fingerprint IN ({ph})
          AND consensus_time BETWEEN ? AND ?
          AND bandwidth > 0
    """,
        conn,
        params=list(fps) + [start, end],
    )


def traj(df, anchor):
    if df.empty:
        return pd.Series(dtype=float)

    df = df.copy()
    df["hour"] = np.floor((df["consensus_time"] - anchor) / 3600).astype(int)
    return df.groupby("hour")["bandwidth"].median()


def run():
    groups = pd.read_csv(CONTROL_GROUPS_PATH)
    conn = sqlite3.connect(DB_PATH)
    rejected, benign = [], []

    for (y, m, case), g in groups.groupby(["year", "month", "case_fingerprint"]):
        start, month_end = bounds(int(y), int(m))
        anchor = anchor_for_case(conn, case, start, month_end)

        if anchor is None:
            continue

        end = min(anchor + WINDOW_HOURS * 3600, month_end)

        case_df = load_consensus(conn, [case], anchor, end)
        rejected.append(traj(case_df, anchor))

        control_fps = list(set(g["control_fingerprint"]))
        ctrl = load_consensus(conn, control_fps, anchor, end)

        if not ctrl.empty:
            tmp = [traj(x, anchor) for _, x in ctrl.groupby("fingerprint")]
            benign.append(pd.concat(tmp, axis=1).median(axis=1))

    conn.close()

    plt.figure(figsize=(10, 6))

    for values, label in [(rejected, "Rejected"), (benign, "Matched controls")]:
        d = pd.concat(values, axis=1).T
        med = d.median()
        plt.plot(med.index, med, label=f"{label} median")
        plt.fill_between(med.index, d.quantile(0.25), d.quantile(0.75), alpha=0.2)

    plt.yscale("log")
    plt.xlim(0, WINDOW_HOURS)
    plt.xlabel("Hours since first descriptor with uptime ≤ 24 h")
    plt.ylabel("Consensus bandwidth (KB/s, log scale)")
    plt.title("Consensus Bandwidth")
    plt.legend()
    plt.grid(alpha=0.25)
    plt.tight_layout()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(OUT, format="pdf", bbox_inches="tight")
    plt.close()
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    run()
