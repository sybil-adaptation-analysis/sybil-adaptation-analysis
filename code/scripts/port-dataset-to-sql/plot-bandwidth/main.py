from data_loader import (
    load_consensus_bandwidth,
    load_descriptor_bandwidth,
)

from plot_consensus_lifetime import plot_consensus_lifetime

from plot_descriptor_avg import plot_descriptor_avg
from plot_descriptor_burst import plot_descriptor_burst
from plot_descriptor_observed import plot_descriptor_observed
from plot_descriptor_combined import plot_descriptor_combined

DB_PATH = "../tor_network.sqlite"


def main():
    # Load once
    consensus = load_consensus_bandwidth(DB_PATH)
    descriptors = load_descriptor_bandwidth(DB_PATH)

    # Consensus
    plot_consensus_lifetime(consensus)

    # Descriptor plots
    # plot_descriptor_avg(descriptors)
    # plot_descriptor_burst(descriptors)
    plot_descriptor_observed(descriptors)

    # All three descriptor bandwidths together
    # plot_descriptor_combined(descriptors)


if __name__ == "__main__":
    main()
