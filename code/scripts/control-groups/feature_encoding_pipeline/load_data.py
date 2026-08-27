import sqlite3
import pandas as pd


DEFAULT_DB_PATH = "corrected_joined.sqlite"
DEFAULT_TABLE = "joined_dataset"


def load_data(db_path=DEFAULT_DB_PATH, table=DEFAULT_TABLE):
    """
    Load the joined dataset from SQLite and keep a fingerprint map
    for the final export.
    """
    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql(f"SELECT * FROM {table}", conn)

    print("read successful")

    fp_map = df["fingerprint"].copy()

    return df, fp_map


def drop_unused_columns(df):
    """
    Drop identifier columns and columns that are not yet encoded as features.

    This reproduces STEP 3 of the original script.
    """
    id_cols = [
        "id",
        "fingerprint",
        "source_descriptor_file",
    ]

    # TODO: test with removal of features: flag_valid and flag_is_running
    todos = [
        "ipv4_address",
        #"flag_valid", 
        #"flag_running",
        #"protocols",
        #"exit_policy_rules",
        #"ipv6_policy_rules",
    ]

    cols_to_drop = id_cols + todos

    return df.drop(columns=[c for c in cols_to_drop if c in df.columns])
