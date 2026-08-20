import sqlite3

import matplotlib.pyplot as plt
import pandas as pd


DB_PATH = "corrected_joined.sqlite"
TABLE = "joined_dataset"


def load_rejected_lifetimes(db_path):
    conn = sqlite3.connect(db_path)

    query = f"""
        SELECT
            fingerprint,
            MIN(published) AS first_published,
            MAX(published) AS last_published,
            COUNT(*) AS descriptor_count
        FROM {TABLE}
        WHERE rejected = 1
          AND published IS NOT NULL
        GROUP BY fingerprint
    """

    df = pd.read_sql(query, conn)
    conn.close()

    return df


def calculate_lifetimes(df):
    # published is stored as UNIX timestamp in seconds
    df["lifetime_seconds"] = (
        df["last_published"]
        - df["first_published"]
    )

    df["lifetime_days"] = (
        df["lifetime_seconds"]
        / (60 * 60 * 24)
    )
    
    df["lifetime_months"] = (
        df["lifetime_days"] / 30.44
    )

    return df


def plot_histogram(df, unit="days"):
    plt.figure(figsize=(10, 6))

    if unit == "days": 
        plt.hist(
            df["lifetime_days"],
            bins=50,
            edgecolor="black",
        )

        plt.xlabel("Observed lifetime before removal (days)")
        plt.ylabel("Number of rejected relays")
        plt.title(
            "Observed lifetime of rejected Tor relays"
        )

        plt.tight_layout()
        plt.show()

    if unit == "months":
        plt.hist(
            df["lifetime_months"],
            bins=50,
            edgecolor="black",
        )

        plt.xlabel("Observed lifetime before removal (months)")
        plt.ylabel("Number of rejected relays")
        plt.title(
            "Observed lifetime of rejected Tor relays"
        )

        plt.tight_layout()
        plt.show()
        


def print_statistics(df):
    print(f"Rejected fingerprints: {len(df)}")

    print(
        "\nLifetime statistics in days:"
    )

    print(
        df["lifetime_days"]
        .describe()
        .round(2)
    )


def main():
    df = load_rejected_lifetimes(DB_PATH)

    df = calculate_lifetimes(df)

    print_statistics(df)

    plot_histogram(df, "days")
    plot_histogram(df, "months")


if __name__ == "__main__":
    main()
