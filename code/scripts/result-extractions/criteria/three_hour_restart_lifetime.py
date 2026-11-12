import sqlite3
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

MIN_INTERVAL_HOURS = 2.5
MAX_INTERVAL_HOURS = 3.5


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)
    rejected = list(set(matching["case_fingerprint"]))

    conn = sqlite3.connect(DB_PATH)

    parts = []

    for i in range(0, len(rejected), 500):
        batch = rejected[i : i + 500]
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

    desc = pd.concat(parts, ignore_index=True)

    desc["prev_published"] = desc.groupby("fingerprint")["published"].shift()
    desc["interval_hours"] = (desc["published"] - desc["prev_published"]) / 3600

    three_hour_fps = set(
        desc.loc[
            desc["interval_hours"].between(MIN_INTERVAL_HOURS, MAX_INTERVAL_HOURS),
            "fingerprint",
        ]
    )

    desc = desc[desc["fingerprint"].isin(three_hour_fps)].copy()

    desc["prev_uptime"] = desc.groupby("fingerprint")["uptime"].shift()
    desc["restart"] = (
        desc["uptime"].notna()
        & desc["prev_uptime"].notna()
        & (desc["uptime"] < desc["prev_uptime"])
    )

    restart_stats = desc.groupby("fingerprint")["restart"].sum().rename("restart_count")

    fps = list(three_hour_fps)
    lifetime_parts = []

    for i in range(0, len(fps), 500):
        batch = fps[i : i + 500]
        ph = ",".join("?" * len(batch))

        lifetime_parts.append(
            pd.read_sql_query(
                f"""
            SELECT
                fingerprint,
                MIN(consensus_time) AS first_appearance,
                MAX(consensus_time) AS last_appearance
            FROM consensus_states
            WHERE fingerprint IN ({ph})
            GROUP BY fingerprint
        """,
                conn,
                params=batch,
            )
        )

    conn.close()

    lifetime = pd.concat(lifetime_parts, ignore_index=True)
    lifetime["lifetime_days"] = (
        lifetime["last_appearance"] - lifetime["first_appearance"]
    ) / 86400

    result = lifetime.join(restart_stats, on="fingerprint")

    summary = {
        "fingerprints_with_3h_publishing": len(result),
        "fingerprints_with_restart": int((result["restart_count"] > 0).sum()),
        "restart_percentage": (result["restart_count"] > 0).mean() * 100,
        "mean_restart_count": result["restart_count"].mean(),
        "median_restart_count": result["restart_count"].median(),
        "mean_lifetime_days": result["lifetime_days"].mean(),
        "median_lifetime_days": result["lifetime_days"].median(),
    }

    with open(RESULTS_DIR / "three_hour_restart_lifetime.txt", "w") as f:
        for key, value in summary.items():
            if isinstance(value, float):
                f.write(f"{key}: {value:.2f}\n")
            else:
                f.write(f"{key}: {value}\n")

    print(summary)


if __name__ == "__main__":
    run()
