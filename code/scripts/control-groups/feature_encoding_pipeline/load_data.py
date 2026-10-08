import sqlite3
import pandas as pd

DEFAULT_DB_PATH = "corrected_joined.sqlite"
DEFAULT_TABLE = "joined_dataset"


def load_data(db_path=DEFAULT_DB_PATH, table=DEFAULT_TABLE):
    with sqlite3.connect(db_path) as conn:
        # df = pd.read_sql(f"SELECT * FROM {table}", conn)
        df = pd.read_sql(f"SELECT * FROM {table} where period_year >= 2021", conn)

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
        "bandwidth_burst",
        "bandwidth_avg",
        "allow_single_hop_exits",  # bad in love plot
    ]

    # TODO: populate these features
    high_correlates = ["tunnelled_dir_server", "flag_bad_exit"]
    constants = ["os_Windows", "flag_valid", "flag_running", "flag_no_ed_consensus"]

    cols_to_drop = id_cols + todos + bad_cols + high_correlates + constants

    return df.drop(columns=[c for c in cols_to_drop if c in df.columns])
