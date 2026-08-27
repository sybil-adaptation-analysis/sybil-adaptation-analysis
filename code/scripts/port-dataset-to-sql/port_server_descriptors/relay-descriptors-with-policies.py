import argparse
import sqlite3
from pathlib import Path

from create_server_descriptor_db import init_db

from server_descriptor_parser import parse_server_descriptor



def insert_descriptor(conn, descriptor):
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id
        FROM server_descriptors
        WHERE source_descriptor_file = ?
    """, (
        descriptor["source_descriptor_file"],
    ))

    existing = cursor.fetchone()

    if existing is not None:
        print(
            "Skipping, already imported: "
            f"{descriptor['source_descriptor_file']}"
        )
        return False

    cursor.execute("""
        INSERT INTO server_descriptors (
            fingerprint,

            nickname,
            ipv4_address,
            or_port,
            socks_port,
            dir_port,

            platform,
            protocols,
            published,
            uptime,

            bandwidth_avg,
            bandwidth_burst,
            bandwidth_observed,

            extra_info_digest_sha1,
            extra_info_digest_sha256,

            source_descriptor_file
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        descriptor["fingerprint"],

        descriptor["nickname"],
        descriptor["ipv4_address"],
        descriptor["or_port"],
        descriptor["socks_port"],
        descriptor["dir_port"],

        descriptor["platform"],
        descriptor["protocols"],
        descriptor["published"],
        descriptor["uptime"],

        descriptor["bandwidth_avg"],
        descriptor["bandwidth_burst"],
        descriptor["bandwidth_observed"],

        descriptor["extra_info_digest_sha1"],
        descriptor["extra_info_digest_sha256"],

        descriptor["source_descriptor_file"],
    ))

    descriptor_id = cursor.lastrowid

    cursor.executemany("""
        INSERT INTO descriptor_exit_policy_rules (
            descriptor_id,
            rule_order,
            action,
            address_spec,
            port_spec
        )
        VALUES (?, ?, ?, ?, ?)
    """, [
        (
            descriptor_id,
            rule["rule_order"],
            rule["action"],
            rule["address_spec"],
            rule["port_spec"],
        )
        for rule in descriptor["exit_policy_rules"]
    ])

    cursor.executemany("""
        INSERT INTO descriptor_ipv6_policy_rules (
            descriptor_id,
            action,
            port_start,
            port_end
        )
        VALUES (?, ?, ?, ?)
    """, [
        (
            descriptor_id,
            rule["action"],
            rule["port_start"],
            rule["port_end"],
        )
        for rule in descriptor["ipv6_policy_rules"]
    ])

    return True


def iter_descriptor_files(source_dirs):
    for source_dir in source_dirs:
        if not source_dir.exists():
            print(
                f"Source folder does not exist: {source_dir}"
            )
            continue

        if not source_dir.is_dir():
            print(
                f"Source path is not a directory: {source_dir}"
            )
            continue

        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                yield path


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import Tor server descriptors and their "
            "IPv4/IPv6 exit policies into SQLite."
        )
    )

    parser.add_argument(
        "--db",
        default="tor.sqlite",
        help="SQLite database path."
    )

    parser.add_argument(
        "--commit-every",
        type=int,
        default=1000,
        help="Commit after this many imported descriptors."
    )

    parser.add_argument(
        "source_dirs",
        nargs="+",
        help="Server descriptor source folders to include."
    )

    args = parser.parse_args()

    if args.commit_every <= 0:
        parser.error("--commit-every must be greater than zero")

    source_dirs = [
        Path(source_dir).resolve()
        for source_dir in args.source_dirs
    ]

    conn = sqlite3.connect(args.db)

    init_db(conn)

    imported = 0
    skipped = 0
    failed = 0

    try:
        for path in iter_descriptor_files(source_dirs):
            try:
                descriptor = parse_server_descriptor(path)
                print("descriptor file found: ", path)

                if descriptor["fingerprint"] is None:
                    print(
                        f"Skipping, no fingerprint found: {path}"
                    )
                    skipped += 1
                    continue

                inserted = insert_descriptor(
                    conn,
                    descriptor
                )

                if inserted:
                    imported += 1
                else:
                    skipped += 1

                if (
                    imported > 0
                    and imported % args.commit_every == 0
                ):
                    conn.commit()

                    print(
                        f"Committed {imported} descriptors"
                    )

            except (
                OSError,
                ValueError,
                sqlite3.DatabaseError
            ) as error:
                print(
                    f"Failed to import {path}: {error}"
                )

                failed += 1

        conn.commit()

    except KeyboardInterrupt:
        print("\nImport interrupted. Committing completed records.")
        conn.commit()

    finally:
        conn.close()

    print()
    print(f"Imported: {imported}")
    print(f"Skipped:  {skipped}")
    print(f"Failed:   {failed}")


if __name__ == "__main__":
    main()
