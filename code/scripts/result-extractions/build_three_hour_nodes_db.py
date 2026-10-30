import sqlite3
import pandas as pd

from config import DB_PATH, CONTROL_GROUPS_PATH, RESULTS_DIR

MIN_INTERVAL = int(2.5 * 3600)
MAX_INTERVAL = int(3.5 * 3600)

OUT_DB = RESULTS_DIR / "three_hour_nodes.sqlite"


def run():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    src = sqlite3.connect(DB_PATH)
    out = sqlite3.connect(OUT_DB)

    controls = (
        matching.groupby("control_fingerprint")["case_fingerprint"]
        .nunique()
        .reset_index(name="matched_cases")
    )

    src.execute("""
        CREATE TEMP TABLE controls (
            fingerprint TEXT PRIMARY KEY,
            matched_cases INTEGER
        )
    """)

    src.executemany(
        "INSERT INTO controls VALUES (?, ?)",
        controls.itertuples(index=False, name=None),
    )

    query = f"""
        WITH ordered AS (
            SELECT
                fingerprint,
                published,
                LAG(published) OVER (
                    PARTITION BY fingerprint
                    ORDER BY published
                ) AS previous_published
            FROM server_descriptors
        ),

        three_hour AS (
            SELECT
                fingerprint,
                COUNT(*) AS three_hour_interval_count,
                MIN(published) AS first_three_hour_publish,
                MAX(published) AS last_three_hour_publish
            FROM ordered
            WHERE published - previous_published
                  BETWEEN {MIN_INTERVAL} AND {MAX_INTERVAL}
            GROUP BY fingerprint
        ),

        rejected AS (
            SELECT
                fingerprint,
                MIN(year) AS rejection_year,
                MIN(month) AS rejection_month
            FROM rejected_fingerprints
            GROUP BY fingerprint
        )

        SELECT
            t.fingerprint,

            CASE
                WHEN r.fingerprint IS NOT NULL THEN 'rejected'
                WHEN c.fingerprint IS NOT NULL THEN 'control'
                ELSE 'other_benign'
            END AS status,

            t.three_hour_interval_count,
            t.first_three_hour_publish,
            t.last_three_hour_publish,

            CASE
                WHEN r.fingerprint IS NOT NULL THEN 1
                ELSE 0
            END AS rejected,

            r.rejection_year,
            r.rejection_month,

            CASE
                WHEN c.fingerprint IS NOT NULL THEN 1
                ELSE 0
            END AS is_control,

            COALESCE(c.matched_cases, 0) AS matched_cases

        FROM three_hour t

        LEFT JOIN rejected r
            ON r.fingerprint = t.fingerprint

        LEFT JOIN controls c
            ON c.fingerprint = t.fingerprint
    """

    df = pd.read_sql_query(query, src)

    df.to_sql(
        "three_hour_nodes",
        out,
        if_exists="replace",
        index=False,
    )

    out.executescript("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_3h_fingerprint
        ON three_hour_nodes(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_3h_status
        ON three_hour_nodes(status);

        CREATE INDEX IF NOT EXISTS idx_3h_rejected
        ON three_hour_nodes(rejected);

        CREATE INDEX IF NOT EXISTS idx_3h_control
        ON three_hour_nodes(is_control);

        CREATE INDEX IF NOT EXISTS idx_3h_count
        ON three_hour_nodes(three_hour_interval_count);
    """)

    out.commit()
    src.close()
    out.close()

    print(f"Saved {len(df):,} fingerprints to {OUT_DB}")


if __name__ == "__main__":
    run()
