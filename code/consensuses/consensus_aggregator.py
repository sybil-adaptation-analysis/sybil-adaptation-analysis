import base64
import json
from pathlib import Path
from collections import defaultdict

from consensus_parser import parse_consensus_file

CONSENSUS_DIR = Path("consensuses-2020-01")
OUTPUT_FILE = Path("consensus_history.json")

def build_consensus_history():
    history = defaultdict(lambda: {
        "fingerprint": None,
        "states": []
    })

    consensus_files = [p for p in CONSENSUS_DIR.rglob("*") if p.is_file()]

    print(f"Found {len(consensus_files)} consensus files.")

    parsed_files = 0
    parsed_states = 0
    skipped_files = 0

    for path in sorted(consensus_files):
        try:
            parsed = parse_consensus_file(path)
            states = parsed["relays"]
        except Exception as e:
            skipped_files += 1
            print(f"Skipping {path}: {e}")
            continue

        for state in states:
            fingerprint = state["fingerprint"]

            if fingerprint not in history:
                history[fingerprint] = {
                    "fingerprint": fingerprint,
                    "states": []
                }

            history[fingerprint]["states"].append(state)
            parsed_states += 1

        parsed_files += 1

        if parsed_files % 100 == 0:
            print(f"Parsed {parsed_files} consensus files...")

    for relay in history.values():
        relay["states"].sort(
            key=lambda s: s.get("valid_after", "")
        )

    output = {
        "metadata": {
            "source_directory": str(CONSENSUS_DIR),
            "total_fingerprints": len(history),
            "total_consensus_states": parsed_states,
            "parsed_consensus_files": parsed_files,
            "skipped_files": skipped_files,
        },
        "fingerprints": sorted(
            history.values(),
            key=lambda r: r["fingerprint"]
        )
    }

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"fingerprints: {len(history)}")
    print(f"consensus states: {parsed_states}")
    print(f"parsed files: {parsed_files}")
    print(f"skipped files: {skipped_files}")
    print(f"written to: {OUTPUT_FILE}")


if __name__ == "__main__":
    build_consensus_history()
