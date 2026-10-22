import sqlite3
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

ACCEPT = 1
REJECT = 0


def latest_descriptors(conn, fps):
    fps = list(set(fps))
    frames = []

    for i in range(0, len(fps), 500):
        batch = fps[i : i + 500]
        ph = ",".join("?" * len(batch))

        frames.append(
            pd.read_sql_query(
                f"""
            SELECT id, fingerprint, published
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
        """,
                conn,
                params=batch,
            )
        )

    df = pd.concat(frames, ignore_index=True)

    return df.sort_values("published").groupby("fingerprint").tail(1)


def analyse_rules(rules):
    if rules.empty:
        return {
            "exists": 0,
            "accept_rules": 0,
            "reject_rules": 0,
            "range_count": 0,
            "accepts_443": 0,
            "rejects_443": 0,
            "accepts_all_ports": 0,
            "rejects_all_ports": 0,
            "accept_port_count": 0,
            "reject_port_count": 0,
            "unique_port_count": 0,
        }

    def covers_port(row, port):
        return row.port_start <= port <= row.port_end

    def count_unique_ports(df):
        ports = set()

        for row in df.itertuples():
            start = max(1, int(row.port_start))
            end = min(65535, int(row.port_end))

            if start <= end:
                ports.update(range(start, end + 1))

        return len(ports)

    accept = rules[rules["action"] == ACCEPT]
    reject = rules[rules["action"] == REJECT]

    return {
        "exists": 1,
        "accept_rules": len(accept),
        "reject_rules": len(reject),
        "range_count": len(rules),
        "accepts_443": int(any(covers_port(row, 443) for row in accept.itertuples())),
        "rejects_443": int(any(covers_port(row, 443) for row in reject.itertuples())),
        "accepts_all_ports": int(
            any(
                row.port_start <= 1 and row.port_end >= 65535
                for row in accept.itertuples()
            )
        ),
        "rejects_all_ports": int(
            any(
                row.port_start <= 1 and row.port_end >= 65535
                for row in reject.itertuples()
            )
        ),
        "accept_port_count": count_unique_ports(accept),
        "reject_port_count": count_unique_ports(reject),
        "unique_port_count": count_unique_ports(rules),
    }


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"])
    controls = set(matching["control_fingerprint"])
    all_fps = rejected | controls

    conn = sqlite3.connect(DB_PATH)

    latest = latest_descriptors(conn, all_fps)

    descriptor_ids = latest["id"].tolist()
    ph = ",".join("?" * len(descriptor_ids))

    ipv4 = pd.read_sql_query(
        f"""
        SELECT
            descriptor_id,
            action,
            port_start,
            port_end
        FROM descriptor_exit_policy_rules
        WHERE descriptor_id IN ({ph})
    """,
        conn,
        params=descriptor_ids,
    )

    ipv6 = pd.read_sql_query(
        f"""
        SELECT
            descriptor_id,
            action,
            port_start,
            port_end
        FROM descriptor_ipv6_policy_rules
        WHERE descriptor_id IN ({ph})
    """,
        conn,
        params=descriptor_ids,
    )

    conn.close()

    ipv4_groups = dict(tuple(ipv4.groupby("descriptor_id")))
    ipv6_groups = dict(tuple(ipv6.groupby("descriptor_id")))

    rows = []

    for row in latest.itertuples():
        ipv4_stats = analyse_rules(ipv4_groups.get(row.id, pd.DataFrame()))

        ipv6_stats = analyse_rules(ipv6_groups.get(row.id, pd.DataFrame()))

        result = {
            "fingerprint": row.fingerprint,
            "label": ("rejected" if row.fingerprint in rejected else "benign"),
        }

        result.update({f"ipv4_{k}": v for k, v in ipv4_stats.items()})

        result.update({f"ipv6_{k}": v for k, v in ipv6_stats.items()})

        rows.append(result)

    result = pd.DataFrame(rows)

    result.to_csv(
        RESULTS_DIR / "exit_policy.csv",
        index=False,
    )

    write_report(result)

    print("Saved:")
    print(RESULTS_DIR / "exit_policy.csv")
    print(RESULTS_DIR / "exit_policy.txt")


def write_report(df):
    out = RESULTS_DIR / "exit_policy.txt"

    percentage_cols = [
        "ipv4_exists",
        "ipv4_accepts_443",
        "ipv4_rejects_443",
        "ipv4_accepts_all_ports",
        "ipv4_rejects_all_ports",
        "ipv6_exists",
        "ipv6_accepts_443",
        "ipv6_rejects_443",
        "ipv6_accepts_all_ports",
        "ipv6_rejects_all_ports",
    ]

    numeric_cols = [
        "ipv4_accept_rules",
        "ipv4_reject_rules",
        "ipv4_range_count",
        "ipv4_accept_port_count",
        "ipv4_reject_port_count",
        "ipv4_unique_port_count",
        "ipv6_accept_rules",
        "ipv6_reject_rules",
        "ipv6_range_count",
        "ipv6_accept_port_count",
        "ipv6_reject_port_count",
        "ipv6_unique_port_count",
    ]

    with open(out, "w") as f:
        f.write("EXIT POLICY ANALYSIS\n" "====================\n\n")

        f.write("PERCENTAGES\n" "-----------\n")

        for col in percentage_cols:
            benign = df.loc[df["label"] == "benign", col].mean() * 100

            rejected = df.loc[df["label"] == "rejected", col].mean() * 100

            f.write(
                f"{col:30} "
                f"benign={benign:7.2f}%  "
                f"rejected={rejected:7.2f}%  "
                f"diff={rejected - benign:+7.2f}\n"
            )

        f.write("\nMEANS / MEDIANS\n" "---------------\n")

        for col in numeric_cols:
            for label in ["benign", "rejected"]:
                x = df.loc[df["label"] == label, col]

                f.write(
                    f"{col:28} "
                    f"{label:8} "
                    f"mean={x.mean():10.2f} "
                    f"median={x.median():10.2f}\n"
                )

            f.write("\n")


if __name__ == "__main__":
    run()
