import sqlite3
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("db", help="Path to SQLite database")
args = parser.parse_args()

conn = sqlite3.connect(args.db)
cursor = conn.cursor()

cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    ORDER BY name
""")

tables = [row[0] for row in cursor.fetchall()]

for table in tables:
    print(f"\n=== {table} ===")

    cursor.execute(f'PRAGMA table_info("{table}")')
    rows = cursor.fetchall()

    headers = ["cid", "name", "type", "notnull", "default", "pk"]

    data = [headers] + [
        [str(x) if x is not None else "" for x in row]
        for row in rows
    ]

    widths = [
        max(len(row[i]) for row in data)
        for i in range(len(headers))
    ]

    # Print aligned columns, cause .col mode is limited to sqlite cli :,(
    for n, row in enumerate(data):
        print("  ".join(
            value.ljust(widths[i])
            for i, value in enumerate(row)
        ))

        if n == 0:
            print("  ".join("-" * width for width in widths))

conn.close()
