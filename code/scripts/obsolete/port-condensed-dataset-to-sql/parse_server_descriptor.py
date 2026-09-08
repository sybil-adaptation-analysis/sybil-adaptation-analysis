from pathlib import Path
from datetime import datetime, timezone

def sanitize_fingerprint(value):
    return value.replace(" ", "").upper()

def parse_or_address(s: str) -> tuple[str, int]:
    if s.startswith("["):
        # IPv6: [2620:7:6001::120]:80
        address, port = s[1:].rsplit("]:", 1)
    else:
        # IPv4: 192.168.1.1:9001
        address, port = s.rsplit(":", 1)

    return address, int(port)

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
    rules = []

    for port_start, port_end in parse_port_ranges(port_spec):
        rules.append({
            "action": action,
            "address_spec": address_spec,
            "port_spec_start": port_start,
            "port_spec_end": port_end,
        })

    return rules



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

        "allow_single_hop_exits": None,
        "hidden_service_dir": None ,
        "hibernating": None ,
        "caches_extra_info": None,
        "tunnelled_dir_server": None,

        "exit_policy_rules": [],
        "ipv6_policy_rules": [],

        "source_descriptor_file": str(path),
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
                    # descriptor["nickname"] = parts[1]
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
                    dt = datetime.strptime(
                        f"{parts[1]} {parts[2]}",
                        "%Y-%m-%d %H:%M:%S",
                    ).replace(tzinfo=timezone.utc) # Fixes time to UTC

                    descriptor["published"] = int(dt.timestamp())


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

                # or_address
                elif keyword == "or-address" and len(parts) == 2:
                    address, port = parse_or_address(parts[1])
                    descriptor["or_address"] = address
                    descriptor["or_address_port"] = port

                # Boolean cols
                elif keyword == "allow-single-hop-exits":
                    descriptor["allow_single_hop_exits"] = 1

                elif keyword == "hidden-service-dir":
                    descriptor["hidden_service_dir"] = 1

                elif keyword == "hibernating":
                    if len(parts) == 1:
                        descriptor["hibernating"] = 1
                    else:
                        descriptor["hibernating"] = int(parts[1])
                
                elif keyword == "caches-extra-info":
                    descriptor["caches_extra_info"] = 1

                elif keyword == "tunnelled-dir-server":
                    descriptor["tunnelled_dir_server"] = 1

                # Exit policies
                elif keyword in {"accept", "reject"}:
                    parsed_rules = parse_exit_policy_line(line)

                    for rule in parsed_rules:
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
