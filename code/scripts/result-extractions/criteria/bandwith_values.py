# criteria/bandwidth_top_values.py

import sqlite3
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH

TOP_N = 10


def top_values(conn, table, column, fp_table):
    return pd.read_sql_query(
        f"""
        SELECT d.{column} AS value, COUNT(*) AS count
        FROM {table} d
        JOIN {fp_table} f ON f.fingerprint = d.fingerprint
        WHERE d.{column} IS NOT NULL
        GROUP BY d.{column}
        ORDER BY count DESC
        LIMIT {TOP_N}
    """,
        conn,
    )


def show_table(conn, name, table, column):
    rejected = top_values(conn, table, column, "tmp_rejected")
    controls = top_values(conn, table, column, "tmp_controls")

    rows = []

    for i in range(TOP_N):
        r = rejected.iloc[i] if i < len(rejected) else None
        c = controls.iloc[i] if i < len(controls) else None

        rows.append(
            {
                "Rejected": (
                    f"{r['value']:g} ({int(r['count']):,})" if r is not None else ""
                ),
                "Controls": (
                    f"{c['value']:g} ({int(c['count']):,})" if c is not None else ""
                ),
            }
        )

    print(f"\n{name}")
    print("=" * len(name))
    print(pd.DataFrame(rows).to_string(index=False))


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"])
    controls = set(matching["control_fingerprint"])

    conn = sqlite3.connect(DB_PATH)

    conn.execute("CREATE TEMP TABLE tmp_rejected (fingerprint TEXT PRIMARY KEY)")
    conn.execute("CREATE TEMP TABLE tmp_controls (fingerprint TEXT PRIMARY KEY)")

    conn.executemany(
        "INSERT INTO tmp_rejected VALUES (?)",
        [(fp,) for fp in rejected],
    )
    conn.executemany(
        "INSERT INTO tmp_controls VALUES (?)",
        [(fp,) for fp in controls],
    )

    show_table(
        conn,
        "Bandwidth Average",
        "server_descriptors",
        "bandwidth_avg",
    )

    show_table(
        conn,
        "Bandwidth Burst",
        "server_descriptors",
        "bandwidth_burst",
    )

    show_table(
        conn,
        "Bandwidth Observed",
        "server_descriptors",
        "bandwidth_observed",
    )

    show_table(
        conn,
        "Consensus Bandwidth",
        "consensus_states",
        "bandwidth",
    )

    conn.close()


if __name__ == "__main__":
    run()
