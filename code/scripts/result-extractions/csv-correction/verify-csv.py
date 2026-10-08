import pandas as pd

df = pd.read_csv("control_groups_2018-2026.csv")

counts = (
    df.groupby(["year", "month", "case_fingerprint"])
    .size()
    .reset_index(name="n_controls")
)

print(counts[counts["n_controls"] < 7].to_string(index=False))
