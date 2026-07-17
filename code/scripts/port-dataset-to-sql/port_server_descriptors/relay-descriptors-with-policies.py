import argparse
import sqlite3
from pathlib import Path


def sanitize_fingerprint(value):
    return value.replace(" ", "").upper()


def init_db(conn):
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS server_descriptors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            fingerprint TEXT,

            nickname TEXT,
            ipv4_address TEXT,
            or_port INTEGER,
            socks_port INTEGER,
            dir_port INTEGER,

            platform TEXT,
            protocols TEXT,
            published TEXT,
            uptime INTEGER,

            bandwidth_avg INTEGER,
            bandwidth_burst INTEGER,
            bandwidth_observed INTEGER,

            extra_info_digest_sha1 TEXT,
            extra_info_digest_sha256 TEXT,

            source_descriptor_file TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS descriptor_exit_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            descriptor_id INTEGER NOT NULL,
            rule_order INTEGER NOT NULL,

            action INTEGER NOT NULL,
            address_spec TEXT NOT NULL,
            port_spec TEXT NOT NULL,

            FOREIGN KEY (descriptor_id)
                REFERENCES server_descriptors(id)
                ON DELETE CASCADE,

            UNIQUE(descriptor_id, rule_order)
        );

        CREATE TABLE IF NOT EXISTS descriptor_ipv6_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            descriptor_id INTEGER NOT NULL,
            action INTEGER NOT NULL,

            port_start INTEGER NOT NULL,
            port_end INTEGER NOT NULL,

            FOREIGN KEY (descriptor_id)
                REFERENCES server_descriptors(id)
                ON DELETE CASCADE,

            UNIQUE(
                descriptor_id,
                action,
                port_start,
                port_end
            )
        );

        CREATE INDEX IF NOT EXISTS idx_server_desc_fingerprint
        ON server_descriptors(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_server_desc_published
        ON server_descriptors(published);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_descriptor
        ON descriptor_exit_policy_rules(descriptor_id);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_action
        ON descriptor_exit_policy_rules(action);

        CREATE INDEX IF NOT EXISTS idx_ipv6_policy_descriptor
        ON descriptor_ipv6_policy_rules(descriptor_id);
    """)


def parse_port_ranges(port_spec):
    """
    Parse port specifications such as:

        25
        5222-5223
        25,465,587,2525
        43,53,80
        20-23,80,443
        *

    Returns:
        [(start, end), ...]
    """

    ranges = []

    for item in port_spec.split(","):
        item = item.strip()

        if not item:
            continue

        if item == "*":
            ranges.append((1, 65535))
            continue

        if "-" in item:
            start_text, end_text = item.split("-", 1)

            start = int(start_text)
            end = int(end_text)
        else:
            start = int(item)
            end = start

        if not 1 <= start <= 65535:
            raise ValueError(
                f"Invalid starting port: {start}"
            )

        if not 1 <= end <= 65535:
            raise ValueError(
                f"Invalid ending port: {end}"
            )

        if start > end:
            raise ValueError(
                f"Invalid port range: {start}-{end}"
            )

        ranges.append((start, end))

    if not ranges:
        raise ValueError(
            f"No valid ports found in: {port_spec}"
        )

    return ranges


def parse_exit_policy_line(line):
    """
    Parse IPv4 exit-policy rules such as:

        reject 192.42.116.46:*
        reject 192.168.0.0/16:*
        reject *:*
        reject *:25
        accept *:5222-5223
        accept *:80,443
    """

    parts = line.split(maxsplit=1)

    if len(parts) != 2:
        raise ValueError(
            f"Invalid exit-policy rule: {line}"
        )

    action_text, target = parts

    if action_text == "accept":
        action = 1
    elif action_text == "reject":
        action = 0
    else:
        raise ValueError(
            f"Unknown exit-policy action: {action_text}"
        )

    if ":" not in target:
        raise ValueError(
            f"Missing ':' in exit-policy rule: {line}"
        )

    address_spec, port_spec = target.rsplit(":", 1)

    address_spec = address_spec.strip()
    port_spec = port_spec.strip()

    if not address_spec:
        raise ValueError(
            f"Missing address specification: {line}"
        )

    if not port_spec:
        raise ValueError(
            f"Missing port specification: {line}"
        )

    # Validate the port syntax.
    # The original text is still stored in port_spec.
    parse_port_ranges(port_spec)

    return {
        "action": action,
        "address_spec": address_spec,
        "port_spec": port_spec,
    }


def parse_ipv6_policy_line(line):
    """
    Parse IPv6 summary policies such as:

        ipv6-policy reject 25,465,587,2525
        ipv6-policy accept 43,53,80
        ipv6-policy accept 5222-5223
        ipv6-policy reject 1-65535
        ipv6-policy reject *
    """

    value = line.removeprefix(
        "ipv6-policy "
    ).strip()

    parts = value.split(maxsplit=1)

    if len(parts) != 2:
        raise ValueError(
            f"Invalid IPv6 policy: {line}"
        )

    action_text, port_spec = parts

    if action_text == "accept":
        action = 1
    elif action_text == "reject":
        action = 0
    else:
        raise ValueError(
            f"Unknown IPv6 policy action: {action_text}"
        )

    rules = []

    for port_start, port_end in parse_port_ranges(port_spec):
        rules.append({
            "action": action,
            "port_start": port_start,
            "port_end": port_end,
        })

    return rules


def parse_server_descriptor(path):
    descriptor = {
        "fingerprint": None,

        "nickname": None,
        "ipv4_address": None,
        "or_port": None,
        "socks_port": None,
        "dir_port": None,

        "platform": None,
        "protocols": None,
        "published": None,
        "uptime": None,

        "bandwidth_avg": None,
        "bandwidth_burst": None,
        "bandwidth_observed": None,

        "extra_info_digest_sha1": None,
        "extra_info_digest_sha256": None,

        "source_descriptor_file": str(path),

        "exit_policy_rules": [],
        "ipv6_policy_rules": [],
    }

    with path.open(
        "r",
        encoding="utf-8",
        errors="replace"
    ) as file:
        in_ignored_block = False

        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()

            if not line:
                continue

            if line.startswith("-----BEGIN "):
                in_ignored_block = True
                continue

            if line.startswith("-----END "):
                in_ignored_block = False
                continue

            if in_ignored_block:
                continue

            parts = line.split()
            keyword = parts[0]

            try:
                if keyword == "router" and len(parts) >= 6:
                    descriptor["nickname"] = parts[1]
                    descriptor["ipv4_address"] = parts[2]
                    descriptor["or_port"] = int(parts[3])
                    descriptor["socks_port"] = int(parts[4])
                    descriptor["dir_port"] = int(parts[5])

                elif keyword == "platform":
                    descriptor["platform"] = line.removeprefix(
                        "platform "
                    )

                elif keyword == "proto":
                    descriptor["protocols"] = line.removeprefix(
                        "proto "
                    )

                elif keyword == "published" and len(parts) >= 3:
                    descriptor["published"] = (
                        f"{parts[1]} {parts[2]}"
                    )

                elif keyword == "fingerprint":
                    descriptor["fingerprint"] = (
                        sanitize_fingerprint(
                            line.removeprefix("fingerprint ")
                        )
                    )

                elif keyword == "uptime" and len(parts) >= 2:
                    descriptor["uptime"] = int(parts[1])

                elif keyword == "bandwidth" and len(parts) >= 4:
                    descriptor["bandwidth_avg"] = int(parts[1])
                    descriptor["bandwidth_burst"] = int(parts[2])
                    descriptor["bandwidth_observed"] = int(parts[3])

                elif keyword == "extra-info-digest" and len(parts) >= 2:
                    descriptor["extra_info_digest_sha1"] = parts[1]

                    if len(parts) >= 3:
                        descriptor[
                            "extra_info_digest_sha256"
                        ] = parts[2]

                elif keyword in {"accept", "reject"}:
                    rule = parse_exit_policy_line(line)

                    rule["rule_order"] = (
                        len(descriptor["exit_policy_rules"]) + 1
                    )

                    descriptor["exit_policy_rules"].append(rule)

                elif keyword == "ipv6-policy":
                    rules = parse_ipv6_policy_line(line)

                    descriptor["ipv6_policy_rules"].extend(
                        rules
                    )

            except ValueError as error:
                raise ValueError(
                    f"{path}, line {line_number}: {error}"
                ) from error

    return descriptor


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
