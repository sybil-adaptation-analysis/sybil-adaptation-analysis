from pathlib import Path


SKIP_BLOCK_KEYWORDS = {
    "onion-key",
    "signing-key",
    "router-signature",

    # there are certificate/signature blocks too, can b eremoved if we want to keep them
   "identity-ed25519",
    "onion-key-crosscert",
    "ntor-onion-key-crosscert",
}


END_BLOCK_LINES = {
    "-----END RSA PUBLIC KEY-----",
    "-----END SIGNATURE-----",
    "-----END ED25519 CERT-----",
    "-----END CROSSCERT-----",
}


def clean_fingerprint(value):
    return value.replace(" ", "").upper()


def parse_descriptor_file(path):
    path = Path(path)

    state = {
        "descriptor_digest": path.name,
        "descriptor_path": str(path),
    }

    fingerprint = None
    skip_block = False

    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()

            if not line:
                continue

            if skip_block:
                if line in END_BLOCK_LINES:
                    skip_block = False
                continue

            parts = line.split(" ", 1)
            keyword = parts[0]
            value = parts[1] if len(parts) > 1 else ""

            if keyword in SKIP_BLOCK_KEYWORDS:
                skip_block = True
                continue

            if keyword == "@type":
                state["type"] = value

            elif keyword == "router":
                items = value.split()
                state["router"] = {
                    "nickname": items[0],
                    "address": items[1],
                    "or_port": int(items[2]),
                    "socks_port": int(items[3]),
                    "dir_port": int(items[4]),
                }

            elif keyword == "fingerprint":
                fingerprint = clean_fingerprint(value)
                state["fingerprint"] = fingerprint

            elif keyword == "published":
                state["published"] = value

            elif keyword == "bandwidth":
                items = value.split()
                state["bandwidth"] = {
                    "avg": int(items[0]),
                    "burst": int(items[1]),
                    "observed": int(items[2]),
                }

            elif keyword == "uptime":
                state["uptime"] = int(value)

            elif keyword == "extra-info-digest":
                items = value.split()
                state["extra_info_digest"] = {
                    "sha1": items[0],
                    "sha256": items[1] if len(items) > 1 else None,
                }

            elif keyword in ("accept", "reject"):
                state.setdefault("exit_policy", []).append(f"{keyword} {value}") # can hold mulitiple exit policies

            elif keyword == "ipv6-policy":
                state["ipv6_policy"] = value

            elif keyword == "family":
                state["family"] = value.split()

            elif keyword == "or-address":
                state.setdefault("or_addresses", []).append(value) # can hold multiple onion routing adresses

            elif keyword in {
                "hidden-service-dir",
                "tunnelled-dir-server",
            }:
                state[keyword.replace("-", "_")] = True # to have hidden_service_dir = True instead of = ""

            else:
                key = keyword.replace("-", "_")

                if key in state:
                    if not isinstance(state[key], list):
                        state[key] = [state[key]]
                    state[key].append(value)
                else:
                    state[key] = value

    return fingerprint, state

