import sqlite3
import pandas as pd

DEFAULT_DB_PATH = "corrected_joined.sqlite"
DEFAULT_TABLE = "joined_dataset"


def load_data(db_path=DEFAULT_DB_PATH, table=DEFAULT_TABLE):
    with sqlite3.connect(db_path) as conn:
        # df = pd.read_sql(f"SELECT * FROM {table}", conn)
        df = pd.read_sql(f"SELECT * FROM {table} where period_year = 2023", conn)

    print("read successful")

    fp_map = df["fingerprint"].copy()

    return df, fp_map


def drop_unused_columns(df):
    # Step 3
    id_cols = [
        "id",
        "fingerprint",
        "source_descriptor_file",
    ]

    todos = [
        "ipv4_address",
        # "log_bandwidth_observed",
        # "flag_valid",
        # "flag_running",
        # "protocols",
        # "exit_policy_rules",
        # "ipv6_policy_rules",
    ]

    bad_cols = [
        "log_bandwidth_burst",
        "log_bandwidth_avg",
    ]

    cols_to_drop = id_cols + todos + bad_cols

    return df.drop(columns=[c for c in cols_to_drop if c in df.columns])
