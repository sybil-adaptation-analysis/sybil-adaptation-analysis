import argparse
import sqlite3

from pathlib import Path

from database import (
    create_tables,
    create_indexes,
)

from import_data import (
    import_descriptors,
    import_consensuses,
    import_rejected,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--phase",
        required=True,
        choices=[
            "descriptors",
            "finish",
        ],
    )

    parser.add_argument(
        "--descriptors",
    )

    parser.add_argument(
        "--consensuses",
    )

    parser.add_argument(
        "--rejected",
    )

    parser.add_argument(
        "--output",
        required=True,
    )

    args = parser.parse_args()

    output = Path(args.output)

    # ==========================
    # PHASE 1
    # Server descriptors
    # ==========================

    if args.phase == "descriptors":

        if output.exists():
            raise FileExistsError(f"{output} already exists")

        if not args.descriptors:
            raise ValueError("--descriptors is required " "for the descriptors phase")

        conn = sqlite3.connect(output)

        try:

            print("\nCreating database...")

            create_tables(conn)

            print("\nImporting full server descriptor dataset...")

            import_descriptors(
                conn,
                args.descriptors,
            )

            count = conn.execute("""
                SELECT COUNT(*)
                FROM staging_descriptors
            """).fetchone()[0]

            fps = conn.execute("""
                SELECT COUNT(DISTINCT fingerprint)
                FROM staging_descriptors
            """).fetchone()[0]

            exit_rules = conn.execute("""
                SELECT COUNT(*)
                FROM staging_exit_rules
            """).fetchone()[0]

            ipv6_rules = conn.execute("""
                SELECT COUNT(*)
                FROM staging_ipv6_rules
            """).fetchone()[0]

            print("\nDescriptor import complete.")

            print(f"Descriptors: {count:,}")
            print(f"Fingerprints: {fps:,}")
            print(f"IPv4 exit rules: {exit_rules:,}")
            print(f"IPv6 policy rules: {ipv6_rules:,}")

            print("\nThe source descriptor files can now " "be removed.")

        finally:
            conn.close()

    # ==========================
    # PHASE 2
    # Consensus + rejected
    # ==========================

    elif args.phase == "finish":

        if not output.exists():
            raise FileNotFoundError(
                f"{output} does not exist. " "Run the descriptors phase first."
            )

        if not args.consensuses:
            raise ValueError("--consensuses is required " "for the finish phase")

        if not args.rejected:
            raise ValueError("--rejected is required " "for the finish phase")

        conn = sqlite3.connect(output)

        try:

            descriptor_count = conn.execute("""
                SELECT COUNT(*)
                FROM staging_descriptors
            """).fetchone()[0]

            if descriptor_count == 0:
                raise RuntimeError(
                    "staging_descriptors is empty. "
                    "Descriptor import was not completed."
                )

            print(f"\nFound {descriptor_count:,} " "server descriptors.")

            print("\nImporting full consensus dataset...")

            import_consensuses(
                conn,
                args.consensuses,
            )

            print("\nImporting rejected fingerprints...")

            import_rejected(
                conn,
                args.rejected,
            )

            print("\nCreating indexes...")

            create_indexes(conn)

            print("\nFull dataset import complete.")

            consensus_count = conn.execute("""
                SELECT COUNT(*)
                FROM consensus_states
            """).fetchone()[0]

            consensus_fps = conn.execute("""
                SELECT COUNT(DISTINCT fingerprint)
                FROM consensus_states
            """).fetchone()[0]

            rejected_count = conn.execute("""
                SELECT COUNT(*)
                FROM rejected_fingerprints
            """).fetchone()[0]

            rejected_fps = conn.execute("""
                SELECT COUNT(DISTINCT fingerprint)
                FROM rejected_fingerprints
            """).fetchone()[0]

            print(f"Descriptors: {descriptor_count:,}")
            print(f"Consensus states: {consensus_count:,}")
            print(f"Consensus fingerprints: " f"{consensus_fps:,}")
            print(f"Rejected records: " f"{rejected_count:,}")
            print(f"Rejected fingerprints: " f"{rejected_fps:,}")

        finally:
            conn.close()


if __name__ == "__main__":
    main()
