from data_loader import (
    load_consensus_bandwidth,
    load_descriptor_bandwidth,
)

from plot_consensus_binned import plot_consensus_binned
from plot_descriptor_observed_binned import (
    plot_descriptor_observed_binned,
)


DB_PATH = "../../tor_network.sqlite"

def main():

    print("Loading consensus data...")
    consensus_df = load_consensus_bandwidth(
        DB_PATH,
        year=None,
    )

    print("Loading descriptor data...")
    descriptor_df = load_descriptor_bandwidth(
        DB_PATH,
        year=None,
    )

    # Binned plots
    plot_consensus_binned(consensus_df)
    plot_descriptor_observed_binned(descriptor_df)


if __name__ == "__main__":
    main()
