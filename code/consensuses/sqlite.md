# Structure for SQLite database for consensuses

## Fields / columns
### consensus metadata
```
<valid_after>
<source_consensus_file>
dir_sources:
--> <authority_nickname>
--> <authority identity fingerprint>
--> <hostname>
--> <IPv4 address>
--> <DirPort>
--> <ORPort>
```
Maybe I don't need all these fields for consensus dir auth

### relay network information
```
r <nickname> <identity> <digest> <publication-date> <publication-time> <IP> <ORPort> <DirPort>
a <OR-address>                (optional, can appear multiple times)
s <flags>
v <Tor-version>               (optional)
pr <protocol-versions>        (optional)
w Bandwidth=<bw> [Unmeasured=1]
p <exit-policy-summary>
id ed25519 <base64-key>       (optional, newer consensuses)
m <microdescriptor-digest>    (microdescriptor consensuses only)
```
each <> represents a row
Careful: r <identity> is in B64 in consensuses, so it needs to be converted to 40char hex (AAAABBBBCCCC...)

# Tables

consensus_files
---------------
id
valid_after
source_consensus_file


dir_sources
-----------
id
consensus_file_id
authority_nickname
authority_identity_fingerprint
hostname
ipv4_address
dir_port
or_port


consensus_relays
----------------
id
consensus_file_id
fingerprint
nickname
identity_b64
digest_b64
published
ip_address
or_port
dir_port
or_addresses
flags
tor_version
protocol_versions
bandwidth
unmeasured
exit_policy_summary
ed25519_id
microdescriptor_digest
