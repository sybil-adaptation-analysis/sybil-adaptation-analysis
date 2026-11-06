Analyses: relays restarting together

needs polish:
- cleanly separate the different campaigns observed based on restarts
    -- March 2022: 233 relays set up within 3.5 hours, then restarted together twice a few hours later
    That’s 233 of the 279 relays rejected that month, so the whole month is basically one fleet.
    (most likely KAX)

    -- December 2021: 56 relays started at the same moment, and all restarted 18 minutes later.

    -- March 2023: about 250 relays restarting again and again at the same times of day, around 20:00 and midnight UTC, as if on a timer.

    -- December 2025: 163 relays in 13 groups, the month after the public November 2025 attack.


TODO:
checks for potentially missed relays.

base the findings on the 
- restart timings
- ASN (if they share ASN or country with rejected block)

based on restarts:
if the benign fingerprint restart falls in the group's time-window.

## Restart timers
```
Descriptors scanned: 50,593,873
Restart events detected: 4,088,562

Potentially missed fingerprint/group matches: 158
Unique potentially missed fingerprints: 148
Of these, matched controls: 89
Of these, rejected fingerprints: 18
Saved: potentially_missed_restart_relays_5min.csv
```


## IP crosscheck
```
Rejected groups analysed: 47
Original group fingerprints: 811
Potentially missed fingerprints: 148
Loading original group IP addresses...
Loading candidate IP addresses...

Unique candidate fingerprints: 148
Unique candidates sharing a /24 with their rejected restart group: 12
Percentage sharing a /24: 8.11%
Candidate/group matches sharing a /24: 13

Saved: potentially_missed_restart_relays_ip_crosscheck.csv
```

I found some potentially missed relays. 
Their restart match the rejected groups wall-clock restart times
and their IPs falls into the groups IP prefixes.

## Lifetime crosscheck
```
Unique candidate fingerprints: 148
Loading candidate descriptor lifetime data...
Loading candidate consensus lifetime data...
Calculating original restart-group lifetimes...

Candidate/group rows: 158
Unique candidate fingerprints: 148
Median candidate total lifetime: 568.46 days
Median candidate lifetime at matching restart: -461831.24 h
Median original-group lifetime: 66.18 days
Mean original-group lifetime: 59.29 days

Saved: potentially_missed_restart_relays_lifetime.csv
```

side note
“no reuse” was only enforced within a stratum such as year, month, so the same fingerprint can reappear as a control in different months.
so it's normal if I see control count>0.
Candidate also include rejected nodes that were not members of those original restart groups but are in `rejected_fingerprints`.
There are 18

Pruned version that only keeps considered benign fingerprints:

```
Unique benign fingerprints: 130
```


# Conclusion
But I found some candidates that also are controls.
These candidates have IPs that fall under the rejected groups' prefixes and have restart times that fall within the rejected groups's restart time windows.




# TODO:
check the % of them being 3h publishers
take the rejected 3h publishers and ask what percentage participate in a 1/5/15-minute restart group, 
then compare that with non-3h rejected relays and controls.

```
Saved summary: three_hour_restart_group_participation.txt
```

