scripts that work:


# Big global database
script: `~/repo/code/scripts/port-dataset-to-sql`
they all rely on the raw data provided by Tor project

generate massive db: port-dataset-to-sql
    - first import the consensuses
    - then the server descriptors using 'big script file' (the other stuff is broken somehow)
    - then import rejected fps.

WE NEED TO IMPORT THEM SEPARATELY DUE TO DISK SPACE!!
that's why we don't have one big script that imports 
consensuses+descriptors+rejected at once. 
The raw data doesn't fit. We could do it do remove 
all imported raw data once it's done importing, 
but I didn't bother doing it.


`tor_network.sqlite` is a big 474GB file containing the whole db
Tables:
-------
`consensus_files`
`descriptor_ipv6_policy_rules`
`consensus_relays`
`dir_sources`
`descriptor_exit_policy_rules`
`server_descriptors`




# Pruned database
script: `~/repo/code/scripts/generate-db-with-valid-and-running-rejected-fingerprints`

Make server-descriptor-based db one entry per fingerprint per monthm where Valid=1 and Running=1
`server_descriptors`: It contains at most one row per fingerprint per month, specifically the latest descriptor in that month whose matching consensus state still had both Valid=1 and Running=1.

- generate-db-with-valid-and-running-rejected-fingerprints/
- run main.py

requires to give the location of the raw data (consensuses, descriptors, rejected fingerprints)
-> timescope can be determined based on the provided data, eg only generate db for specified year (2023).
Year is defined in config, 
It should contain only valid and running hosts. 
Note: as of newer versions invalid or not running hosts wont even appear in consensus.
This is the case for versions post `0.2.9.4-alpha` (2016), so even for versions 2018-onwards, it should be fix. In our raw data we shouldn't see any invalid / not running servers. to be verified on big db

Our `import_data.py` already imports all fingerprints (2021 and onwards, due to protocols before 2021 being handled differently).

This will generate a db file:
Tables
------
`descriptor_exit_policy_rules` 
`server_descriptors`
`descriptor_ipv6_policy_rules`
`rejected_fingerprints`

deletable (used for contructing db):
`staging_descriptors`
`staging_exit_rules`
`staging_ipv6_rules`
`consensus_states`
`selected`
`descriptor_map`


it takes last Valid+Running consensus state of each fingerprint/month first, then takes the descriptor digest referenced by that exact consensus
Workflow:
---------
first look at consensuses, see what server descriptor is referenced, look at referenced descriptor

For each fingerprint + month in 2022
        ↓
look at all consensus states where
    Valid = 1
    Running = 1
        ↓
take the LAST such consensus state of that month
        ↓
read the descriptor digest referenced by that exact consensus
        ↓
retrieve that exact server descriptor
        ↓
 parse it: copy its exit/IPv6 policies, ...



For example, if the same descriptor is used twice:

old descriptor id = 123
source file = abcdef...

January snapshot:
`consensus_time` = Jan 31 23:00

February snapshot:
`consensus_time` = Feb 28 23:00

then `descriptor_map` becomes:

`old_id``consensus_time` `new_id
123     Jan 31 23:00     501
123     Feb 28 23:00     502

When two consensuses (in two different months) reference the same descriptor, 
we get 2 entries, which is what we want.


pipeline:
---------
staging_descriptors
    published
    descriptor digest
         │
         │ matched to
         ▼
consensus_states
    consensus_time
         │
         ▼
selected
    descriptor + consensus_time
         │
         ▼
server_descriptors
    published
    consensus_time


# Joined pruned database
script: `~/repo/code/scripts/generate-db-with-valid-and-running-rejected-fingerprints`
`joiner.py` to  generate a joined db:

Table:
------
joined_dataset

joined information of server_descriptor + flags attributed by consensus
used for control groups



# Control groups
script: `~/repo/code/scripts/control-groups/feature_encoding_pipeline`

execute `main.py`

```
python3 main.py --descriptors server-descriptors/ --consensuses consensuses/ --rejected rejected-fingerprints/all-rejected-fingerprints.json --output tor_2022_valid_running.db
```

configs in main.py:
```
DB_PATH = "../tor_2023_joined.sqlite"
TABLE = "joined_dataset"
OUTPUT_CSV = "control_groups.csv"
 ```
`TABLE` is the table name of `DB_PATH`, the input db, being a joined db.
