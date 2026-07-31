import re
import requests
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup

BASE_URL = "https://collector.torproject.org/archive/relay-descriptors/server-descriptors/"
BASE_URL = "https://metrics.torproject.org/collector/archive/relay-descriptors/server-descriptors/"
OUT_DIR = Path(".")
OUT_DIR.mkdir(exist_ok=True)

START_YEAR = 2018
END_YEAR = 2026

pattern = re.compile(r"server-descriptors-(\d{4})-(\d{2})\.tar\.xz$")

html = requests.get(BASE_URL, timeout=30)
html.raise_for_status()

soup = BeautifulSoup(html.text, "html.parser")

downloads = []

for link in soup.find_all("a"):
    filename = link.get("href", "")
    match = pattern.match(filename)

    if not match:
        continue

    year = int(match.group(1))

    if START_YEAR <= year <= END_YEAR:
        downloads.append(filename)

print(f"Found {len(downloads)} archives.")

for filename in downloads:
    url = urljoin(BASE_URL, filename)
    out_path = OUT_DIR / filename

    if out_path.exists():
        print(f"Skipping existing: {filename}")
        continue

    print(f"Downloading: {filename}")

    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()

        with open(out_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)

print("Done.")
