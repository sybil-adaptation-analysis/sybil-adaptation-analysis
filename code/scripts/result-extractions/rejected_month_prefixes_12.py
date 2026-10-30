import json
import sqlite3
import ipaddress
from pathlib import Path

import pandas as pd

DB_PATH = Path("tor_2018_2026_full.sqlite")
JSON_PATH = Path("all-rejected-fingerprints.json")

OUT_FILE = Path("rejected_month_prefixes_12.txt")

TOP_MONTHS = 10
TOP_PREFIXES = 10


def month_bounds(year, month):
    start = pd.Timestamp(year, month, 1, tz="UTC")
    end = start + pd.offsets.MonthBegin(1)

    return int(start.timestamp()), int(end.timestamp())


def to_24(ip):
    try:
        addr = ipaddress.ip_address(ip)

        if addr.version != 4:
            return None

        return str(
            ipaddress.ip_network(
                f"{addr}/12",
                strict=False
            )
        )

    except ValueError:
        return None


def run():
    with open(JSON_PATH) as f:
        data = json.load(f)

    rejected = pd.DataFrame(data["fingerprints"])

    # Avoid duplicate entries for the same FP/month.
    rejected = rejected.drop_duplicates(
        ["fingerprint", "year", "month"]
    )

    month_counts = (
        rejected
        .groupby(["year", "month"])
        ["fingerprint"]
        .nunique()
        .sort_values(ascending=False)
        .head(TOP_MONTHS)
    )

    conn = sqlite3.connect(DB_PATH)

    output = []

    output.append(
        "MOST PROMINENT /12 PREFIXES IN LARGE REJECTION MONTHS"
    )
    output.append("=" * 65)

    for (year, month), rejected_count in month_counts.items():

        fps = rejected.loc[
            (rejected["year"] == year)
            & (rejected["month"] == month),
            "fingerprint"
        ].unique()

        start, end = month_bounds(year, month)

        conn.execute(
            "DROP TABLE IF EXISTS temp_month_fps"
        )

        conn.execute("""
            CREATE TEMP TABLE temp_month_fps (
                fingerprint TEXT PRIMARY KEY
            )
        """)

        conn.executemany(
            "INSERT INTO temp_month_fps VALUES (?)",
            [(fp,) for fp in fps]
        )

        # Latest descriptor in the rejection month for each fingerprint.
        df = pd.read_sql_query("""
            SELECT
                sd.fingerprint,
                sd.ipv4_address,
                sd.published
            FROM server_descriptors sd

            JOIN temp_month_fps f
              ON f.fingerprint = sd.fingerprint

            WHERE sd.published >= ?
              AND sd.published < ?
              AND sd.ipv4_address IS NOT NULL

            ORDER BY sd.fingerprint, sd.published
        """, conn, params=[start, end])

        if df.empty:
            continue

        df = (
            df.sort_values("published")
            .groupby("fingerprint")
            .tail(1)
        )

        df["prefix_24"] = df["ipv4_address"].apply(to_24)
        df = df.dropna(subset=["prefix_24"])

        prefixes = (
            df.groupby("prefix_24")
            .agg(
                fingerprints=("fingerprint", "nunique"),
                unique_ips=("ipv4_address", "nunique"),
            )
            .sort_values(
                ["fingerprints", "unique_ips"],
                ascending=False
            )
            .head(TOP_PREFIXES)
            .reset_index()
        )

        output.append("")
        output.append(
            f"{year}-{month:02d} "
            f"(rejected fingerprints: {rejected_count:,}, "
            f"IPs found: {df['ipv4_address'].nunique():,})"
        )

        output.append("-" * 65)

        output.append(
            prefixes.to_string(index=False)
        )

    conn.close()

    OUT_FILE.write_text(
        "\n".join(output)
    )

    print(f"Saved: {OUT_FILE}")


if __name__ == "__main__":
    run()
