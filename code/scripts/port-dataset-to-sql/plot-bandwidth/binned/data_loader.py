import sqlite3
import pandas as pd


# normalize consesnsus valid_after and descriptor published as timestamp
def load_consensus_bandwidth(db_path, year=None):
    conn = sqlite3.connect(db_path)

    year_filter = ""
    params = []

    if year is not None:
        year_filter = "WHERE year = ?"
        params.append(year)

    query = f"""
        SELECT
            cr.fingerprint,
            cf.valid_after AS timestamp,
            cr.bandwidth
        FROM consensus_relays cr
        JOIN consensus_files cf
            ON cf.id = cr.consensus_file_id
        JOIN (
            SELECT DISTINCT fingerprint
            FROM rejected_fingerprints
            {year_filter}
        ) rf
            ON rf.fingerprint = cr.fingerprint
        WHERE cr.bandwidth IS NOT NULL
          AND cr.unmeasured = 0
        ORDER BY cr.fingerprint, cf.valid_after
    """
    # we want unmeansured=0, hence measured fingerprints

    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    df["timestamp"] = pd.to_datetime(df["timestamp"])

    return df


def load_descriptor_bandwidth(db_path, year=None):
    conn = sqlite3.connect(db_path)

    year_filter = ""
    params = []

    if year is not None:
        year_filter = "WHERE year = ?"
        params.append(year)

    query = f"""
        SELECT
            sd.fingerprint,
            sd.published AS timestamp,
            sd.bandwidth_observed
        FROM server_descriptors sd
        JOIN (
            SELECT DISTINCT fingerprint
            FROM rejected_fingerprints
            {year_filter}
        ) rf
            ON rf.fingerprint = sd.fingerprint
        WHERE sd.bandwidth_observed IS NOT NULL
        ORDER BY sd.fingerprint, sd.published
    """

    df = pd.read_sql_query(query, conn, params=params)
    conn.close()

    df["timestamp"] = pd.to_datetime(df["timestamp"])

    return df
