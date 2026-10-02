# Control groups

## dataset:
2020 - 2026: seems stable. (2020-2026-5k)

2018 - 2026: looks good with no reuse as well.
this set still has some pretty correlating features, 
but the love plots (with and w/out reuse) look stable.


# Adversarial analyss
## key criterias
- ASNs: get stats per country
- churn rate: `captures the rate of relays joining and leaving the network from one consensus to the next (that is, within one hour).`
    - how often does a node appear/dissapear from the hourly consensuses.
    - interesting on individual, as well as global / groups (per year)
- how diverse protocol usage is
- Frequency of role transitions
    - How consistently a node serves the same role (guard, middle, exit)
    - Time spent in each role category
    - How often a node has multiple flags (e.g., exit + guard)
- descriptor publishing rates

script still in progress...
