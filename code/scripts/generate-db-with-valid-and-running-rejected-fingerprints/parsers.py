import base64
import re

from datetime import datetime, timezone


def parse_datetime(date_str, time_str):
    dt = datetime.strptime(
        f"{date_str} {time_str}",
        "%Y-%m-%d %H:%M:%S",
    ).replace(tzinfo=timezone.utc)

    return int(dt.timestamp())


def b64_to_hex(value):
    value += "=" * (-len(value) % 4)

    return base64.b64decode(
        value
    ).hex().upper()


def descriptor_digest_from_path(path):
    name = path.name

    if re.fullmatch(
        r"[0-9a-fA-F]{40}",
        name,
    ):
        return name.upper()

    return None


def parse_ports(port_spec):

    result = []

    for part in port_spec.split(","):

        part = part.strip()

        if part == "*":
            result.append((1, 65535))

        elif "-" in part:

            start, end = part.split("-", 1)

            result.append(
                (int(start), int(end))
            )

        else:

            port = int(part)

            result.append(
                (port, port)
            )

    return result


def parse_exit_policy(line):

    action_text, rest = line.split(
        None,
        1,
    )

    action = (
        1 if action_text == "accept"
        else 0
    )

    address, ports = rest.rsplit(
        ":",
        1,
    )

    return (
        action,
        address,
        parse_ports(ports),
    )


def parse_ipv6_policy(line):

    line = line.removeprefix(
        "ipv6-policy "
    )

    action_text, ports = line.split(
        None,
        1,
    )

    action = (
        1 if action_text == "accept"
        else 0
    )

    return action, parse_ports(ports)
