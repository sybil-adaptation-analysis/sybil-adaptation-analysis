import argparse
import sqlite3
import sys
from pathlib import Path


REQUIRED_COLUMNS = {"id", "fingerprint", "published"}


def parse_args() -> argparse.Namespace:
    parser.add_argument("db", type=Path, help="Path to the SQLite database.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="",
    )
    parser.add_argument(
        "--vacuum",
        action="store_true",
        help=""
    )
    return parser.parse_args()


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def verify_schema(conn: sqlite3.Connection) -> None:
    table = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'server_descriptors'
        """
    ).fetchone()
    if table is None:
        raise RuntimeError("Table server_descriptors does not exist")

    columns = {
        row[1]
        for row in conn.execute("PRAGMA table_info(server_descriptors)")
    }
    missing = REQUIRED_COLUMNS - columns
    if missing:
        raise RuntimeError(
            "server_descriptors is missing required column(s): "
            + ", ".join(sorted(missing))
        )


def create_deletion_list(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS temp.descriptors_to_delete")
    conn.execute(
        """
        CREATE TEMP TABLE descriptors_to_delete (
            id INTEGER PRIMARY KEY
        )
        """
    )

    # strftime(..., 'unixepoch') interprets `published` in UTC.
    conn.execute(
        """
        INSERT INTO descriptors_to_delete (id)
        SELECT id
        FROM (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY
                        fingerprint,
                        strftime('%Y-%m', published, 'unixepoch')
                    ORDER BY published DESC, id DESC
                ) AS position_in_month
            FROM server_descriptors
            WHERE fingerprint IS NOT NULL
              AND fingerprint <> ''
              AND published IS NOT NULL
        )
        WHERE position_in_month > 1
        """
    )


def delete_child_rows_if_needed(conn: sqlite3.Connection) -> None:
    for table in (
        "descriptor_exit_policy_rules",
        "descriptor_ipv6_policy_rules",
    ):
        exists = conn.execute(
            """
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table' AND name = ?
            """,
            (table,),
        ).fetchone()
        if exists is not None:
            conn.execute(
                f"""
                DELETE FROM {quote_identifier(table)}
                WHERE descriptor_id IN (
                    SELECT id FROM descriptors_to_delete
                )
                """
            )


def main() -> int:
    args = parse_args()

    if not args.db.is_file():
        print(f"Database does not exist: {args.db}", file=sys.stderr)
        return 1

    conn = sqlite3.connect(args.db)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 60000")

    try:
        verify_schema(conn)

        total_before = conn.execute(
            "SELECT COUNT(*) FROM server_descriptors"
        ).fetchone()[0]

        conn.execute("BEGIN IMMEDIATE")
        create_deletion_list(conn)

        delete_count = conn.execute(
            "SELECT COUNT(*) FROM descriptors_to_delete"
        ).fetchone()[0]

        if args.dry_run:
            conn.rollback()
            print(f"Descriptors currently in table: {total_before}")
            print(f"Descriptors that would be deleted: {delete_count}")
            print(f"Descriptors that would remain: {total_before - delete_count}")
            return 0

        delete_child_rows_if_needed(conn)
        conn.execute(
            """
            DELETE FROM server_descriptors
            WHERE id IN (SELECT id FROM descriptors_to_delete)
            """
        )
        conn.commit()

        total_after = conn.execute(
            "SELECT COUNT(*) FROM server_descriptors"
        ).fetchone()[0]

        print(f"Descriptors before:  {total_before}")
        print(f"Descriptors deleted: {delete_count}")
        print(f"Descriptors remaining: {total_after}")

        if args.vacuum:
            print("Running VACUUM...")
            conn.execute("VACUUM")
            print("VACUUM complete.")

        return 0

    except (sqlite3.DatabaseError, RuntimeError) as error:
        conn.rollback()
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
