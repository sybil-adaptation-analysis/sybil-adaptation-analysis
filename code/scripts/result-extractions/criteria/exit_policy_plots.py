import pandas as pd
import matplotlib.pyplot as plt

from config import RESULTS_DIR, PLOTS_DIR


def comparison_plot(df, columns, labels, title, filename):
    rows = []

    for col, name in zip(columns, labels):
        rows.append(
            {
                "measure": name,
                "benign": df.loc[df.label == "benign", col].mean() * 100,
                "rejected": df.loc[df.label == "rejected", col].mean() * 100,
            }
        )

    p = pd.DataFrame(rows).set_index("measure")

    ax = p.plot(kind="bar", figsize=(9, 6))
    ax.set_title(title)
    ax.set_ylabel("Fingerprints (%)")
    ax.set_xlabel("")
    ax.legend(["Benign", "Rejected"])

    plt.xticks(rotation=25, ha="right")
    plt.tight_layout()
    plt.savefig(PLOTS_DIR / filename, format="pdf", bbox_inches="tight")
    plt.close()


def run():
    df = pd.read_csv(RESULTS_DIR / "exit_policy.csv")

    comparison_plot(
        df,
        [
            "ipv4_accepts_443",
            "ipv4_rejects_443",
            "ipv4_accepts_all_ports",
            "ipv4_rejects_all_ports",
        ],
        [
            "Accepts 443",
            "Rejects 443",
            "Accepts all",
            "Rejects all",
        ],
        "IPv4 Exit Policy Characteristics",
        "exit_policy_ipv4.pdf",
    )

    comparison_plot(
        df,
        [
            "ipv6_exists",
            "ipv6_accepts_443",
            "ipv6_rejects_443",
            "ipv6_accepts_all_ports",
            "ipv6_rejects_all_ports",
        ],
        [
            "IPv6 policy exists",
            "Accepts 443",
            "Rejects 443",
            "Accepts all",
            "Rejects all",
        ],
        "IPv6 Exit Policy Characteristics",
        "exit_policy_ipv6.pdf",
    )

    # IPv6 range counts
    tmp = df[df.ipv6_exists == 1]

    rows = []
    for label in ["benign", "rejected"]:
        g = tmp[tmp.label == label]
        rows.append(
            {
                "label": label,
                "Mean ranges": g.ipv6_range_count.mean(),
                "Median ranges": g.ipv6_range_count.median(),
            }
        )

    p = pd.DataFrame(rows).set_index("label").T
    ax = p.plot(kind="bar", figsize=(8, 5))

    ax.set_title("IPv6 Exit Policy Port Ranges")
    ax.set_ylabel("Number of ranges")
    ax.set_xlabel("")
    ax.legend(["Benign", "Rejected"])

    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(
        PLOTS_DIR / "exit_policy_ipv6_ranges.pdf",
        format="pdf",
        bbox_inches="tight",
    )
    plt.close()


if __name__ == "__main__":
    run()
