# Script order
first `import_consensuses.py`
then `import_relay_descriptors.py`
finally `import_rejected_fingerprints.py`

# TODO
merge them into one big executable that runs all scripts
find a way to parallelize the work
disk size might no suffice, ask Hauer for more disk space if possible


# SQL queries
see history of specific fingerprint in consensus:
```
SELECT *
FROM consensus_relays c
JOIN rejected_fingerprints d
ON c.fingerprint = d.fingerprint
WHERE fingerprint = '6AE08C04F7378DB7BBF9BECB67B8F9D8EED49A94';
```
joins consensus and relay-descriptor and outputs everything for specified FP

when trying big joins (`relay_descriptors` and `consensus_relays`) got out of memory error.

get table description:
`PRAGMA table_info(table_name);`
