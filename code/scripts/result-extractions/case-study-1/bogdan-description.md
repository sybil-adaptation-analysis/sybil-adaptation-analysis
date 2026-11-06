Analyses: relays restarting together


`restart-analysis/all_restart_events.csv`: re-counting with a 10-second window (your file uses 1 minute), 
about 1 in 6 restarting rejected relays (17.5%) restarted with 20 or more others within the same 10 seconds. 
For the comparison relays it’s about 1 in 70 (1.4%). 
The biggest group is 233 rejected relays, against 59 for the comparison relays.
`all-rejected-fingerprints.json`: relays that restarted together were also rejected together. 
There are 43 groups of 10 or more rejected relays restarting together. 
In every one, all the relays were rejected in the same month. 
You have at least 4 examples:
    -- March 2022: 233 relays set up within 3.5 hours, then restarted together twice a few hours later. 
    That’s 233 of the 279 relays rejected that month, so the whole month is basically one fleet.
    -- December 2021: 56 relays started at the same moment, and all restarted 18 minutes later.
    -- March 2023: about 250 relays restarting again and again at the same times of day, around 20:00 and midnight UTC, as if on a timer.
    -- December 2025: 163 relays in 13 groups, the month after the public November 2025 attack.

    
So you have two separate ways to spot operator groups: the campaigns from May 2021, Nov 2021 and Nov 2025 don’t restart together, 
so restart timing and addresses catch different campaigns.
    
What is more interesting: 
a few relays may have been missed. 14 relays that were never rejected restarted within 2 seconds of a rejected group; about 1 would happen by chance. 
For example, on 2 Aug 2020, 13 relays restarted in the same second: 5 were rejected later, 8 never were. (11 of the 14 were picked as controls for a relay in their own group.)
`results/descriptor_publishing.txt`: the 3-hour publishing only shows up in some years: 2022, 2023, 2025 and 2026. 
In the other years rejected relays publish normally, so it marks specific campaigns.

How the groups are made: 
sort the restarts by time, and start a new group when the gap to the previous restart is more than 60 seconds (groups of 10+ for the table). 
For the 17.5%, use a 10-second gap and groups of 20+.

You can further report 2 more tables here:

    Restart batch table: one row per group of rejected relays that restarted at almost the same moment. 
    Further, add the /24 and hosting company (ASN) per batch, from the descriptor at restart.

    Possibly missed relays: find relays that were never rejected but restarted in the same second as a rejected batch. 
    They’re probably the same operator, so either missed by Tor or partly kept.

Other ideas:

    Add the /24 and hosting company (ASN) per group.
    Run the grouping on all relays, not just controls.
    List never-rejected relays that restart within seconds of a rejected group.

