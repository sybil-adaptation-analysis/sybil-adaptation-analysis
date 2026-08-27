import json

from pathlib import Path

from config import (
    YEAR,
    START_TS,
    END_TS,
    FLAG_COLUMNS,
)

from parsers import (
    parse_datetime,
    b64_to_hex,
    descriptor_digest_from_path,
    parse_exit_policy,
    parse_ipv6_policy,
)


def files_in(root):

    for path in Path(root).rglob("*"):

        if not path.is_file():
            continue

        if path.suffix in {
            ".zip",
            ".xz",
            ".gz",
        }:
            continue

        yield path


# ============================================================
# DESCRIPTORS
# ============================================================

def import_descriptors(conn, root):

    count = 0

    for path in files_in(root):

        digest = descriptor_digest_from_path(
            path
        )

        if digest is None:
            continue

        result = parse_descriptor(
            path,
            digest,
        )

        if result is None:
            continue

        descriptor, exit_rules, ipv6_rules = (
            result
        )

        if not (
            START_TS
            <= descriptor["published"]
            < END_TS
        ):
            continue

        cur = conn.execute(
            """
            INSERT INTO staging_descriptors (
                digest,
                fingerprint,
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
                or_address,
                or_address_port,
                allow_single_hop_exits,
                hidden_service_dir,
                hibernating,
                caches_extra_info,
                tunnelled_dir_server,
                source_descriptor_file
            )

            VALUES (
                ?,?,?,?,?,?,?,?,?,?,
                ?,?,?,?,?,?,?,?,?,?,?
            )
            """,
            (
                digest,
                descriptor["fingerprint"],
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
                descriptor["or_address"],
                descriptor["or_address_port"],
                descriptor["allow_single_hop_exits"],
                descriptor["hidden_service_dir"],
                descriptor["hibernating"],
                descriptor["caches_extra_info"],
                descriptor["tunnelled_dir_server"],
                str(path),
            ),
        )

        descriptor_id = cur.lastrowid

        for rule in exit_rules:

            conn.execute(
                """
                INSERT INTO staging_exit_rules
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    descriptor_id,
                    descriptor["fingerprint"],
                    rule["rule_order"],
                    rule["action"],
                    rule["address"],
                    rule["port_start"],
                    rule["port_end"],
                ),
            )

        for rule in ipv6_rules:

            conn.execute(
                """
                INSERT INTO staging_ipv6_rules
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    descriptor_id,
                    descriptor["fingerprint"],
                    rule["action"],
                    rule["port_start"],
                    rule["port_end"],
                ),
            )

        count += 1

        if count % 10_000 == 0:
            conn.commit()
            print(
                f"{count:,} descriptors imported"
            )

    conn.commit()


def parse_descriptor(path, digest):

    state = {
        "fingerprint": None,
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
        "or_address": None,
        "or_address_port": None,
        "allow_single_hop_exits": 0,
        "hidden_service_dir": 0,
        "hibernating": 0,
        "caches_extra_info": 0,
        "tunnelled_dir_server": 0,
    }

    exit_rules = []
    ipv6_rules = []

    rule_order = 0

    with open(
        path,
        encoding="utf-8",
        errors="replace",
    ) as f:

        for line in f:

            line = line.strip()

            if line.startswith("router "):

                p = line.split()

                state["ipv4_address"] = p[2]
                state["or_port"] = int(p[3])
                state["socks_port"] = int(p[4])
                state["dir_port"] = int(p[5])

            elif line.startswith("fingerprint "):

                state["fingerprint"] = (
                    line
                    .removeprefix("fingerprint ")
                    .replace(" ", "")
                    .upper()
                )

            elif line.startswith("published "):

                p = line.split()

                state["published"] = (
                    parse_datetime(
                        p[1],
                        p[2],
                    )
                )

            elif line.startswith("platform "):

                state["platform"] = (
                    line.removeprefix(
                        "platform "
                    )
                )

            elif line.startswith("proto "):

                state["protocols"] = (
                    line.removeprefix(
                        "proto "
                    )
                )

            elif line.startswith("uptime "):

                state["uptime"] = int(
                    line.split()[1]
                )

            elif line.startswith("bandwidth "):

                p = line.split()

                state["bandwidth_avg"] = int(p[1])
                state["bandwidth_burst"] = int(p[2])
                state["bandwidth_observed"] = int(p[3])

            elif line.startswith("or-address "):

                value = line.removeprefix(
                    "or-address "
                )

                if state["or_address"] is None:

                    if value.startswith("["):

                        address, port = (
                            value[1:].split("]:")
                        )

                    else:

                        address, port = (
                            value.rsplit(":", 1)
                        )

                    state["or_address"] = address
                    state["or_address_port"] = int(
                        port
                    )

            elif line == "allow-single-hop-exits":
                state["allow_single_hop_exits"] = 1

            elif line.startswith(
                "hidden-service-dir"
            ):
                state["hidden_service_dir"] = 1

            elif line == "caches-extra-info":
                state["caches_extra_info"] = 1

            elif line == "tunnelled-dir-server":
                state["tunnelled_dir_server"] = 1

            elif line.startswith("hibernating "):
                state["hibernating"] = int(
                    line.split()[1]
                )

            elif line.startswith(
                "ipv6-policy "
            ):

                action, ports = (
                    parse_ipv6_policy(line)
                )

                for start, end in ports:

                    ipv6_rules.append(
                        {
                            "action": action,
                            "port_start": start,
                            "port_end": end,
                        }
                    )

            elif (
                line.startswith("accept ")
                or line.startswith("reject ")
            ):

                action, address, ports = (
                    parse_exit_policy(line)
                )

                for start, end in ports:

                    exit_rules.append(
                        {
                            "rule_order": rule_order,
                            "action": action,
                            "address": address,
                            "port_start": start,
                            "port_end": end,
                        }
                    )

                    rule_order += 1

    if (
        state["fingerprint"] is None
        or state["published"] is None
    ):
        return None

    return (
        state,
        exit_rules,
        ipv6_rules,
    )


# ============================================================
# CONSENSUSES
# ============================================================

def import_consensuses(conn, root):

    for path in files_in(root):
        parse_consensus(
            conn,
            path,
        )

    conn.commit()


def parse_consensus(conn, path):

    consensus_time = None
    relay = None

    with open(
        path,
        encoding="utf-8",
        errors="replace",
    ) as f:

        for line in f:

            line = line.strip()

            if line.startswith("valid-after "):

                p = line.split()

                consensus_time = (
                    parse_datetime(
                        p[1],
                        p[2],
                    )
                )

                if not (
                    START_TS
                    <= consensus_time
                    < END_TS
                ):
                    return

            elif line.startswith("r "):

                if relay:
                    save_consensus_relay(
                        conn,
                        relay,
                        consensus_time,
                    )

                p = line.split()

                try:

                    relay = {
                        "fingerprint":
                            b64_to_hex(p[2]),

                        "digest":
                            b64_to_hex(p[3]),

                        "flags": set(),
                    }

                except Exception:

                    relay = None

            elif (
                line.startswith("s ")
                and relay
            ):

                relay["flags"] = set(
                    line.split()[1:]
                )

    if relay:

        save_consensus_relay(
            conn,
            relay,
            consensus_time,
        )


def save_consensus_relay(
    conn,
    relay,
    consensus_time,
):

    flags = relay["flags"]

    values = [
        1 if flag in flags else 0
        for flag in FLAG_COLUMNS
    ]

    conn.execute(
        """
        INSERT INTO consensus_states
        VALUES (
            ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
        """,
        (
            relay["digest"],
            relay["fingerprint"],
            consensus_time,
            *values,
        ),
    )


# ============================================================
# REJECTED
# ============================================================

def import_rejected(conn, path):

    with open(path) as f:
        data = json.load(f)

    for item in data["fingerprints"]:

        conn.execute(
            """
            INSERT INTO rejected_fingerprints (
                fingerprint,
                year,
                month
            )
            VALUES (?, ?, ?)
            """,
            (
                item["fingerprint"],
                item["year"],
                item["month"],
            ),
        )

    conn.commit()
