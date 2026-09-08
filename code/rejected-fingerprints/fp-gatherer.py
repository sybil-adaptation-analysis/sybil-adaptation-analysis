import re
import json
from pathlib import Path

OUTPUT_FILE = "fingerprints-2021.json"

MONTHS = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}

heading_re = re.compile(r"^##\s+([A-Za-z]+)\s+(\d{4})\s*$")
fingerprint_re = re.compile(r"^[A-Fa-f0-9]{40}$")

results = []

# read md file
for md_file in sorted(Path(".").glob("*.md")):

    current_month_name = None
    current_month = None
    current_year = None

    with md_file.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            # get heading (like: ## April 2021)
            m = heading_re.match(line)
            if m:
                current_month_name = m.group(1)
                current_year = int(m.group(2))
                current_month = MONTHS[current_month_name]
                continue

            # get fingerprint
            if fingerprint_re.fullmatch(line):
                results.append(
                    {
                        "fingerprint": line.upper(),
                        "year": current_year,
                        "month": current_month,
                        "month_name": current_month_name,
                        "source_file": md_file.name,
                    }
                )

# sort chronologically
results.sort(key=lambda x: (x["year"], x["month"], x["fingerprint"]))

output = {
    "metadata": {
        "total_fingerprints": len(results),
        "source_files": sorted(p.name for p in Path(".").glob("*.md")),
    },
    "fingerprints": results,
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(output, f, indent=2)
