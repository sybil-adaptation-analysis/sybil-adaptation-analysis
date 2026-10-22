# criteria/or_port_usage.py

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH, PLOTS_DIR, RESULTS_DIR

TOP_N = 10


def latest_ports(conn, fingerprints):
    fingerprints = list(set(fingerprints))
    frames = []

    for i in range(0, len(fingerprints), 500):
        batch = fingerprints[i : i + 500]
        ph = ",".join("?" * len(batch))

        frames.append(
            pd.read_sql_query(
                f"""
            SELECT fingerprint, published, or_port
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
        """,
                conn,
                params=batch,
            )
        )

    df = pd.concat(frames, ignore_index=True)

    if df.empty:
        return pd.DataFrame()

    return df.sort_values("published").groupby("fingerprint").tail(1)


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"])
    controls = set(matching["control_fingerprint"])

    conn = sqlite3.connect(DB_PATH)

    rejected_df = latest_ports(conn, rejected)
    controls_df = latest_ports(conn, controls)

    conn.close()

    rejected_freq = rejected_df["or_port"].value_counts(normalize=True)
    control_freq = controls_df["or_port"].value_counts(normalize=True)

    combined = rejected_freq.add(control_freq, fill_value=0)
    top_ports = combined.nlargest(TOP_N).index

    rows = []

    for port in top_ports:
        r = rejected_freq.get(port, 0) * 100
        c = control_freq.get(port, 0) * 100

        rows.append(
            {
                "port": int(port),
                "rejected": r,
                "matched_controls": c,
                "difference": r - c,
            }
        )

    result = pd.DataFrame(rows)

    result.to_csv(
        RESULTS_DIR / "or_port_usage.csv",
        index=False,
    )

    print(
        result.to_string(
            index=False,
            float_format=lambda x: f"{x:.2f}",
        )
    )

    plot = result.set_index("port")[["rejected", "matched_controls"]]

    ax = plot.plot(
        kind="bar",
        figsize=(10, 6),
    )

    ax.set_title("Most Frequent OR Listening Ports")
    ax.set_xlabel("OR port")
    ax.set_ylabel("Fingerprints (%)")
    ax.legend(["Rejected", "Matched controls"])

    plt.xticks(rotation=0)
    plt.tight_layout()

    out = PLOTS_DIR / "or_port_usage.pdf"
    plt.savefig(out, format="pdf", bbox_inches="tight")
    plt.close()

    print(f"\nSaved: {out}")


if __name__ == "__main__":
    run()
