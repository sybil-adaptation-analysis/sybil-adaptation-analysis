import matplotlib.pyplot as plt
import numpy as np

# Data
metrics = [
    "Restart percentage",
    "Mean restarts",
    "Median restarts",
    "Mean lifetime days",
    "Median lifetime days",
]

rejected = [76.71, 6.86, 2.00, 63.77, 1.54]
controls = [82.07, 61.17, 11.00, 511.84, 252.21]

x = np.arange(len(metrics))
width = 0.35

fig, ax = plt.subplots(figsize=(10, 6))

bars1 = ax.bar(
    x - width / 2,
    rejected,
    width,
    label="Rejected (3h)"
)

bars2 = ax.bar(
    x + width / 2,
    controls,
    width,
    label="Matched controls"
)

ax.set_title("Rejected vs Matched Controls")
ax.set_ylabel("Value")
ax.set_xticks(x)
ax.set_xticklabels(metrics, rotation=20, ha="right")
ax.legend()

ax.bar_label(bars1, fmt="%.2f", padding=3)
ax.bar_label(bars2, fmt="%.2f", padding=3)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

fig.tight_layout()

# Save as PDF
fig.savefig("relay_comparison.pdf", format="pdf", bbox_inches="tight")
plt.close(fig)
