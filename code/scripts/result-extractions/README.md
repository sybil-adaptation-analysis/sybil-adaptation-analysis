# Goal
from control groups, extract key criterias for adversarial analysis.

## Requirements
- control group CSV
    - contains malicious FP + 7 control relays (with no reuse!)
- Full dataset / database, to extract as precise information as needed.

### control group csv verification
some rejecteds had <5 control pairs. Only keep FPs with 5 or more controls (default k=7).
```
python3 correct-control-csv.py
Before: 69,733 rows
After:  69,561 rows
Removed: 172 rows

-> corrected csv: control_groups_2018-2026_min5.csv
```
Quite a few corrections, so starting csv was already quite good.
meaning that the plots on the control groups are not biased and reflect 
something really close to the csv we are working with now.


## Key criterias
- ASN:
    - get stats by country
    - prefix
- churn rate: `captures the rate of relays joining and leaving the network from one consensus to the next (that is, within one hour).`
    - how often does a node appear/dissapear from the hourly consensuses.
    - interesting on individual, as well as global / groups (per year)
- how diverse protocol usage is
- Frequency of role transitions
    - How consistently a node serves the same role (guard, middle, exit)
    - Time spent in each role category
    - How often a node has multiple flags (e.g., exit + guard)
    - see if node stayed in a specific role: ex. entry / exit node
        - linked by the role they stayed in
- general flags: 
    - frequency of flags
- descriptor publishing rates
- ipv6 firewalls

## Visualisation
- Histogram oer control group and per rej group
- compare by value (X-axis could be the values, 2 cols per value [rejected vs benign])
- case by case depending on the results and return type of the results.


# Full dataset:
## result of full dataset import
```
74,700 consensus files processed

Importing rejected fingerprints...

Creating indexes...

Full dataset import complete.
Descriptors: 50,593,873
Consensus states: 540,801,421
Consensus fingerprints: 170,442
Rejected records: 18,358
Rejected fingerprints: 18,116
```
## result of fingerprtins in consensuses per year
```
SELECT
    strftime('%Y', consensus_time, 'unixepoch') AS year,
    COUNT(*) AS rows,
    COUNT(DISTINCT fingerprint) AS fingerprints
FROM consensus_states
GROUP BY year
ORDER BY year;
year  rows      fingerprints
----  --------  ------------
2018  55544124  33272
2019  56219794  30232
2020  57856234  27478
2021  58322805  23663
2022  58165090  24165
2023  62233172  23340
2024  66325308  21346
2025  75970663  28340
2026  50164231  29130
```
## result of descriptors per year
```
SELECT
    strftime('%Y', published, 'unixepoch') AS year,
    COUNT(*) AS rows,
    COUNT(DISTINCT fingerprint) AS fingerprints
FROM staging_descriptors
GROUP BY year
ORDER BY year;
year  rows     fingerprints
----  -------  ------------
2018  6301786  38549
2019  5448177  33756
2020  5314570  31507
2021  6399004  83148
2022  7694103  27208
2023  5589752  24786
2024  5834583  22493
2025  5794664  29742
2026  2217234  25252
```

2021 consensuses contain only 23,663 fingerprints. 
A descriptor can certainly exist without the relay appearing in your consensus dataset, 
so the numbers needn't match, but 83k descriptors versus ~24k unique FPs in consensuses is unusual enough to inspect.
This might correlate to a detected Sybil attack: many nodes pumped into network but not picked up by the consensus.
-> investigate or mention in **future works**.

as codense operation was not performed to keep full dataset:
```
~ sqlite3 tor_2018_2026_full.sqlite

sqlite> DROP TABLE server_descriptors;
sqlite> DROP TABLE descriptor_exit_policy_rules;
sqlite> DROP TABLE descriptor_ipv6_policy_rules;
sqlite> ALTER TABLE staging_descriptors
RENAME TO server_descriptors;
sqlite> ALTER TABLE staging_exit_rules
RENAME TO descriptor_exit_policy_rules;
sqlite> ALTER TABLE staging_ipv6_rules
RENAME TO descriptor_ipv6_policy_rules;
sqlite> .tabl
consensus_states              rejected_fingerprints
descriptor_exit_policy_rules  server_descriptors
descriptor_ipv6_policy_rules
```

# Result extractions

## chrun rate
added:
```
CREATE INDEX IF NOT EXISTS idx_consensus_time_fp
ON consensus_states(consensus_time, fingerprint);
```
to my sql db `tor_2018_2026_full.sqlite` for this crierion analysis

from the results:
Overall, churn behaviour was broadly similar between rejected relays and their matched benign controls, 
suggesting that churn alone provides limited discriminatory information. 
Rejected relays were, however, more likely to exhibit a small number of churn events, 
particularly two events per month, whereas benign relays showed a greater proportion of both 
zero-churn and high-churn behaviour.


1. Churn events distribution: 
plots how many times a relay joined or left the consensus during its matched month: 0, 1, 2, 3–5, etc. 
0: never left during the month, 1: join or leave, ...
for: present → absent → present:  2 chrun events 1 leave and 1 join.
Plots: what percentage of rejected and benign relay-month observations experienced 0, 1, 2, 3–5, etc. appearance/disappearance events?
It compares the percentage of rejected vs benign relay-months in each category. 
Rejected relays are particularly concentrated at 2 events.

2. ECDF of churn rate:
plots the distribution of churn rates:
\[
\text{churn rate}=\frac{\text{joins + leaves}}{\text{valid hourly transitions}}
\]
It tells, for any churn rate on the X-axis, 
what proportion of relays have that rate or lower. 
The two curves being fairly close means the overall distributions are fairly similar.

3. Matched churn difference:
for each rejected relay, plots:
\[
\text{its churn rate} - \text{median churn rate of its matched controls}
\]
0 = same, negative = rejected churns less, positive = rejected churns more. 
The strong concentration around zero shows that most rejected relays don't differ dramatically 
from their matched controls.


## protocol diversity
added:
```
CREATE INDEX IF NOT EXISTS idx_descriptors_published_fp
ON server_descriptors(published, fingerprint);
```

```
CREATE INDEX IF NOT EXISTS idx_descriptors_published_fp
ON server_descriptors(published, fingerprint);
```
to my sql db `tor_2018_2026_full.sqlite` for this crierion analysis

I discarded the old protocol parsing, to not affecet the plots.

From the results:
No big changes no big diff between rej and control.


## Flags and roles of a fingerprint
- Role fractions: percentage of observed consensuses spent as Middle, Guard, Exit, and Guard+Exit. This directly answers "time spent in each role".
- Dominant role: whichever of those four categories accounts for the largest fraction of observations
- Role consistency: fraction of observations spent in the dominant role. A relay with Guard in 98% of consensuses has consistency 0.98; one split 50/50 between Guard and Middle has 0.50.
- Role-transition count/rate: count a transition whenever the role changes between consecutive valid hourly observations, e.g. Middle → Guard, Guard → Guard+Exit, or Exit → Middle. As with churn, I'd only compare consensuses exactly one hour apart so missing archive data does not create false transitions.
- Specific transition types: count Middle→Guard, Guard→Middle, Middle→Exit, Exit→Middle, Guard→Guard+Exit, etc. This could reveal how rejected and benign relays change rather than merely how often.
- Number of distinct roles: whether a relay occupied 1, 2, 3, or all 4 role categories during the month.
- Stayed in one role: percentage of relays that remained 100% Middle, 100% Guard, 100% Exit, or 100% Guard+Exit for all their observed consensuses.
- Multiple-role flag frequency: fraction of observations where both Guard and Exit were assigned (Guard+Exit).


`
role_occupancy.pdf :
Shows the average percentage of observed consensuses spent as Middle, Guard, Exit, or Guard+Exit. 
Useful for seeing whether rejected relays favour particular network roles.

role_consistency_ecdf.pdf :
Shows how consistently each relay stays in its dominant role. 
Values near 1.0 mean the relay almost always had the same role; lower values mean more role variation.

role_stayed_exclusive.pdf :
Percentage of relay-months that stayed entirely Middle, entirely Guard, entirely Exit, 
or entirely Guard+Exit for the whole observed month.

role_transition_rate_ecdf.pdf :
Distribution of how frequently relays change role between consecutive hourly consensuses. 
Higher values = more frequent role switching.

role_transition_types.pdf :
Shows which role changes occur, e.g. Middle→Guard, Guard→Middle, Middle→Exit, etc., 
as a percentage of all observed role transitions.

flag_prevalence.pdf :
For every consensus flag, compares the average percentage of observations in which 
benign vs rejected relays carry that flag. This is the direct overview of flag usage.

flag_prevalence_difference.pdf :
Same underlying idea, but displays only Rejected-Benign in percentage points. 
Positive = more common/persistent among rejected relays; negative = more common among benign relays. 
This is probably the most useful flag plot.

flag_ever_difference.pdf :
Compares the percentage of relay-months that received each flag at least once. 
Positive means a greater proportion of rejected relays ever received that flag.

flag_richness_ecdf.pdf :
Shows the distribution of the average number of simultaneously active flags per relay. 
Running and Valid are excluded. It tests whether rejected relays tend to have richer/more complex flag sets.

flag_profile_stability.pdf :
Shows how many distinct combinations of flags each relay had during the month. 
1 means its overall flag profile never changed; larger numbers indicate more variation.
`

