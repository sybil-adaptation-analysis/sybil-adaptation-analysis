import base64
import json
from pathlib import Path


def b64_to_hex(value):
    value = value.strip()
    value += "=" * (-len(value) % 4)
    return base64.b64decode(value).hex().upper()


def parse_key_value_line(value):
    """
    Parses lines like:
    w Bandwidth=5180 Unmeasured=1
    """
    result = {}

    for item in value.split():
        if "=" in item:
            key, val = item.split("=", 1)

            if val.isdigit():
                val = int(val)

            result[key] = val

    return result


def parse_consensus_file(path):
    path = Path(path)

    consensus = {
        "consensus_file": path.name,
        "metadata": {},
        "relays": []
    }

    current_relay = None
    skip_signature = False

    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()

            if not line:
                continue

            if skip_signature:
                if line == "-----END SIGNATURE-----":
                    skip_signature = False
                continue

            if line.startswith("directory-signature"):
                skip_signature = True
                continue

            parts = line.split(" ", 1)
            keyword = parts[0]
            value = parts[1] if len(parts) > 1 else ""

            if keyword == "r":
                if current_relay is not None:
                    consensus["relays"].append(current_relay)

                items = value.split()

                current_relay = {
                    "nickname": items[0],
                    "fingerprint": b64_to_hex(items[1]),
                    "descriptor_digest": b64_to_hex(items[2]),
                    "published": f"{items[3]} {items[4]}",
                    "address": items[5],
                    "or_port": int(items[6]),
                    "dir_port": int(items[7]),
                }

            elif current_relay is not None:
                if keyword == "a":
                    current_relay.setdefault("or_addresses", []).append(value)

                elif keyword == "s":
                    current_relay["flags"] = value.split()

                elif keyword == "v":
                    current_relay["version"] = value

                elif keyword == "pr":
                    current_relay["protocols"] = value

                elif keyword == "w":
                    current_relay["bandwidth"] = parse_key_value_line(value)

                elif keyword == "p":
                    current_relay["exit_policy"] = value

                else:
                    key = keyword.replace("-", "_")

                    if key in current_relay:
                        if not isinstance(current_relay[key], list):
                            current_relay[key] = [current_relay[key]]
                        current_relay[key].append(value)
                    else:
                        current_relay[key] = value

            else:
                key = keyword.replace("-", "_")

                if key in consensus["metadata"]:
                    if not isinstance(consensus["metadata"][key], list):
                        consensus["metadata"][key] = [consensus["metadata"][key]]
                    consensus["metadata"][key].append(value)
                else:
                    consensus["metadata"][key] = value

    if current_relay is not None:
        consensus["relays"].append(current_relay)

    return consensus
