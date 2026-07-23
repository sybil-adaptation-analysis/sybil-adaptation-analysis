from __future__ import annotations

import argparse
import base64
import bisect
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


FLAGS = (
    "Authority",
    "BadExit",
    "Exit",
    "Fast",
    "Guard",
    "HSDir",
    "MiddleOnly",
    "NoEdConsensus",
    "Stable",
    "StaleDesc",
    "Running",
    "Valid",
    "V2Dir",
)

FLAG_COLUMNS = {
    "Authority": "flag_authority",
    "BadExit": "flag_bad_exit",
    "Exit": "flag_exit",
    "Fast": "flag_fast",
    "Guard": "flag_guard",
    "HSDir": "flag_hs_dir",
    "MiddleOnly": "flag_middle_only",
    "NoEdConsensus": "flag_no_ed_consensus",
    "Stable": "flag_stable",
    "StaleDesc": "flag_stale_desc",
    "Running": "flag_running",
    "Valid": "flag_valid",
    "V2Dir": "flag_v2_dir",
}

CONSENSUS_FILENAME_RE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})-consensus$"
)


@dataclass(frozen=True)
class ConsensusInfo:
    timestamp: int
    path: Path


def filename_to_timestamp(path: Path) -> int | None:
    """Return the UTC Unix timestamp encoded in a consensus filename."""
    match = CONSENSUS_FILENAME_RE.fullmatch(path.name)
    if match is None:
        return None

    try:
        dt = datetime.strptime(
            match.group(1),
            "%Y-%m-%d-%H-%M-%S",
        ).replace(tzinfo=timezone.utc)
    except ValueError:
        return None

    return int(dt.timestamp())


def discover_consensuses(root: Path) -> list[ConsensusInfo]:
    """Index consensus files using only their filenames."""
    if not root.exists():
        raise FileNotFoundError(f"Consensus path does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Consensus path is not a directory: {root}")

    consensuses: list[ConsensusInfo] = []

    for path in root.rglob("*-consensus"):
        if not path.is_file():
            continue

        timestamp = filename_to_timestamp(path)
        if timestamp is None:
            continue

        consensuses.append(ConsensusInfo(timestamp=timestamp, path=path))

    consensuses.sort(key=lambda item: (item.timestamp, str(item.path)))

    if not consensuses:
        raise ValueError(
            f"No files named YYYY-MM-DD-HH-MM-SS-consensus found below {root}"
        )

    # Duplicate timestamps would make the target ambiguous. Keep the first
    # lexicographically sorted path and warn about the others.
    deduplicated: list[ConsensusInfo] = []
    duplicate_count = 0

    for item in consensuses:
        if deduplicated and item.timestamp == deduplicated[-1].timestamp:
            duplicate_count += 1
            print(
                "Warning: duplicate consensus timestamp; ignoring "
                f"{item.path}"
            )
            continue
        deduplicated.append(item)

    if duplicate_count:
        print(f"Ignored duplicate consensus files: {duplicate_count}")

    return deduplicated


def decode_identity(identity_b64: str) -> str:
    """Convert an unpadded Base64 relay identity into uppercase SHA-1 hex."""
    padded = identity_b64 + "=" * (-len(identity_b64) % 4)

    try:
        identity_bytes = base64.b64decode(padded, validate=True)
    except Exception as error:
        raise ValueError(
            f"Invalid relay identity Base64: {identity_b64}"
        ) from error

    if len(identity_bytes) != 20:
        raise ValueError(
            f"Relay identity decoded to {len(identity_bytes)} bytes; expected 20"
        )

    return identity_bytes.hex().upper()


def parse_consensus_flags(path: Path) -> dict[str, frozenset[str]]:
    """Parse one consensus and return fingerprint -> set of relay flags."""
    relay_flags: dict[str, frozenset[str]] = {}
    current_fingerprint: str | None = None

    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for raw_line in handle:
            line = raw_line.rstrip("\n")

            if line.startswith("r "):
                parts = line.split()
                if len(parts) < 3:
                    current_fingerprint = None
                    continue

                try:
                    # r nickname identity digest published-date published-time ...
                    current_fingerprint = decode_identity(parts[2])
                except ValueError:
                    current_fingerprint = None

            elif line.startswith("s ") and current_fingerprint is not None:
                relay_flags[current_fingerprint] = frozenset(line.split()[1:])
                current_fingerprint = None

    return relay_flags


def ensure_flag_columns(conn: sqlite3.Connection) -> None:
    existing_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(server_descriptors)")
    }

    if not existing_columns:
        raise sqlite3.OperationalError(
            "Table server_descriptors does not exist in the selected database"
        )

    for column in FLAG_COLUMNS.values():
        if column in existing_columns:
            continue

        conn.execute(
            f"ALTER TABLE server_descriptors "
            f"ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0 "
            f"CHECK ({column} IN (0, 1))"
        )


def iter_descriptors(
    conn: sqlite3.Connection,
) -> Iterator[tuple[int, str, int]]:
    """Yield descriptors ordered so their target consensus index never decreases."""
    cursor = conn.execute(
        """
        SELECT id, fingerprint, published
        FROM server_descriptors
        WHERE fingerprint IS NOT NULL
          AND published IS NOT NULL
        ORDER BY published, id
        """
    )

    for descriptor_id, fingerprint, published in cursor:
        normalized_fingerprint = str(fingerprint).replace(" ", "").upper()
        yield int(descriptor_id), normalized_fingerprint, int(published)


def build_update_sql() -> str:
    assignments = ", ".join(
        f"{FLAG_COLUMNS[flag]} = ?" for flag in FLAGS
    )
    return f"UPDATE server_descriptors SET {assignments} WHERE id = ?"


def flag_update_values(
    descriptor_id: int,
    relay_flags: frozenset[str],
) -> tuple[int, ...]:
    return tuple(
        [1 if flag in relay_flags else 0 for flag in FLAGS]
        + [descriptor_id]
    )


def flush_group(
    conn: sqlite3.Connection,
    update_sql: str,
    consensus: ConsensusInfo,
    descriptors: list[tuple[int, str]],
    batch_size: int,
) -> tuple[int, int]:
    """Parse one consensus once and update all descriptors assigned to it."""
    if not descriptors:
        return 0, 0

    print(
        f"Parsing {consensus.path} for {len(descriptors)} descriptor row(s)"
    )
    flags_by_fingerprint = parse_consensus_flags(consensus.path)

    updated = 0
    absent = 0
    batch: list[tuple[int, ...]] = []

    for descriptor_id, fingerprint in descriptors:
        relay_flags = flags_by_fingerprint.get(fingerprint)

        if relay_flags is None:
            relay_flags = frozenset()
            absent += 1

        batch.append(flag_update_values(descriptor_id, relay_flags))

        if len(batch) >= batch_size:
            conn.executemany(update_sql, batch)
            updated += len(batch)
            batch.clear()

    if batch:
        conn.executemany(update_sql, batch)
        updated += len(batch)

    return updated, absent


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Add Tor consensus flags to server_descriptors. Consensus times "
            "are read from filenames, and every needed consensus is parsed once."
        )
    )
    parser.add_argument(
        "consensus_root",
        help="Top-level consensuses directory",
    )
    parser.add_argument(
        "--db",
        default="tor.sqlite",
        help="SQLite database path (default: tor.sqlite)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=5000,
        help="Rows per SQLite executemany batch (default: 5000)",
    )
    parser.add_argument(
        "--commit-every-consensus",
        type=int,
        default=1,
        help=(
            "Commit after this many parsed consensus files "
            "(default: 1)"
        ),
    )
    args = parser.parse_args()

    if args.batch_size <= 0:
        parser.error("--batch-size must be greater than zero")
    if args.commit_every_consensus <= 0:
        parser.error("--commit-every-consensus must be greater than zero")

    consensus_root = Path(args.consensus_root).expanduser().resolve()
    consensuses = discover_consensuses(consensus_root)
    consensus_times = [item.timestamp for item in consensuses]

    print(f"Indexed consensus files: {len(consensuses)}")

    conn = sqlite3.connect(args.db)
    ensure_flag_columns(conn)
    conn.commit()

    update_sql = build_update_sql()

    current_consensus_index: int | None = None
    current_group: list[tuple[int, str]] = []

    updated = 0
    absent_from_consensus = 0
    no_later_consensus = 0
    parsed_consensuses = 0
    descriptors_seen = 0

    try:
        for descriptor_id, fingerprint, published in iter_descriptors(conn):
            descriptors_seen += 1
            # first consensus timestamp >= descriptor timestamp
            consensus_index = bisect.bisect_left(consensus_times, published)

            if consensus_index >= len(consensuses):
                no_later_consensus += 1
                continue

            if current_consensus_index is None:
                current_consensus_index = consensus_index

            if consensus_index != current_consensus_index:
                group_updated, group_absent = flush_group(
                    conn=conn,
                    update_sql=update_sql,
                    consensus=consensuses[current_consensus_index],
                    descriptors=current_group,
                    batch_size=args.batch_size,
                )
                updated += group_updated
                absent_from_consensus += group_absent
                parsed_consensuses += 1

                if parsed_consensuses % args.commit_every_consensus == 0:
                    conn.commit()
                    print(f"Committed {updated} descriptor flag updates")

                current_group = []
                current_consensus_index = consensus_index

            current_group.append((descriptor_id, fingerprint))

        if current_consensus_index is not None and current_group:
            group_updated, group_absent = flush_group(
                conn=conn,
                update_sql=update_sql,
                consensus=consensuses[current_consensus_index],
                descriptors=current_group,
                batch_size=args.batch_size,
            )
            updated += group_updated
            absent_from_consensus += group_absent
            parsed_consensuses += 1

        conn.commit()

    except KeyboardInterrupt:
        print("\nInterrupted; committing completed consensus groups.")
        conn.commit()
    finally:
        conn.close()

    print()
    print(f"Descriptor rows examined:      {descriptors_seen}")
    print(f"Descriptor rows updated:       {updated}")
    print(f"Consensus files parsed:        {parsed_consensuses}")
    print(f"Relay absent from consensus:   {absent_from_consensus}")
    print(f"No consensus at/after publish: {no_later_consensus}")


if __name__ == "__main__":
    main()

