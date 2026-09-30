import argparse
import sqlite3

from pathlib import Path

from database import (
    create_tables,
    create_indexes,
    condense_database,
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
        help=(
            "'descriptors': create database and import server descriptors. "
            "'finish': import consensuses/rejected fingerprints and condense."
        ),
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

    # ================= #
    # PHASE 1           #
    # SERVER DESCRIPTORS
    # ================= #

    if args.phase == "descriptors":

        if output.exists():
            raise FileExistsError(
                f"{output} already exists"
            )

        if not args.descriptors:
            raise ValueError(
                "--descriptors is required "
                "for the descriptors phase"
            )

        conn = sqlite3.connect(output)

        try:

            print("\nCreating database...")

            create_tables(conn)

            print("\nImporting server descriptors...")

            import_descriptors(
                conn,
                args.descriptors,
            )

            count = conn.execute("""
                SELECT COUNT(*)
                FROM staging_descriptors
                """).fetchone()[0]

            fps = conn.execute("""
                SELECT COUNT(
                    DISTINCT fingerprint
                )
                FROM staging_descriptors
                """).fetchone()[0]

            print("\nDescriptor import complete.")
            print(
                f"Staging descriptors: {count:,}"
            )
            print(
                f"Fingerprints: {fps:,}"
            )

            print(
                "\nThe source descriptor files can "
                "now be removed."
            )

        finally:
            conn.close()

    # ================= #
    # PHASE 2           #
    # CONSENSUS + FINISH
    # ================= #

    elif args.phase == "finish":

        if not output.exists():
            raise FileNotFoundError(
                f"{output} does not exist. "
                "Run the descriptors phase first."
            )

        if not args.consensuses:
            raise ValueError(
                "--consensuses is required "
                "for the finish phase"
            )

        if not args.rejected:
            raise ValueError(
                "--rejected is required "
                "for the finish phase"
            )

        conn = sqlite3.connect(output)

        try:

            # Make sure phase 1 actually imported
            # descriptor data.
            descriptor_count = conn.execute("""
                SELECT COUNT(*)
                FROM staging_descriptors
                """).fetchone()[0]

            if descriptor_count == 0:
                raise RuntimeError(
                    "staging_descriptors is empty. "
                    "Descriptor import was not completed."
                )

            print(
                f"\nFound {descriptor_count:,} "
                "staging descriptors."
            )

            print("\nImporting consensuses...")

            import_consensuses(
                conn,
                args.consensuses,
            )

            print(
                "\nImporting rejected fingerprints..."
            )

            import_rejected(
                conn,
                args.rejected,
            )

            print("\nCreating indexes...")

            create_indexes(conn)

            print("\nCondensing dataset...")

            condense_database(conn)

            print("\nDone.")

            count = conn.execute("""
                SELECT COUNT(*)
                FROM server_descriptors
                """).fetchone()[0]

            fps = conn.execute("""
                SELECT COUNT(
                    DISTINCT fingerprint
                )
                FROM server_descriptors
                """).fetchone()[0]

            print(
                f"Descriptors: {count:,}"
            )

            print(
                f"Fingerprints: {fps:,}"
            )

        finally:
            conn.close()


if __name__ == "__main__":
    main()
