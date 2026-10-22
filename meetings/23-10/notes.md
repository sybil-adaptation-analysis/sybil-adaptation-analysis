TODO:
check for criterion: (ordered by priority)
    - "bandwidth" (and other bandwidths)
    - "port 443"
    - exit policy (ipv4 ipv6)
    - ASN prefix / country

---
investigate results regarding descriptor publishings (spike at 3 hours):
from Tor project descriptor puiblishing: https://tpo.pages.torproject.net/core/torspec/dir-spec/uploading-relay-documents.html

ORs SHOULD generate a new server descriptor if:
      - Its uptime is less than 24h and bandwidth has changed by a factor of 2
        from the last time a descriptor was generated, and at least a given
        interval of time (3 hours by default) has passed since then.


plan:
check the actual uptime and bandwidth changes (flows into bandwidth criterion as we will see)
investigate whether those ~3 h publications correspond to relays that are young and experiencing large bandwidth changes

from rejected relays with uptime <=24h
    get their bandwifth evolution (plot the evolution of their bandwidths)
        plot all 3 bandwidths found ion descriptor
        also plot their bandwidth observed in the consensuses
    compare/plot against the bws of their control.

descriptor bandwidths are in bytes/s, while consensus Bandwidth values are in kilobytes/s, so convert descriptor values by /1000

db I work with, I forgot to retrieve the bw in the consensus table, so currentlty no access to consensus bandwidth, so we will do without for now.
- Added `bandwidth` to consensus table
```
SELECT *
FROM consensus_states
WHERE bandwidth IS NULL;
```
    - only one FP didnt parse a consensus bw: 03507D9766D31F6C3756DC913DB82C1AB2E7F4F1 so I replace Null with 0
```
UPDATE consensus_states
SET bandwidth = 0
WHERE bandwidth IS NULL;
```

Generated plot per (rejected, control group).
- usefull if I want to show some interesting candidates that explicitely show interesting behaviour (might be usefuil for presentation)
they look a bit scuffed but maybe I can find a good one (still havent found one.)

for consensus: normal control - rej matching

aggregation:
1. For each rejected case:
      calculate its own hourly trajectory

2. For that case's controls:
      calculate the median control trajectory

3. Across all cases:
      median of rejected trajectories
      median of matched-control trajectories

answers question:
during the first 48 hours of young rejected relays, how does this bandwidth measurement typically evolve compared with their matched benign controls

median + IQR, due to large outliers

the graphs look horrible for descriptor bws

however, it is readable for consensus bw

so look into what they actually mean
`
Estimated bandwidth for this router, in bytes per second. 
The "average" bandwidth is the volume per second that the OR is willing to sustain over long periods; 
the "burst" bandwidth is the volume that the OR is willing to sustain in very short intervals. 
The "observed" value is an estimate of the capacity this relay can handle. 
The relay remembers the max bandwidth sustained output over any ten second period in the past 5 days, 
and another sustained input. The "observed" value is the lesser of these two numbers.
`
the bw is therefore mostly arbitrarily set.

Side notes from past observations:
see: 18-09/bandwidth-debugging.md
tldr for rejected: 
for avg and burst: a lot allocate the maximum: 1073741824
    huge point mass at `2^30`
for observed: a lot at 0.



# port 443
OR port 443 is the OR listening port
other is: exit traffic to destination port 443

the amount of OR port 443 and other popular ports in % across rej and ctrl
among rejected fingerprints and their matched control fingerprints, which OR listening ports are most common
retrieves each fingerprint's latest descriptor

some plots show some interesting stuff (ex port 9001)


# exit policies
iFor IPv4:
- accept/reject rule counts
- whether policy contains accept *:* / reject *:*
- whether port 443 is accepted/rejected by any rule
For IPv6:
- whether an IPv6 policy exists
- whether its action is accept or reject
- whether port 443 is included
- whether all ports (1–65535) are covered

```
EXIT POLICY ANALYSIS
====================

PERCENTAGES
-----------
ipv4_exists                    benign= 100.00%  rejected= 100.00%  diff=  +0.00
ipv4_accepts_443               benign=  24.29%  rejected=  24.89%  diff=  +0.60
ipv4_rejects_443               benign= 100.00%  rejected= 100.00%  diff=  +0.00
ipv4_accepts_all_ports         benign=   9.25%  rejected=   3.83%  diff=  -5.42
ipv4_rejects_all_ports         benign= 100.00%  rejected= 100.00%  diff=  +0.00
ipv6_exists                    benign=  10.88%  rejected=   4.10%  diff=  -6.79
ipv6_accepts_443               benign=   7.73%  rejected=   3.33%  diff=  -4.40
ipv6_rejects_443               benign=   0.00%  rejected=   0.00%  diff=  +0.00
ipv6_accepts_all_ports         benign=   0.97%  rejected=   0.09%  diff=  -0.88
ipv6_rejects_all_ports         benign=   0.00%  rejected=   0.00%  diff=  +0.00

```

benign 
    accept more often `all_ports`
    have more often ipv6 rules
    accept more often port ipv6 443 (actually the diff is not -4.4 as 4.4 is based on all and not based on from the 10.88 / 4.10 that have ipv6 ruling)
        -> from this we deduce that rejceted that have ipv6 rulings are actually more likely to accept 443.
        -> ~70% of benigns with ipv6 ruling accept 443, ~80% (after calc: 71.05% and 81.22%)

