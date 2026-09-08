import sqlite3
from datetime import datetime, UTC
import warnings
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

"""
cid  name                    type     notnull  dflt_value  pk
---  ----------------------  -------  -------  ----------  --
0    id                      INTEGER  0                    0
1    fingerprint             TEXT     0                    0
2    ipv4_address            TEXT     0                    0
3    or_port                 INTEGER  0                    0
4    socks_port              INTEGER  0                    0
5    dir_port                INTEGER  0                    0
6    platform                TEXT     0                    0
7    protocols               TEXT     0                    0
8    published               INTEGER  0                    0
9    uptime                  REAL     0                    0
10   bandwidth_avg           REAL     0                    0
11   bandwidth_burst         REAL     0                    0
12   bandwidth_observed      REAL     0                    0
13   or_address              TEXT     0                    0
14   or_address_port         REAL     0                    0
15   allow_single_hop_exits  REAL     0                    0
16   hidden_service_dir      REAL     0                    0
17   hibernating             REAL     0                    0
18   caches_extra_info       REAL     0                    0
19   tunnelled_dir_server    REAL     0                    0
20   source_descriptor_file  TEXT     0                    0
21   flag_authority          INTEGER  0                    0
22   flag_bad_exit           INTEGER  0                    0
23   flag_exit               INTEGER  0                    0
24   flag_fast               INTEGER  0                    0
25   flag_guard              INTEGER  0                    0
26   flag_hs_dir             INTEGER  0                    0
27   flag_middle_only        INTEGER  0                    0
28   flag_no_ed_consensus    INTEGER  0                    0
29   flag_stable             INTEGER  0                    0
30   flag_stale_desc         INTEGER  0                    0
31   flag_running            INTEGER  0                    0
32   flag_valid              INTEGER  0                    0
33   flag_v2_dir             INTEGER  0                    0
34   exit_policy_rules       TEXT     0                    0
35   ipv6_policy_rules       TEXT     0                    0
36   rejected                INTEGER  0                    0
"""

conn = sqlite3.connect("corrected_joined.sqlite")
df = pd.read_sql("SELECT * FROM joined_dataset", conn)

print("read successful")

fp_map = df["fingerprint"].copy()  # keep index -> fingerprint for final export


# STEP 3: Drop identifier columns
id_cols = ["id", "fingerprint", "source_descriptor_file"]

# TODO: integrate them to `f`
todos = ["ipv4_address", "protocols", "exit_policy_rules", "ipv6_policy_rules"]
id_cols += todos

df = df.drop(columns=[c for c in id_cols if c in df.columns])
# print("remaining columns:", list(df.columns))


# STEP 4: Feature engineering
# ---------------------------
"""
Care for cols: 
- all booleans(reals in this case) from real to actual 0 and 1
- ipv4_address            
- platform
- protocols

WIP:
- exit policies are 
"""
f = pd.DataFrame(index=df.index)

# TODO: protocols, exit_policy_rules, ipv6_policy_rules, IPv4

# get year and month periods
dt = pd.to_datetime(df["published"], unit="s", utc=True)
print(type(dt))
print(dt.head())

f["period_year"] = dt.dt.year
f["period_month"] = dt.dt.month

# bandwidth encoding
for c in ["bandwidth_avg", "bandwidth_burst", "bandwidth_observed"]:
    f["log_" + c] = np.log1p(df[c])

# uptime
f["log_uptime"] = np.log1p(df["uptime"])


# groups for minor and platform
# df[platform] =>  Tor 0.3.3.0-alpha-dev on Linux

pattern = re.compile(r"^Tor\s+\d+\.(\d+)\.\d+\.\S+\s+on\s+(.+)$")


pattern = r"^Tor\s+\d+\.(\d+)\.\d+\.\S+\s+on\s+(.+)$"

f["minor"] = df["platform"].str.extract(pattern)[0].astype("Int64")
os_ = df["platform"].str.extract(pattern)[1]

# most popular platforms in db
plateforms = ["Linux", "FreeBSD", "OpenBSD", "Windows"]

for o in plateforms:
    f["os_" + o] = (os_ == o).astype(int)

# flags
flag_cols = [c for c in df.columns if c.startswith("flag_")]
f[flag_cols] = df[flag_cols]

# or port. the 2 most represented values are 443 and 9001
f["or_443"] = (df["or_port"] == 443).astype(int)
f["or_9001"] = (df["or_port"] == 9001).astype(int)


# boolean columns
bool_cols = [
    "allow_single_hop_exits",
    "hidden_service_dir",
    "hibernating",
    "caches_extra_info",
    "tunnelled_dir_server",
]
f[bool_cols] = (df[bool_cols] == 1).astype(int)

f["has_ipv6"] = (df["or_address"].str.len() > 0).astype(int)


f["label"] = df["rejected"].values  # is this correct??

print(f"{f.shape[1]-3} candidate features built")
print(f)

# filtering by period_year, period_month already done (from db)

# 5. Leakage check
# automatic rejection for flag_bad_exit.
feat_cols = [c for c in f.columns if c not in ("label", "period_year", "period_month")]
leak = []
print("Features columns:", feat_cols)
print("Len feature cols:", len(feat_cols))
for c in feat_cols:
    if set(f[c].dropna().unique()) <= {0, 1}:
        p0 = f.loc[f.label == 0, c].mean()
        p1 = f.loc[f.label == 1, c].mean()
        if p0 < 0.005 and p1 > 0.05:
            leak.append((c, round(p0, 4), round(p1, 4)))

print("Leakage suspects  (feature, P(=1|benign), P(=1|rejected)):")
for c, a, b in leak:
    print(f"   {c:20s}  benign={a}   rejected={b}")
leaky = [c for c, _, _ in leak]
feat_cols = [c for c in feat_cols if c not in leaky]
print("\nDropped:", leaky)
print("Features used for matching:", len(feat_cols))


for col in f:
    print("COL " + col + ": ", f[col].dtype)


# STEP 6. Encode and scale
X = f[feat_cols].fillna(f[feat_cols].median())
Xs = pd.DataFrame(StandardScaler().fit_transform(X), columns=feat_cols, index=f.index)
labels = f["label"]
strata = f[["period_year", "period_month"]]
Xs.describe().round(2).T[["mean", "std", "min", "max"]].head()


# STEP 7. k-Nearest Neighbour
K = 10


def match_propensity(Xs, labels, strata, k=K, threshold=0.2, replacement=True):
    # Compute the probability that a node is rejected using a LogisticRegression, save it into ps (propensity score)
    lr = LogisticRegression(max_iter=1000).fit(Xs.values, labels.values)
    print("Dataset columns", Xs.columns)
    print("Dataset shape", Xs.shape)
    print("Labels", labels.value_counts())

    print(
        "Prediction proba raw",
        lr.predict_proba(Xs.values).shape,
        lr.predict_proba(Xs.values),
    )
    print("Prediction proba for class 1", lr.predict_proba(Xs.values)[:, 1])

    ps = pd.Series(lr.predict_proba(Xs.values)[:, 1], index=Xs.index)
    out = []

    for (yr, mo), sub in strata.groupby(["period_year", "period_month"]):
        idx = sub.index
        lab = labels.loc[idx]
        # For every month and year, separate the propensity scores into benign/rejected
        c0 = ps.loc[idx][lab == 0]
        c1 = ps.loc[idx][lab == 1]

        print("Propensity for c0", c0)
        print("Propensity for c1", c1)

        if len(c1) == 0 or len(c0) < 1:
            continue

        if replacement:
            # WITH replacement: each case picks from the full benign pool independently
            kk = min(k, len(c0))
            # Train a k-nearest-neighbour model on the benign propensity scores
            nn = NearestNeighbors(n_neighbors=kk).fit(c0.values.reshape(-1, 1))
            # For each c1 sample, find the closest kk neighbours from c0
            dist, nbr = nn.kneighbors(c1.values.reshape(-1, 1))
            for qi, (ds, ns) in enumerate(zip(dist, nbr)):
                for d, n in zip(ds, ns):
                    if threshold and d > threshold:
                        continue
                    out.append(
                        {
                            "case_idx": c1.index[qi],
                            "control_idx": c0.index[n],
                            "ps_distance": d,
                            "year": yr,
                            "month": mo,
                        }
                    )
        else:
            # WITHOUT replacement: a benign relay is used at most once; remove it after picking
            avail = c0.copy()
            for case_idx, case_ps in c1.items():
                if len(avail) == 0:
                    break
                d = (avail - case_ps).abs()  # score gap to each remaining control
                if threshold:
                    d = d[d <= threshold]  # refuse poor matches
                chosen = d.sort_values().head(k)  # k nearest still-available controls
                for ctrl_idx, dist in chosen.items():
                    out.append(
                        {
                            "case_idx": case_idx,
                            "control_idx": ctrl_idx,
                            "ps_distance": dist,
                            "year": yr,
                            "month": mo,
                        }
                    )
                avail = avail.drop(chosen.index)  # <-- makes it without-replacement

    return pd.DataFrame(out), ps


matches_p, ps = match_propensity(Xs, labels, strata)
print(
    f"Propensity (threshold 0.2): {len(matches_p)} pairs | {matches_p.case_idx.nunique()} cases matched"
)
matches_p.head()


# STEP 8. threshold trade-off
rows = []
for cal in [None, 0.05, 0.02, 0.01, 0.005]:
    mm, _ = match_propensity(Xs, labels, strata, threshold=cal, replacement=False)
    if len(mm) == 0:
        rows.append((cal, 0, 0, np.nan))
        continue
    mc = mm.control_idx.values
    mk = mm.case_idx.unique()

    def smd(a, b):
        d = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        return 0.0 if d == 0 else (a.mean() - b.mean()) / d

    mean_smd = np.mean([abs(smd(Xs.loc[mk, c], Xs.loc[mc, c])) for c in feat_cols])
    rows.append(
        (
            cal,
            mm.case_idx.nunique(),
            round(mm.groupby("case_idx").size().mean(), 1),
            round(mean_smd, 3),
        )
    )
pd.DataFrame(rows, columns=["caliper", "cases_matched", "avg_controls", "mean_|SMD|"])


# STEP 9. Balance verification


def smd(a, b):
    d = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return 0.0 if d == 0 else (a.mean() - b.mean()) / d


CAL = 0.2
matches_final, _ = match_propensity(Xs, labels, strata, threshold=CAL)
cases = labels == 1
mc = matches_final.control_idx.values
mk = matches_final.case_idx.unique()

bal = pd.DataFrame(
    {
        "before": {c: smd(Xs.loc[cases, c], Xs.loc[~cases, c]) for c in feat_cols},
        "after": {c: smd(Xs.loc[mk, c], Xs.loc[mc, c]) for c in feat_cols},
    }
)
bal["abs_before"] = bal["before"].abs()
bal["abs_after"] = bal["after"].abs()
bal = bal.sort_values("abs_before", ascending=False)
print(
    f"mean |SMD|  before={bal.abs_before.mean():.3f}  after={bal.abs_after.mean():.3f}"
)
print(
    f"imbalanced (|SMD|>0.1)  before={int((bal.abs_before>0.1).sum())}  "
    f"after={int((bal.abs_after>0.1).sum())}"
)
bal[["before", "after"]].round(3)


# STEP 10.0. Visualisation
# TODO
# Love plot: |SMD| per feature, before vs after
fig, ax = plt.subplots(figsize=(7, 0.34 * len(bal) + 1))
y = np.arange(len(bal))
ax.scatter(bal.abs_before, y, label="before", color="#c0392b", zorder=3)
ax.scatter(
    bal.abs_after, y, label=f"after (threshold {CAL})", color="#2471a3", zorder=3
)
for yi, (b, a) in enumerate(zip(bal.abs_before, bal.abs_after)):
    ax.plot([b, a], [yi, yi], color="#bbb", zorder=1)
ax.axvline(0.1, ls="--", color="gray", lw=1)
ax.set_yticks(y)
ax.set_yticklabels(bal.index, fontsize=8)
ax.set_xlabel("|standardized mean difference|")
ax.set_title("Covariate balance (Love plot)")
ax.legend()
ax.invert_yaxis()
plt.tight_layout()
plt.show()


# STEP 10.1. Export control groups

out = matches_final.copy()
out["case_fingerprint"] = out["case_idx"].map(fp_map)
out["control_fingerprint"] = out["control_idx"].map(fp_map)
out = (
    out[["year", "month", "case_fingerprint", "control_fingerprint", "ps_distance"]]
    .sort_values(["year", "month", "case_fingerprint", "ps_distance"])
    .reset_index(drop=True)
)
out.to_csv("control_groups.csv", index=False)
print(f"exported {len(out)} case-control pairs -> control_groups.csv")
out.head(12)
