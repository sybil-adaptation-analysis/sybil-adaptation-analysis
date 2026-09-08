import argparse
import base64
import sqlite3
from pathlib import Path

from create_consensus_db import init_db
from parse_consensus import parse_consensus


def insert_consensus(conn: sqlite3.Connection, path: Path, parsed: dict) -> None:
    cur = conn.cursor()

    cur.execute(
        """
        INSERT OR IGNORE INTO consensus_files (
            valid_after,
            source_consensus_file
        )
        VALUES (?, ?)
    """,
        (
            parsed["valid_after"],
            str(path),
        ),
    )

    cur.execute(
        """
        SELECT id
        FROM consensus_files
        WHERE source_consensus_file = ?
    """,
        (str(path),),
    )

    consensus_file_id = cur.fetchone()[0]

    cur.executemany(
        """
        INSERT INTO dir_sources (
            consensus_file_id,
            authority_nickname,
            authority_identity_fingerprint,
            hostname,
            ipv4_address,
            dir_port,
            or_port
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
        [
            (
                consensus_file_id,
                d["authority_nickname"],
                d["authority_identity_fingerprint"],
                d["hostname"],
                d["ipv4_address"],
                d["dir_port"],
                d["or_port"],
            )
            for d in parsed["dir_sources"]
        ],
    )

    cur.executemany(
        """
        INSERT INTO consensus_relays (
            consensus_file_id,

            nickname,
            fingerprint,
            identity_b64,
            digest_b64,

            published,
            ip_address,
            or_port,
            dir_port,

            or_addresses,
            flags,
            tor_version,
            protocol_versions,
            bandwidth,
            unmeasured,
            exit_policy_summary,
            ed25519_id,
            microdescriptor_digest
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        [
            (
                consensus_file_id,
                r["nickname"],
                r["fingerprint"],
                r["identity_b64"],
                r["digest_b64"],
                r["published"],
                r["ip_address"],
                r["or_port"],
                r["dir_port"],
                "\n".join(r["or_addresses"]),
                " ".join(r["flags"]),
                r["tor_version"],
                r["protocol_versions"],
                r["bandwidth"],
                r["unmeasured"],
                r["exit_policy_summary"],
                r["ed25519_id"],
                r["microdescriptor_digest"],
            )
            for r in parsed["relays"]
        ],
    )


def iter_consensus_files(source_dirs: list[Path]):
    for source_dir in source_dirs:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                yield path


def main():
    parser = argparse.ArgumentParser(
        description="Import Tor consensus files into SQLite."
    )

    parser.add_argument(
        "--db", default="tor_network.sqlite", help="SQLite database path."
    )

    parser.add_argument(
        "source_dirs", nargs="+", help="Consensus source folders to include."
    )

    args = parser.parse_args()

    source_dirs = [Path(p) for p in args.source_dirs]

    conn = sqlite3.connect(args.db)
    init_db(conn)

    imported = 0

    for path in iter_consensus_files(source_dirs):
        print(f"Importing {path}")

        parsed = parse_consensus(path)
        insert_consensus(conn, path, parsed)

        conn.commit()
        imported += 1

    conn.close()

    print(f"Done. Imported {imported} consensus files.")


if __name__ == "__main__":
    main()
