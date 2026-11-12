# criteria/three_hour_control_comparison.py

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR, PLOTS_DIR

MIN_INTERVAL_HOURS = 2.5
MAX_INTERVAL_HOURS = 3.5

# Already calculated rejected statistics
REJECTED = {
    "restart_percentage": 76.71,
    "mean_restarts": 6.86,
    "median_restarts": 2.0,
    "mean_lifetime_days": 63.77,
    "median_lifetime_days": 1.54,
}


def load_descriptors(conn, fps):
    parts = []

    for i in range(0, len(fps), 500):
        batch = list(fps)[i : i + 500]
        ph = ",".join("?" * len(batch))

        parts.append(
            pd.read_sql_query(
                f"""
            SELECT fingerprint, published, uptime
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
            ORDER BY fingerprint, published
        """,
                conn,
                params=batch,
            )
        )

    return pd.concat(parts, ignore_index=True)


def control_stats(conn, fps):
    desc = load_descriptors(conn, fps)

    desc["prev_uptime"] = desc.groupby("fingerprint")["uptime"].shift()
    desc["restart"] = (
        desc["uptime"].notna()
        & desc["prev_uptime"].notna()
        & (desc["uptime"] < desc["prev_uptime"])
    )

    restarts = desc.groupby("fingerprint")["restart"].sum().rename("restart_count")

    parts = []
    fps = list(fps)

    for i in range(0, len(fps), 500):
        batch = fps[i : i + 500]
        ph = ",".join("?" * len(batch))

        parts.append(
            pd.read_sql_query(
                f"""
            SELECT
                fingerprint,
                MIN(consensus_time) AS first_seen,
                MAX(consensus_time) AS last_seen
            FROM consensus_states
            WHERE fingerprint IN ({ph})
            GROUP BY fingerprint
        """,
                conn,
                params=batch,
            )
        )

    lifetime = pd.concat(parts, ignore_index=True)

    lifetime["lifetime_days"] = (lifetime["last_seen"] - lifetime["first_seen"]) / 86400

    return lifetime.join(restarts, on="fingerprint")


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)
    rejected = set(matching["case_fingerprint"])

    conn = sqlite3.connect(DB_PATH)

    # Only identify which rejected relays show ~3h publishing.
    desc = load_descriptors(conn, rejected)

    desc["interval"] = (
        desc["published"] - desc.groupby("fingerprint")["published"].shift()
    ) / 3600

    three_hour_fps = set(
        desc.loc[
            desc["interval"].between(MIN_INTERVAL_HOURS, MAX_INTERVAL_HOURS),
            "fingerprint",
        ]
    )

    controls = set(
        matching.loc[
            matching["case_fingerprint"].isin(three_hour_fps), "control_fingerprint"
        ]
    )

    c = control_stats(conn, controls)
    conn.close()

    control = {
        "restart_percentage": (c["restart_count"] > 0).mean() * 100,
        "mean_restarts": c["restart_count"].mean(),
        "median_restarts": c["restart_count"].median(),
        "mean_lifetime_days": c["lifetime_days"].mean(),
        "median_lifetime_days": c["lifetime_days"].median(),
    }

    summary = pd.DataFrame(
        {
            "Rejected (~3h)": REJECTED,
            "Matched controls": control,
        }
    )

    summary.to_csv(RESULTS_DIR / "three_hour_control_comparison.csv")

    print(summary.round(2))

    # Restart comparison
    summary.loc[["restart_percentage", "mean_restarts", "median_restarts"]].plot(
        kind="bar", figsize=(8, 5)
    )

    plt.ylabel("Value")
    plt.title("Restart Behaviour")
    plt.xticks(
        [0, 1, 2],
        ["Relays with restart (%)", "Mean restarts", "Median restarts"],
        rotation=0,
    )
    plt.tight_layout()
    plt.savefig(
        PLOTS_DIR / "three_hour_restart_comparison.pdf",
        format="pdf",
        bbox_inches="tight",
    )
    plt.close()

    # Lifetime comparison
    summary.loc[["mean_lifetime_days", "median_lifetime_days"]].plot(
        kind="bar", figsize=(7, 5)
    )

    plt.ylabel("Days")
    plt.title("Relay Lifetime")
    plt.xticks([0, 1], ["Mean lifetime", "Median lifetime"], rotation=0)
    plt.tight_layout()
    plt.savefig(
        PLOTS_DIR / "three_hour_lifetime_comparison.pdf",
        format="pdf",
        bbox_inches="tight",
    )
    plt.close()


if __name__ == "__main__":
    run()
