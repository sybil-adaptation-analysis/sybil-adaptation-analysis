import numpy as np
import pandas as pd
import json

PLATFORMS = ["Linux", "FreeBSD", "OpenBSD", "Windows"]  # is constant

PLATFORM_PATTERN = r"^Tor\s+\d+\.(\d+)\.\d+\.\S+\s+on\s+(.+)$"

BOOL_COLS = [
    # "allow_single_hop_exits",
    "hidden_service_dir",
    "hibernating",
    "caches_extra_info",
    "tunnelled_dir_server",
]

BANDWIDTH_COLS = [
    # "bandwidth_avg",
    # "bandwidth_burst",
    "bandwidth_observed",
]

PROTOCOL_COLS = [
    # "Link",
    # "Circuit", # only there due to old descriptors with this protocol.
    # "LinkAuth", # high correlation with many other protos
    "Relay",
    "DirCache",
    "HSDir",
    "HSIntro",
    "HSRend",
    "Desc",
    "Microdesc",  # high corr
    "Cons",  # high corr
    "Padding",
    "FlowCtrl",
    "Conflux",
]


def highest_protocol_version(version_spec):
    highest = 0
    for part in version_spec.split(","):
        if "-" in part:
            _, end = part.split("-", 1)
            version = int(end)
        else:
            version = int(part)

        highest = max(highest, version)

    return highest


def add_protocol_features(df, f):
    # initialise every protocol feature to 0
    for proto in PROTOCOL_COLS:
        f["proto_" + proto] = 0

    for idx, value in df["protocols"].items():
        if pd.isna(value):
            continue

        protocols = value.split()

        # old protocol format, e.g.:
        # "Link 1 2 Circuit 1"
        if "=" not in value:
            i = 0

            while i < len(protocols):
                name = protocols[i]
                i += 1

                versions = []

                while i < len(protocols) and protocols[i].isdigit():
                    versions.append(int(protocols[i]))
                    i += 1

                column = "proto_" + name

                if column in f.columns and versions:
                    f.loc[idx, column] = max(versions)

            continue

        # new protocol format
        for protocol in protocols:
            # check for potential error
            if "=" not in protocol:
                continue

            name, versions = protocol.split("=", 1)
            column = "proto_" + name
            if column not in f.columns:
                continue

            f.loc[idx, column] = highest_protocol_version(versions)

    return f


def has_accept_rule(rules):
    if pd.isna(rules) or rules == "NaN":
        return 0

    rules = json.loads(rules)
    for rule in rules:
        if rule["action"] == 1:
            return 1

    return 0


def parse_exit_policy_rules(rules):
    if pd.isna(rules) or rules == "NaN":
        return []

    return json.loads(rules)


def count_accept_rules(rules):
    rules = parse_exit_policy_rules(rules)

    return sum(1 for rule in rules if rule["action"] == 1)


def count_reject_rules(rules):
    rules = parse_exit_policy_rules(rules)

    return sum(1 for rule in rules if rule["action"] == 0)


def accepts_all_ports(rules):
    rules = parse_exit_policy_rules(rules)

    for rule in rules:
        if (
            rule["action"] == 1
            and rule["port_spec_start"] == 1
            and rule["port_spec_end"] == 65535
        ):
            return 1

    return 0


def build_features(df):
    # this reproduces STEP 4 of the original script.
    f = pd.DataFrame(index=df.index)

    # - protocols
    # check highest accepted version per protocol
    f = add_protocol_features(df, f)

    # - exit_policy_rule_has_accept
    # - exit_policy_rules
    # - has action = 1 (accepts)
    # f["exit_policy_rule_has_accept"] = df["exit_policy_rules"].apply(has_accept_rule) # has strong correlation
    # TODO: could derive:
    # - exit_policy_rule_count

    # - exit_policy_accept_rule_count
    f["exit_policy_accept_rule_count"] = df["exit_policy_rules"].apply(
        count_accept_rules
    )

    # - exit_policy_reject_rule_count
    f["exit_policy_reject_rule_count"] = df["exit_policy_rules"].apply(
        count_reject_rules
    )

    # - exit_policy_accepts_all_ports
    f["exit_policy_accepts_all_ports"] = df["exit_policy_rules"].apply(
        accepts_all_ports
    )

    # - ipv6_policy_rules
    # - does it have one (is it not 'NaN')
    # f["has_ipv6_policy_rule"] = (df["ipv6_policy_rules"] != "NaN").astype(int) # this is a constant feature

    # TODO:
    # - IPv4 address
    # check country + ASN using `geolite`  or `pyasn`
    # could lead to probs in the k-neighbouring

    # Period from UNIX publication timestamp.
    dt = pd.to_datetime(df["published"], unit="s", utc=True)
    print(type(dt))
    print(dt.head())

    f["period_year"] = dt.dt.year
    f["period_month"] = dt.dt.month

    # Bandwidth encoding.
    for column in BANDWIDTH_COLS:
        f["log_" + column] = np.log1p(df[column])

    # Add average-versus-observed bandwidth feature
    # f["advertised-versus-observed"] = df["bandwidth_avg"] - df["bandwidth_observed"]

    # Uptime encoding.
    f["log_uptime"] = np.log1p(df["uptime"])

    # Tor minor version and operating system.
    extracted = df["platform"].str.extract(PLATFORM_PATTERN)
    f["minor"] = extracted[0].astype("Int64")
    os_ = extracted[1]

    for platform in PLATFORMS:
        f["os_" + platform] = (os_ == platform).astype(int)

    # Consensus flags.
    flag_cols = [c for c in df.columns if c.startswith("flag_")]
    f[flag_cols] = df[flag_cols]

    # Most common OR ports.
    f["or_443"] = (df["or_port"] == 443).astype(int)
    f["or_9001"] = (df["or_port"] == 9001).astype(int)

    # Boolean descriptor fields.
    f[BOOL_COLS] = (df[BOOL_COLS] == 1).astype(int)

    # IPv6 presence.
    f["has_ipv6"] = (df["or_address"].str.len() > 0).astype(int)

    # Outcome label.
    f["label"] = df["rejected"].values

    print(f"{f.shape[1] - 3} candidate features built")
    print(f)

    return f
