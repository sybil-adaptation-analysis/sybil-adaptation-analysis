import sqlite3
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH

VALUE = 1073741824


def calculate(conn, fingerprints):
    fps = list(set(fingerprints))
    total = 0
    both = 0

    for i in range(0, len(fps), 500):
        batch = fps[i : i + 500]
        ph = ",".join("?" * len(batch))

        row = conn.execute(
            f"""
            SELECT
                COUNT(*) AS avg_count,
                SUM(CASE
                    WHEN bandwidth_burst = ?
                    THEN 1 ELSE 0
                END) AS both_count
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
              AND bandwidth_avg = ?
        """,
            [VALUE] + batch + [VALUE],
        ).fetchone()

        total += row[0]
        both += row[1] or 0

    percentage = both / total * 100 if total else 0

    return total, both, percentage


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"])
    controls = set(matching["control_fingerprint"])

    conn = sqlite3.connect(DB_PATH)

    r_total, r_both, r_pct = calculate(conn, rejected)
    c_total, c_both, c_pct = calculate(conn, controls)

    conn.close()

    print(f"""
bandwidth_avg = {VALUE}

                 Avg={VALUE}     Burst also={VALUE}     Percentage
Rejected         {r_total:>12,}     {r_both:>12,}          {r_pct:6.2f}%
Controls         {c_total:>12,}     {c_both:>12,}          {c_pct:6.2f}%
""")


if __name__ == "__main__":
    run()
