import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH

WINDOW_HOURS = 48
MAX_PLOTS = None

OUT_DIR = Path("bandwidth-results")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_descriptors(conn, fps, start, end):
    if not fps:
        return pd.DataFrame()

    ph = ",".join("?" * len(fps))

    return pd.read_sql_query(
        f"""
        SELECT fingerprint, published, uptime,
               bandwidth_avg, bandwidth_burst, bandwidth_observed
        FROM server_descriptors
        WHERE fingerprint IN ({ph})
          AND published BETWEEN ? AND ?
        ORDER BY fingerprint, published
        """,
        conn,
        params=list(fps) + [start, end],
    )


def load_consensus(conn, fp, start, end):
    return pd.read_sql_query(
        """
        SELECT consensus_time, bandwidth
        FROM consensus_states
        WHERE fingerprint = ?
          AND consensus_time BETWEEN ? AND ?
        ORDER BY consensus_time
        """,
        conn,
        params=[fp, start, end],
    )


def plot_case(conn, case_fp, controls, year, month):
    month_start = pd.Timestamp(year, month, 1, tz="UTC")
    month_end = month_start + pd.offsets.MonthBegin(1)

    start_ts = int(month_start.timestamp())
    end_ts = int(month_end.timestamp())

    case_all = load_descriptors(conn, [case_fp], start_ts, end_ts)
    young = case_all[case_all["uptime"] <= 24 * 3600]

    if young.empty:
        return False

    # Anchor = first descriptor while relay uptime <= 24h
    anchor = int(young.iloc[0]["published"])
    end = min(anchor + WINDOW_HOURS * 3600, end_ts)

    case = load_descriptors(conn, [case_fp], anchor, end)
    ctrl = load_descriptors(conn, list(controls), anchor, end)
    cons = load_consensus(conn, case_fp, anchor, end)

    if case.empty:
        return False

    case["hours"] = (case["published"] - anchor) / 3600
    ctrl["hours"] = (ctrl["published"] - anchor) / 3600
    cons["hours"] = (cons["consensus_time"] - anchor) / 3600

    fig, ax = plt.subplots(figsize=(10, 6))

    # Rejected descriptor bandwidths
    for col, label, colour in [
        ("bandwidth_avg", "Rejected avg", "#9ecae1"),
        ("bandwidth_burst", "Rejected burst", "#4292c6"),
        ("bandwidth_observed", "Rejected observed", "#08519c"),
    ]:
        ax.plot(
            case["hours"],
            case[col] / 1000,
            marker=".",
            linewidth=1.3,
            color=colour,
            label=label,
        )

    # Median descriptor bandwidths of matched controls
    if not ctrl.empty:
        ctrl["hour_bin"] = np.floor(ctrl["hours"]).astype(int)

        for col, linestyle in [
            ("bandwidth_avg", "-"),
            ("bandwidth_burst", "--"),
            ("bandwidth_observed", ":"),
        ]:
            med = ctrl.groupby("hour_bin")[col].median() / 1000

            ax.plot(
                med.index,
                med.values,
                color="green",
                linestyle=linestyle,
                linewidth=1.5,
                label=f"Controls median {col.replace('bandwidth_', '')}",
            )

    # Rejected relay consensus bandwidth.
    # Consensus bandwidth is already in KB/s.
    if not cons.empty:
        cons = cons[cons["bandwidth"] > 0]

        ax.plot(
            cons["hours"],
            cons["bandwidth"],
            color="orange",
            linewidth=1.5,
            label="Rejected consensus bandwidth",
        )

    ax.set_yscale("log")
    ax.set_xlim(0, WINDOW_HOURS)

    ax.set_title(f"Bandwidth evolution – {case_fp}")
    ax.set_xlabel("Hours since first descriptor with uptime ≤ 24 h")
    ax.set_ylabel("Bandwidth (KB/s, log scale)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)

    plt.tight_layout()

    out = OUT_DIR / f"{case_fp}.pdf"
    plt.savefig(out, format="pdf", bbox_inches="tight")
    plt.close()

    print(f"Saved: {out}")
    return True


def run():
    controls = pd.read_csv(CONTROL_GROUPS_PATH)
    conn = sqlite3.connect(DB_PATH)

    groups = controls.groupby(["year", "month", "case_fingerprint"])

    plotted = 0

    for (year, month, case_fp), group in groups:
        control_fps = set(group["control_fingerprint"])

        if plot_case(
            conn,
            case_fp,
            control_fps,
            int(year),
            int(month),
        ):
            plotted += 1

        if MAX_PLOTS is not None and plotted >= MAX_PLOTS:
            break

    conn.close()
    print(f"\nGenerated {plotted} plots.")


if __name__ == "__main__":
    run()
