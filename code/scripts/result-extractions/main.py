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
    descriptor_publishing_plots.run()

    # publishing_rate.run()
    # ipv6_firewall.run()

    print("\nDone.")


if __name__ == "__main__":
    main()
