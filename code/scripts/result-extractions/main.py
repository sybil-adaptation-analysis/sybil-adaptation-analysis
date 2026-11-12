from criteria import asn
from criteria import churn

# from criteria import protocols
# from criteria import roles
# from criteria import flags
# from criteria import publishing_rate
# from criteria import ipv6_firewall


def main():
    print("=== Key Criteria Analysis ===")

    # asn.run()

    # churn.run()
    # from criteria import churn_plots
    # churn_plots.run()

    # protocol diversity
    from criteria import protocols
    from criteria import protocols_plots

    # protocols.run()
    # protocols_plots.run()

    # roles.run()
    # flags.run()
    from criteria import role_transitions
    from criteria import role_flags_plots

    # role_flags_plots.run()

    # role_transitions.run()
    # role_flags_plots.run()
    from criteria import descriptor_publishing
    from criteria import descriptor_publishing_plots

    # descriptor_publishing.run()
    # descriptor_publishing_plots.run()

    # publishing_rate.run()
    # ipv6_firewall.run()

    from criteria import individual_bandwidth_comparision

    # individual_bandwidth_comparision.run()
    from criteria import (
        summary_bandwidth_avg_hour_grid,
        summary_bandwidth_burst_hour_grid,
        summary_bandwidth_observed_hour_grid,
        # summary_consensus_bandwidth,
    )

    # summary_bandwidth_avg_hour_grid.run()
    # summary_bandwidth_burst_hour_grid.run()
    # summary_bandwidth_observed_hour_grid.run()
    # summary_consensus_bandwidth.run()

    from criteria import or_port_usage

    # or_port_usage.run()

    from criteria import exit_policy, exit_policy_plots

    # exit_policy.run()
    # exit_policy_plots.run()

    from criteria import three_hour_restart_lifetime

    #    three_hour_restart_lifetime.run()

    from criteria import three_hour_restart_rej_and_ctrl

    # three_hour_restart_rej_and_ctrl.run()

    from criteria import bandwith_values

    # bandwith_values.run()
    from criteria import avg_burst_max_advert

    # avg_burst_max_advert.run()

    from criteria import bandwidth_2pow30_changes

    # bandwidth_2pow30_changes.run()

    from criteria import corrected_descriptor_3h_bandwidth_first_24h

    # corrected_descriptor_3h_bandwidth_first_24h.run()
    ## ADD for other reject+pairing than 3h descriptor ones

    from criteria import uncommon_exit_ports

    # uncommon_exit_ports.run()
    from criteria import first40h_restarts

    # first40h_restarts.run()
    from criteria import three_hour_first40h_restarts

    # three_hour_first40h_restarts.run()

    from criteria import restart_synchronisation_combined

    # restart_synchronisation_combined.run()

    from criteria import restart_batches_generate

    # restart_batches_generate.run()

    from criteria import relative_restart_groups

    # relative_restart_groups.run()

    print("\nDone.")


if __name__ == "__main__":
    main()
