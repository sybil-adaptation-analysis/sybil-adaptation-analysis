import pandas as pd

df = pd.read_csv(
    "potentially_missed_restart_relays_ip_crosscheck.csv"
)

benign = df[
    df["is_rejected"] == False
].copy()

benign.to_csv(
    "potentially_missed_benign_only.csv",
    index=False,
)

print(
    f"Rows kept: {len(benign):,}"
)

print(
    f"Unique benign fingerprints: "
    f"{benign['candidate_fingerprint'].nunique():,}"
)
