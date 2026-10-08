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

---
# advisor notes: 
## keys:
for ASNs get the prefixes, see if slash /24 /16.

try to use strings (any string from the consensus/descriptor) as keys:

ipv6 firewall rules

flags:
- frequency 
- role:
	if node stayed in a specific role. for example entry node/ exit node
	linked by the role they stayed in.


how to plots / gather the result form that:
- histogram per control group and per rej gourp
compare by key value
case by case

## Writing for thesis
write what I am developping: what did I bring that was new to the table compared to sybilhunter
easyer for the readers to appreciate the work

table: what sybil hunter does vs what I do
acknoledge contrast and show waht value added

highlight added value on top whats already there

how is this diff from sybhunter
