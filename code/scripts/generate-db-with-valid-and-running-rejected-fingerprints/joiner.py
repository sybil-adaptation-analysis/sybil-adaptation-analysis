import json
import sqlite3
import pandas as pd


# ============================================================
# LOAD DATABASE
# ============================================================

db_path = "tor_2023_valid_running.db"

conn = sqlite3.connect(db_path)

server_descriptors = pd.read_sql(
    "SELECT * FROM server_descriptors",
    conn,
)

rejected_fingerprints = pd.read_sql(
    "SELECT * FROM rejected_fingerprints",
    conn,
)

descriptor_ipv6_policy_rules = pd.read_sql(
    """
    SELECT *
    FROM descriptor_ipv6_policy_rules
    ORDER BY descriptor_id, id
    """,
    conn,
)

descriptor_exit_policy_rules = pd.read_sql(
    """
    SELECT *
    FROM descriptor_exit_policy_rules
    ORDER BY descriptor_id, rule_order
    """,
    conn,
)

conn.close()


# ============================================================
# GROUP IPv4 EXIT POLICY RULES
# ============================================================

ipv4_rules_grouped = (
    descriptor_exit_policy_rules
    .groupby("descriptor_id", sort=False)
    .apply(
        lambda group: group[
            [
                "id",
                "fingerprint",
                "rule_order",
                "action",
                "address_spec",
                "port_spec_start",
                "port_spec_end",
            ]
        ].to_dict("records"),
        include_groups=False,
    )
    .rename("exit_policy_rules")
    .reset_index()
)


# ============================================================
# GROUP IPv6 POLICY RULES
# ============================================================

ipv6_rules_grouped = (
    descriptor_ipv6_policy_rules
    .groupby("descriptor_id", sort=False)
    .apply(
        lambda group: group[
            [
                "id",
                "fingerprint",
                "action",
                "port_start",
                "port_end",
            ]
        ].to_dict("records"),
        include_groups=False,
    )
    .rename("ipv6_policy_rules")
    .reset_index()
)


# ============================================================
# PREPARE REJECTED FINGERPRINT LABEL
#
# A fingerprint is rejected=1 if it appears ANYWHERE in the
# complete rejected-fingerprints dataset, regardless of when
# it was rejected.
# ============================================================

rejected = (
    rejected_fingerprints[["fingerprint"]]
    .drop_duplicates()
    .assign(rejected=1)
)


# ============================================================
# JOIN EVERYTHING
# ============================================================

df = (
    server_descriptors

    # IPv4 exit-policy rules
    .merge(
        ipv4_rules_grouped,
        left_on="id",
        right_on="descriptor_id",
        how="left",
    )
    .drop(columns="descriptor_id")

    # IPv6 policy rules
    .merge(
        ipv6_rules_grouped,
        left_on="id",
        right_on="descriptor_id",
        how="left",
    )
    .drop(columns="descriptor_id")

    # Ever-rejected fingerprint label
    .merge(
        rejected,
        on="fingerprint",
        how="left",
    )
)


df["rejected"] = (
    df["rejected"]
    .fillna(0)
    .astype(int)
)


# ============================================================
# OPTIONAL: DERIVE YEAR / MONTH FROM CONSENSUS SNAPSHOT
# ============================================================

consensus_dt = pd.to_datetime(
    df["consensus_time"],
    unit="s",
    utc=True,
)

df["period_year"] = consensus_dt.dt.year.astype(int)
df["period_month"] = consensus_dt.dt.month.astype(int)


# ============================================================
# SERIALIZE POLICY RULES
# ============================================================

df["exit_policy_rules"] = df["exit_policy_rules"].apply(
    lambda x: json.dumps(x)
    if isinstance(x, list)
    else json.dumps([])
)

df["ipv6_policy_rules"] = df["ipv6_policy_rules"].apply(
    lambda x: json.dumps(x)
    if isinstance(x, list)
    else json.dumps([])
)


# ============================================================
# SAVE JOINED DATASET
# ============================================================

output_db = "tor_2023_joined.sqlite"

conn = sqlite3.connect(output_db)

df.to_sql(
    "joined_dataset",
    conn,
    if_exists="replace",
    index=False,
)

conn.close()


# ============================================================
# VALIDATION / SUMMARY
# ============================================================

print(f"Rows: {len(df):,}")
print(f"Fingerprints: {df['fingerprint'].nunique():,}")

print(
    f"Rejected rows: "
    f"{df['rejected'].sum():,}"
)

print(
    f"Rejected fingerprints: "
    f"{df.loc[df['rejected'] == 1, 'fingerprint'].nunique():,}"
)

print(
    f"Non-rejected fingerprints: "
    f"{df.loc[df['rejected'] == 0, 'fingerprint'].nunique():,}"
)

print(f"Saved to: {output_db}")
