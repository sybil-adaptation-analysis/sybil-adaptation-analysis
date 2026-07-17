import json
from pathlib import Path
from collections import defaultdict

# import parser
from descriptor_parser import parse_descriptor_file

DATASET_DIR = Path("server-descriptors-2020-01")
OUTPUT_FILE = Path("relay_history-2020-01.json")


def build_relay_history():

    relay_history = {}

    descriptor_files = [p for p in DATASET_DIR.rglob("*") if p.is_file()]

    print(f"Found {len(descriptor_files)} descriptor files.")

    parsed = 0
    skipped = 0

    for path in descriptor_files:

        result = parse_descriptor_file(path)

        if result is None:
            skipped += 1
            continue

        fingerprint, state = result

        if fingerprint is None:
            skipped += 1
            continue

        # first time seeing this relay
        if fingerprint not in relay_history:
            relay_history[fingerprint] = {
                "fingerprint": fingerprint,
                "states": []
            }

        # add this descriptor as another state
        relay_history[fingerprint]["states"].append(state)

        parsed += 1

        if parsed % 100000 == 0:
            print(f"Parsed {parsed} descriptors...")

    # sort chrono
    for relay in relay_history.values():
        relay["states"].sort(
            key=lambda state: state.get("published", "")
        )

    output = {
        "metadata": {
            "source_directory": str(DATASET_DIR),
            "total_fingerprints": len(relay_history),
            "total_states": parsed,
            "skipped_files": skipped
        },
        "fingerprints": sorted(
            relay_history.values(),
            key=lambda relay: relay["fingerprint"]
        )
    }

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print("\nDone.")
    print(f"Unique relays : {len(relay_history)}")
    print(f"States parsed : {parsed}")
    print(f"Skipped files : {skipped}")
    print(f"Output written to '{OUTPUT_FILE}'")


if __name__ == "__main__":
    build_relay_history()
