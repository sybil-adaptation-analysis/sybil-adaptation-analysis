import sqlite3
from collections import defaultdict
from pathlib import Path

import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

THREE_HOUR_DB = RESULTS_DIR / "three_hour_nodes.sqlite"

TOP_N = 10
MAX_RANGE_SIZE = 1000

OUT_DIR = Path("ports-analysis")
OUT_DIR.mkdir(parents=True, exist_ok=True)

COMMON_PORTS = {
    20, 21, 22, 23, 25,
    53, 80, 110, 143,
    443, 465, 587,
    993, 995,
}


def chunks(values, n=500):
    values = list(set(values))

    for i in range(0, len(values), n):
        yield values[i:i + n]


def latest_descriptors(conn, fps):
    parts = []

    for batch in chunks(fps):
        ph = ",".join("?" * len(batch))

        parts.append(pd.read_sql_query(f"""
            SELECT id, fingerprint, published
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
        """, conn, params=batch))

    df = pd.concat(parts, ignore_index=True)

    return (
        df.sort_values("published")
        .groupby("fingerprint")
        .tail(1)
    )


def load_roles(conn, fps):
    parts = []

    for batch in chunks(fps):
        ph = ",".join("?" * len(batch))

        parts.append(pd.read_sql_query(f"""
            SELECT
                fingerprint,

                MAX(flag_guard) AS entry,
                MAX(flag_exit) AS exit,

                MAX(
                    CASE
                        WHEN flag_guard = 0
                         AND flag_exit = 0
                        THEN 1
                        ELSE 0
                    END
                ) AS middle

            FROM consensus_states
            WHERE fingerprint IN ({ph})
            GROUP BY fingerprint
        """, conn, params=batch))

    return pd.concat(parts, ignore_index=True)


def load_policy(conn, descriptor_ids, table):
    parts = []

    for batch in chunks(descriptor_ids):
        ph = ",".join("?" * len(batch))

        parts.append(pd.read_sql_query(f"""
            SELECT
                descriptor_id,
                port_start,
                port_end
            FROM {table}
            WHERE descriptor_id IN ({ph})
              AND action = 1
        """, conn, params=batch))

    if not parts:
        return pd.DataFrame()

    return pd.concat(parts, ignore_index=True)


def build_port_sets(latest, rules):
    id_to_fp = dict(
        zip(latest["id"], latest["fingerprint"])
    )

    fp_ports = defaultdict(set)

    for row in rules.itertuples():
        start = int(row.port_start)
        end = int(row.port_end)

        # Ignore huge/wildcard ranges
        if end - start + 1 > MAX_RANGE_SIZE:
            continue

        fp = id_to_fp.get(row.descriptor_id)

        if fp is None:
            continue

        for port in range(start, end + 1):
            if port not in COMMON_PORTS:
                fp_ports[fp].add(port)

    return fp_ports


def top_ports(fps, fp_ports):
    fps = set(fps)
    counts = defaultdict(int)

    for fp in fps:
        for port in fp_ports.get(fp, set()):
            counts[port] += 1

    rows = []

    for port, count in counts.items():
        rows.append({
            "port": port,
            "count": count,
            "percentage": (
                count / len(fps) * 100
                if fps else 0
            ),
        })

    if not rows:
        return pd.DataFrame(
            columns=["port", "count", "percentage"]
        )

    return (
        pd.DataFrame(rows)
        .sort_values(
            ["count", "port"],
            ascending=[False, True]
        )
        .head(TOP_N)
    )


def analyse_scope(conn, name, nodes, output_file):
    latest = latest_descriptors(
        conn,
        nodes["fingerprint"]
    )

    roles = load_roles(
        conn,
        latest["fingerprint"]
    )

    nodes = nodes.merge(
        roles,
        on="fingerprint",
        how="left"
    ).fillna({
        "entry": 0,
        "middle": 0,
        "exit": 0,
    })

    ipv4 = load_policy(
        conn,
        latest["id"],
        "descriptor_exit_policy_rules"
    )

    ipv6 = load_policy(
        conn,
        latest["id"],
        "descriptor_ipv6_policy_rules"
    )

    policies = {
        "IPv4": build_port_sets(
            latest,
            ipv4
        ),

        "IPv6": build_port_sets(
            latest,
            ipv6
        ),
    }

    lines = []

    lines.append("=" * 70)
    lines.append(name)
    lines.append("=" * 70)

    for population in ["rejected", "control"]:

        pop = nodes[
            nodes["status"] == population
        ]

        lines.append("")
        lines.append("#" * 60)
        lines.append(population.upper())
        lines.append("#" * 60)

        for protocol, fp_ports in policies.items():

            lines.append("")
            lines.append(f"--- {protocol} ---")

            for role in ["exit", "middle", "entry"]:

                fps = pop.loc[
                    pop[role] == 1,
                    "fingerprint"
                ]

                lines.append("")
                lines.append(
                    f"{role.upper()} "
                    f"(population={len(fps):,})"
                )
                lines.append("-" * 45)

                table = top_ports(
                    fps,
                    fp_ports
                )

                if table.empty:
                    lines.append(
                        "No uncommon accepted ports"
                    )
                    continue

                table_text = table.to_string(
                    index=False,
                    formatters={
                        "percentage":
                        lambda x: f"{x:.2f}%"
                    }
                )

                lines.append(table_text)

    text = "\n".join(lines)

    print(text)

    with open(output_file, "w") as f:
        f.write(text)


def run():
    matching = pd.read_csv(
        CONTROL_GROUPS_PATH
    )

    conn = sqlite3.connect(DB_PATH)

    # --------------------------------------------------
    # 3h publishers only
    # --------------------------------------------------

    conn_3h = sqlite3.connect(
        THREE_HOUR_DB
    )

    nodes_3h = pd.read_sql_query("""
        SELECT fingerprint, status
        FROM three_hour_nodes
        WHERE status IN (
            'rejected',
            'control'
        )
    """, conn_3h)

    conn_3h.close()

    analyse_scope(
        conn,
        "3H DESCRIPTOR PUBLISHERS",
        nodes_3h,
        OUT_DIR / "3h_uncommon_exit_ports.txt"
    )

    # --------------------------------------------------
    # All rejected + matched controls
    # --------------------------------------------------

    rejected = pd.DataFrame({
        "fingerprint":
            matching[
                "case_fingerprint"
            ].unique(),

        "status": "rejected",
    })

    controls = pd.DataFrame({
        "fingerprint":
            matching[
                "control_fingerprint"
            ].unique(),

        "status": "control",
    })

    all_nodes = pd.concat(
        [
            rejected,
            controls
        ],
        ignore_index=True
    )

    analyse_scope(
        conn,
        "ALL REJECTED + MATCHED CONTROLS",
        all_nodes,
        OUT_DIR / "all_uncommon_exit_ports.txt"
    )

    conn.close()

    print(
        f"\nSaved results to {OUT_DIR}/"
    )


if __name__ == "__main__":
    run()
