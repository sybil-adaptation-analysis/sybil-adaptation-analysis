# TODO:
- debug validity of cg on a smaller population; decide the percentage of reusability among control groups (or if they stay exclusive).

# Done:
- feature engineered `protocols`
- feature engineered `exit_policy_rules`
- feature engineered `ipv6_policy_rules`
- histogram (by day/month) for rejected nodes (show how long theyve been active before removal) + picture per histogram time unit
- visualisation for cg.
    -  PCA and t-SNE for m-D to 2D 

- "BadExit" if the router is believed to be useless as an exit node
             (because its ISP censors it, because it is behind a restrictive
             proxy, or for some similar reason).

# Testings
- removed `ipv4` and `log_bandwidth_observed` 
