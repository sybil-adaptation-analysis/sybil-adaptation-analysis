import base64
import sqlite3
import tarfile
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = "tor_2018_2026_full.sqlite"
CONSENSUS_ROOT = Path("../../consensuses")


def fingerprint_from_identity(identity):
    padded = identity + "=" * (-len(identity) % 4)
    return base64.b64decode(padded).hex().upper()


def parse_consensus(text, source_name="unknown"):
    if "vote-status consensus" not in text:
        return []

    consensus_time = None
    current_fp = None
    current_has_bandwidth = False
    rows = []

    for line in text.splitlines():
        if line.startswith("valid-after "):
            dt = datetime.strptime(
                line[len("valid-after ") :],
                "%Y-%m-%d %H:%M:%S",
            ).replace(tzinfo=timezone.utc)

            consensus_time = int(dt.timestamp())

        elif line.startswith("r "):
            # Previous relay had no parsable bandwidth.
            if current_fp and not current_has_bandwidth:
                print(
                    f"[NO BANDWIDTH] source={source_name} "
                    f"time={consensus_time} fp={current_fp}"
                )

            parts = line.split()
            current_fp = None
            current_has_bandwidth = False

            if len(parts) >= 3:
                try:
                    current_fp = fingerprint_from_identity(parts[2])
                except Exception:
                    pass

        elif line.startswith("w ") and current_fp and consensus_time:
            for item in line.split()[1:]:
                if item.startswith("Bandwidth="):
                    try:
                        bandwidth = int(item.split("=", 1)[1])
                        rows.append((bandwidth, current_fp, consensus_time))
                        current_has_bandwidth = True
                    except ValueError:
                        pass
                    break

    # Last relay in the consensus.
    if current_fp and not current_has_bandwidth:
        print(
            f"[NO BANDWIDTH] source={source_name} "
            f"time={consensus_time} fp={current_fp}"
        )

    return rows


def process_file(path):

    if tarfile.is_tarfile(path):
        with tarfile.open(path, "r:*") as tar:
            for member in tar:
                if not member.isfile():
                    continue

                f = tar.extractfile(member)
                if f:
                    try:
                        yield f.read().decode(
                            "utf-8",
                            errors="replace",
                        )
                    except Exception:
                        pass
    else:
        try:
            yield path.read_text(errors="replace")
        except Exception:
            pass


def main():
    conn = sqlite3.connect(DB_PATH)

    columns = {row[1] for row in conn.execute("PRAGMA table_info(consensus_states)")}

    if "bandwidth" not in columns:
        conn.execute("""
            ALTER TABLE consensus_states
            ADD COLUMN bandwidth INTEGER
            """)
        conn.commit()
        print("Added bandwidth column.")

    update_sql = """
        UPDATE consensus_states
        SET bandwidth = ?
        WHERE fingerprint = ?
          AND consensus_time = ?
    """

    parsed = 0

    for path in CONSENSUS_ROOT.rglob("*"):
        if not path.is_file():
            continue

        print(f"Processing {path}")

        for text in process_file(path):
            rows = parse_consensus(
                text,
                source_name=str(path),
            )

            if rows:
                conn.executemany(
                    update_sql,
                    rows,
                )
                parsed += len(rows)

        conn.commit()

    missing = conn.execute("""
        SELECT COUNT(*)
        FROM consensus_states
        WHERE bandwidth IS NULL
        """).fetchone()[0]

    conn.close()

    print(f"\nParsed bandwidth entries: {parsed:,}")
    print(f"Rows still without bandwidth: {missing:,}")


if __name__ == "__main__":
    main()
