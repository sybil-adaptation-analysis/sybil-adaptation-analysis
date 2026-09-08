import sqlite3
import warnings
import pandas as pd

'''
tables:
- descriptor_exit_policy_rules
cid  name             type     notnull  dflt_value  pk
---  ---------------  -------  -------  ----------  --
0    id               INTEGER  0                    1
1    fingerprint      TEXT     0                    0
2    descriptor_id    INTEGER  1                    0
3    rule_order       INTEGER  1                    0
4    action           INTEGER  1                    0
5    address_spec     TEXT     1                    0
6    port_spec_start  INTEGER  1                    0
7    port_spec_end    INTEGER  1                    0

- descriptor_ipv6_policy_rules
cid  name           type     notnull  dflt_value  pk
---  -------------  -------  -------  ----------  --
0    id             INTEGER  0                    1
1    descriptor_id  INTEGER  1                    0
2    fingerprint    TEXT     1                    0
3    action         INTEGER  1                    0
4    port_start     INTEGER  1                    0
5    port_end       INTEGER  1                    0

- rejected_fingerprints
cid  name         type     notnull  dflt_value  pk
---  -----------  -------  -------  ----------  --
0    id           INTEGER  0                    1
1    fingerprint  TEXT     0                    0
2    year         INTEGER  0                    0
3    month        INTEGER  0                    0

- server_descriptors
cid  name                    type     notnull  dflt_value  pk
---  ----------------------  -------  -------  ----------  --
0    id                      INTEGER  0                    1
1    fingerprint             TEXT     0                    0
2    ipv4_address            TEXT     0                    0
3    or_port                 INTEGER  0                    0
4    socks_port              INTEGER  0                    0
5    dir_port                INTEGER  0                    0
6    platform                TEXT     0                    0
7    protocols               TEXT     0                    0
8    published               INTEGER  0                    0
9    uptime                  INTEGER  0                    0
10   bandwidth_avg           INTEGER  0                    0
11   bandwidth_burst         INTEGER  0                    0
12   bandwidth_observed      INTEGER  0                    0
13   or_address              TEXT     0                    0
14   or_address_port         INTEGER  0                    0
15   allow_single_hop_exits  INTEGER  0                    0
16   hidden_service_dir      INTEGER  0                    0
17   hibernating             INTEGER  0                    0
18   caches_extra_info       INTEGER  0                    0
19   tunnelled_dir_server    INTEGER  0                    0
20   source_descriptor_file  TEXT     1                    0
<cid> flag_...

notes:
one server_descriptors.id can have multiple descriptor_exit_policy_rules and descriptor_ipv6_policy_rules entries
one fingerprint can have multiple server_descriptors.id


joins:
- join server_descriptors with descriptor_exit_policy_rules on descriptor_id
- join server_descriptors with descriptor_ipv6_policy_rules on descriptor_id
- join server_descriptors with rejected_fingerprints on fingerprint

'''
db_path = "../corrected_ultra_condensed.sqlite"
conn = sqlite3.connect(db_path)

server_descriptors = pd.read_sql("SELECT * FROM server_descriptors", conn)
rejected_fingerprints = pd.read_sql("SELECT * FROM rejected_fingerprints", conn)
descriptor_ipv6_policy_rules = pd.read_sql("SELECT * FROM descriptor_ipv6_policy_rules ORDER BY descriptor_id, id", conn)
descriptor_exit_policy_rules = pd.read_sql("SELECT * FROM descriptor_exit_policy_rules ORDER BY descriptor_id, rule_order", conn)

conn.close()

# Joins
# exit_policy_rules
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
        include_groups=False
    )
    .rename("exit_policy_rules")
    .reset_index()
)


# IPV6 rules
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
        include_groups=False
    )
    .rename("ipv6_policy_rules")
    .reset_index()
)

# rejected fingerprints
rejected = (
    rejected_fingerprints[["fingerprint"]]
    .drop_duplicates()
    .assign(rejected=1)
)


df = (
    server_descriptors
    .merge(
        ipv4_rules_grouped,
        left_on="id",
        right_on="descriptor_id",
        how="left",
    )
    .drop(columns="descriptor_id")
    .merge(
        ipv6_rules_grouped,
        left_on="id",
        right_on="descriptor_id",
        how="left",
    )
    .drop(columns="descriptor_id")
    .merge(
        rejected,
        on="fingerprint",
        how="left",
    )
)

df["rejected"] = df["rejected"].fillna(0).astype(int)

# save output so we dont need to run query everytime (for debug)
import json

df["exit_policy_rules"] = df["exit_policy_rules"].apply(json.dumps)
df["ipv6_policy_rules"] = df["ipv6_policy_rules"].apply(json.dumps)

conn = sqlite3.connect("corrected_joined.sqlite")
df.to_sql("joined_dataset", conn, if_exists="replace", index=False)
conn.close()
