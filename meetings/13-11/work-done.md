
changed dataset to 1 min time frame
## Results
Check matching restarts:
```
Descriptors scanned: 50,593,873
Restart events detected: 4,088,562

Potentially missed fingerprint/group matches: 16
Unique potentially missed fingerprints: 15
Of these, matched controls: 3
Of these, rejected fingerprints: 0
Saved: potentially_missed_restart_relays_1min.csv
```

also using restart groups with 10+ members


crosscheck with IP:
```
Rejected groups analysed: 11
Original group fingerprints: 412
Potentially missed fingerprints: 15
Loading original group IP addresses...
Loading candidate IP addresses...

Unique candidate fingerprints: 15
Unique candidates sharing a /24 with their rejected restart group: 3
Percentage sharing a /24: 20.00%
Candidate/group matches sharing a /24: 4

Saved: potentially_missed_restart_relays_ip_crosscheck_1min.csv
```

run:
`potentially-missed-benign-relays.py`

to keep only benigns

then run:
`python3 three_hour_restart_group_participation.py`
```
Loading 3h publishers...
3h publishers: 93,120
Loading rejected/control populations...
Rejected: 4,444
Controls: 34,108
Loading restart-group memberships...
Analysing potentially missed relays...

CASE STUDY: 3H PUBLISHING AND SYNCHRONISED RESTARTS
======================================================================
A fingerprint participates when it occurs in at least one restart group of the given wall-clock interval.
Rejected fingerprints are compared only against rejected restart groups; controls only against control restart groups.

RESTART-GROUP PARTICIPATION
======================================================================

1-MINUTE RESTART GROUPS
----------------------------------------------------------------------
Rejected 3h publishers:
  1,488 / 4,088 (36.40%)
Rejected non-3h publishers:
  154 / 356 (43.26%)
All matched controls:
  3,073 / 34,108 (9.01%)
Control 3h publishers:
  2,637 / 22,833 (11.55%)
Control non-3h publishers:
  436 / 11,275 (3.87%)


POTENTIALLY MISSED RELAYS
======================================================================
Unique potentially missed relays: 15
3h publishers: 15 / 15 (100.00%)
Non-3h publishers: 0 / 15 (0.00%)

Among missed relays that are matched controls:
  3h publishers: 3 / 3 (100.00%)

Among missed relays that are rejected:
  3h publishers: 0 / 0 (0.00%)

CANDIDATES SHARING /24 WITH THEIR REJECTED RESTART GROUP
======================================================================
Unique candidates sharing a /24 with their rejected restart group: 3
3h publishers: 3 / 3 (100.00%)
Non-3h publishers: 0 / 3 (0.00%)

Matched controls among these candidates:
  relays: 0
  3h publishers: 0 / 0 (0.00%)

Already-rejected fingerprints among these candidates:
  0

Never-rejected candidates:
  relays: 3
  3h publishers: 3 / 3 (100.00%)

Saved summary: three_hour_restart_group_participation_1min.txt
Saved participation table: three_hour_restart_group_participation_1min.csv
Saved missed-relay status: missed_relays_three_hour_status_1min.csv
```



bandwidth crosscheck:
```
CANDIDATES MATCHING REJECTED RESTART GROUP /24
======================================================================
Unique never-rejected candidates sharing a /24 with their rejected restart group: 3
Also suspicious bandwidth candidates: 3 / 3 (100.00%)

Bandwidth overlap:
  advertise selected average value: 3
  advertise selected burst value: 3
  advertise both: 3

Use same selected bandwidth value again in other months:
  1 / 3 (33.33%)
```
The benign candidates, that also match their rejected group's IP prefix, 
also advertised rejected-associated average and burst bandwidth values during periods 
when rejected relays advertised those values.

Conclusion:
We still have 3 potentially missed fingerprints using smaller time window of 1minute.
