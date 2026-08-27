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
        "--descriptors",
        required=True,
    )

    parser.add_argument(
        "--consensuses",
        required=True,
    )

    parser.add_argument(
        "--rejected",
        required=True,
    )

    parser.add_argument(
        "--output",
        required=True,
    )

    args = parser.parse_args()


    output = Path(args.output)

    if output.exists():

        raise FileExistsError(
            f"{output} already exists"
        )


    conn = sqlite3.connect(
        output
    )

    try:

        create_tables(conn)

        print(
            "\nImporting server descriptors..."
        )

        import_descriptors(
            conn,
            args.descriptors,
        )


        print(
            "\nImporting consensuses..."
        )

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


        print(
            "\nCreating indexes..."
        )

        create_indexes(conn)


        print(
            "\nCondensing dataset..."
        )

        condense_database(conn)


        print("\nDone.")

        count = conn.execute(
            """
            SELECT COUNT(*)
            FROM server_descriptors
            """
        ).fetchone()[0]

        fps = conn.execute(
            """
            SELECT COUNT(
                DISTINCT fingerprint
            )
            FROM server_descriptors
            """
        ).fetchone()[0]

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
