import argparse
import json
import sqlite3


def init_db(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS rejected_fingerprints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            fingerprint TEXT,
            year INTEGER,
            month INTEGER
        );

        CREATE INDEX IF NOT EXISTS idx_rejected_fp
        ON rejected_fingerprints(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_rejected_date
        ON rejected_fingerprints(year, month);
    """)


def parse_json(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data["fingerprints"]


def insert_fingerprints(conn, fingerprints):
    conn.executemany("""
        INSERT INTO rejected_fingerprints (
            fingerprint,
            year,
            month
        )
        VALUES (?, ?, ?)
    """, [
        (
            fp["fingerprint"],
            fp["year"],
            fp["month"],
        )
        for fp in fingerprints
    ])


def main():
    parser = argparse.ArgumentParser(
        description="Import rejected fingerprints into SQLite."
    )

    parser.add_argument(
        "--db",
        default="tor_network.sqlite",
        help="SQLite database."
    )

    parser.add_argument(
        "json_file",
        help="JSON file containing rejected fingerprints."
    )

    args = parser.parse_args()

    conn = sqlite3.connect(args.db)

    init_db(conn)

    fingerprints = parse_json(args.json_file)

    print(f"Importing {len(fingerprints)} fingerprints...")

    insert_fingerprints(conn, fingerprints)

    conn.commit()
    conn.close()

    print("Done.")


if __name__ == "__main__":
    main()
