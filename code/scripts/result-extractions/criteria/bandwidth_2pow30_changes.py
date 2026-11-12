import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

from config import DB_PATH, CONTROL_GROUPS_PATH, PLOTS_DIR

VALUE = 2**30


def load(conn, fps):
    fps = list(set(fps))
    parts = []

    for i in range(0, len(fps), 500):
        batch = fps[i : i + 500]
        ph = ",".join("?" * len(batch))

        parts.append(
            pd.read_sql_query(
                f"""
            SELECT fingerprint, published, bandwidth_avg
            FROM server_descriptors
            WHERE fingerprint IN ({ph})
            ORDER BY fingerprint, published
        """,
                conn,
                params=batch,
            )
        )

    return pd.concat(parts, ignore_index=True)


def changes_from_2pow30(df):
    # Only fingerprints that advertise 2^30 at least once
    fps = set(df.loc[df["bandwidth_avg"] == VALUE, "fingerprint"])

    df = df[df["fingerprint"].isin(fps)].copy()

    # Previous advertised bandwidth
    df["previous"] = df.groupby("fingerprint")["bandwidth_avg"].shift()

    # Count transitions specifically FROM 2^30 to another value
    df["changed_from_2pow30"] = (df["previous"] == VALUE) & (
        df["bandwidth_avg"] != VALUE
    )

    return df.groupby("fingerprint")["changed_from_2pow30"].sum()


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"])
    controls = set(matching["control_fingerprint"])

    conn = sqlite3.connect(DB_PATH)

    r = changes_from_2pow30(load(conn, rejected))
    c = changes_from_2pow30(load(conn, controls))

    conn.close()

    print(f"Rejected fingerprints using 2^30: {len(r):,}")
    print(f"Controls using 2^30:              {len(c):,}")
    print()
    print(f"Rejected that changed it: {(r > 0).sum():,} ({(r > 0).mean()*100:.2f}%)")
    print(f"Controls that changed it: {(c > 0).sum():,} ({(c > 0).mean()*100:.2f}%)")

    max_changes = int(max(r.max(), c.max()))
    bins = range(0, max_changes + 2)

    plt.figure(figsize=(9, 5))

    plt.hist(
        [r, c],
        bins=bins,
        label=["Rejected", "Matched controls"],
        alpha=0.7,
    )

    plt.xlabel("Number of changes away from $2^{30}$")
    plt.ylabel("Number of fingerprints")
    plt.title("Changes from $2^{30}$ advertised average bandwidth")
    plt.legend()
    plt.yscale("log")
    plt.tight_layout()

    plt.savefig(
        PLOTS_DIR / "bandwidth_2pow30_changes.pdf",
        format="pdf",
        bbox_inches="tight",
    )
    plt.close()


if __name__ == "__main__":
    run()
