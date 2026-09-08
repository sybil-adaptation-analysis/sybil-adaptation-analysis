from pathlib import Path
import base64


def b64_to_hex(identity_b64: str) -> str:
    padding = "=" * ((4 - len(identity_b64) % 4) % 4)
    return base64.b64decode(identity_b64 + padding).hex().upper()


def parse_consensus(path: Path) -> dict:
    valid_after = None
    dir_sources = []
    relays = []
    current = None

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()

            if not line:
                continue

            if line.startswith("valid-after "):
                valid_after = line.removeprefix("valid-after ")

            elif line.startswith("dir-source "):
                parts = line.split()

                if len(parts) >= 7:
                    dir_sources.append(
                        {
                            "authority_nickname": parts[1],
                            "authority_identity_fingerprint": parts[2],
                            "hostname": parts[3],
                            "ipv4_address": parts[4],
                            "dir_port": int(parts[5]),
                            "or_port": int(parts[6]),
                        }
                    )

            elif line.startswith("r "):
                parts = line.split()

                if len(parts) < 9:
                    continue

                identity_b64 = parts[2]

                current = {
                    "nickname": parts[1],
                    "fingerprint": b64_to_hex(identity_b64),
                    "identity_b64": identity_b64,
                    "digest_b64": parts[3],
                    "published": f"{parts[4]} {parts[5]}",
                    "ip_address": parts[6],
                    "or_port": int(parts[7]),
                    "dir_port": int(parts[8]),
                    "or_addresses": [],
                    "flags": [],
                    "tor_version": None,
                    "protocol_versions": None,
                    "bandwidth": None,
                    "unmeasured": 0,
                    "exit_policy_summary": None,
                    "ed25519_id": None,
                    "microdescriptor_digest": None,
                }

                relays.append(current)

            elif current and line.startswith("a "):
                current["or_addresses"].append(line.removeprefix("a "))

            elif current and line.startswith("s "):
                current["flags"] = line.removeprefix("s ").split()

            elif current and line.startswith("v "):
                current["tor_version"] = line.removeprefix("v ")

            elif current and line.startswith("pr "):
                current["protocol_versions"] = line.removeprefix("pr ")

            elif current and line.startswith("w "):
                items = line.removeprefix("w ").split()

                for item in items:
                    if item.startswith("Bandwidth="):
                        current["bandwidth"] = int(item.split("=", 1)[1])
                    elif item == "Unmeasured=1":
                        current["unmeasured"] = 1

            elif current and line.startswith("p "):
                current["exit_policy_summary"] = line.removeprefix("p ")

            elif current and line.startswith("id ed25519 "):
                current["ed25519_id"] = line.removeprefix("id ed25519 ")

            elif current and line.startswith("m "):
                current["microdescriptor_digest"] = line.removeprefix("m ")

    return {
        "valid_after": valid_after,
        "dir_sources": dir_sources,
        "relays": relays,
    }
