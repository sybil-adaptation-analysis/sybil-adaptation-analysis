import pandas as pd

INPUT = "control_groups_2018-2026.csv"
OUTPUT = "control_groups_2018-2026_min5.csv"

df = pd.read_csv(INPUT)

group_cols = ["year", "month", "case_fingerprint"]

# Count how many controls each rejected node has
n_controls = df.groupby(group_cols)["control_fingerprint"].transform("count")

# Remove ALL lines for rejected nodes with fewer than 5 controls
df_filtered = df[n_controls >= 5]

# Keeps original columns:
# year, month, case_fingerprint, control_fingerprint, ps_distance
df_filtered.to_csv(OUTPUT, index=False)

print(f"Before: {len(df):,} rows")
print(f"After:  {len(df_filtered):,} rows")
print(f"Removed: {len(df) - len(df_filtered):,} rows")
