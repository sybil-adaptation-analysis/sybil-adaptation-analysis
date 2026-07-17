# Database Structure

## Tables

### `consensus_files`
```
cid  name                   type     notnull  dflt_value  pk
---  ---------------------  -------  -------  ----------  --                    
0    id                     INTEGER  0                    1 
1    valid_after            TEXT     0                    0 
2    source_consensus_file  TEXT     0                    0 
```

note: this table is not usefull for finding control groups


### `dir_sources`

```
cid  name                            type     notnull  dflt_value  pk
---  ------------------------------  -------  -------  ----------  --
0    id                              INTEGER  0                    1
1    consensus_file_id               INTEGER  0                    0
2    authority_nickname              TEXT     0                    0
3    authority_identity_fingerprint  TEXT     0                    0
4    hostname                        TEXT     0                    0
5    ipv4_address                    TEXT     0                    0
6    dir_port                        INTEGER  0                    0
7    or_port                         INTEGER  0                    0
```

note: this table is not usefull for finding control groups


### `relay_descriptors` **OUTDATED**
```
cid  name                      type     notnull  dflt_value  pk
---  ------------------------  -------  -------  ----------  --
0    id                        INTEGER  0                    1
1    fingerprint               TEXT     0                    0
2    nickname                  TEXT     0                    0
3    ipv4_address              TEXT     0                    0
4    or_port                   INTEGER  0                    0
5    socks_port                INTEGER  0                    0
6    dir_port                  INTEGER  0                    0
7    platform                  TEXT     0                    0
8    protocols                 TEXT     0                    0
9    published                 TEXT     0                    0
10   uptime                    INTEGER  0                    0
11   bandwidth_avg             INTEGER  0                    0
12   bandwidth_burst           INTEGER  0                    0
13   bandwidth_observed        INTEGER  0                    0
14   extra_info_digest_sha1    TEXT     0                    0
15   extra_info_digest_sha256  TEXT     0                    0
16   source_descriptor_file    TEXT     0                    0
```


### `consensus_relays` - _546'724'860 entries_
```
cid  name                    type     notnull  dflt_value  pk
---  ----------------------  -------  -------  ----------  --
0    id                      INTEGER  0                    1
1    consensus_file_id       INTEGER  0                    0
2    nickname                TEXT     0                    0
3    fingerprint             TEXT     0                    0
4    identity_b64            TEXT     0                    0
5    digest_b64              TEXT     0                    0
6    published               TEXT     0                    0
7    ip_address              TEXT     0                    0
8    or_port                 INTEGER  0                    0
9    dir_port                INTEGER  0                    0
10   or_addresses            TEXT     0                    0
11   flags                   TEXT     0                    0
12   tor_version             TEXT     0                    0
13   protocol_versions       TEXT     0                    0
14   bandwidth               INTEGER  0                    0
15   unmeasured              INTEGER  0                    0
16   exit_policy_summary     TEXT     0                    0
17   ed25519_id              TEXT     0                    0
18   microdescriptor_digest  TEXT     0                    0
```

`ip_address`: can be represented as ipv4 or ipv6


### `rejected_fingerprints` _18'358 entries_
```
cid  name         type     notnull  dflt_value  pk
---  -----------  -------  -------  ----------  --
0    id           INTEGER  0                    1
1    fingerprint  TEXT     0                    0
2    year         INTEGER  0                    0
3    month        INTEGER  0                    0 
```


### `server_descriptors` _52'496'999 entries_
```
cid  name                      type     notnull  dflt_value  pk
---  ------------------------  -------  -------  ----------  --
0    id                        INTEGER  0                    1
1    fingerprint               TEXT     0                    0
2    nickname                  TEXT     0                    0
3    ipv4_address              TEXT     0                    0
4    or_port                   INTEGER  0                    0
5    socks_port                INTEGER  0                    0
6    dir_port                  INTEGER  0                    0
7    platform                  TEXT     0                    0
8    protocols                 TEXT     0                    0
9    published                 TEXT     0                    0
10   uptime                    INTEGER  0                    0
11   bandwidth_avg             INTEGER  0                    0
12   bandwidth_burst           INTEGER  0                    0
13   bandwidth_observed        INTEGER  0                    0
14   extra_info_digest_sha1    TEXT     0                    0
15   extra_info_digest_sha256  TEXT     0                    0
16   source_descriptor_file    TEXT     0                    0
```

note: `ipv4_address`: can be in ipv6 form


### `descriptor_exit_policy_rules` _666'995'319 entries_
```
cid  name           type     notnull  dflt_value  pk
---  -------------  -------  -------  ----------  --
0    id             INTEGER  0                    1
1    descriptor_id  INTEGER  1                    0
2    rule_order     INTEGER  1                    0
3    action         INTEGER  1                    0
4    address_spec   TEXT     1                    0
5    port_spec      TEXT     1                    0
```

`descriptor_id`: refers to `id` in `server_descriptors`.

`rule_order`: describes the order of the implemented rule for relay (`1`: first rule, `2`: second rule, ...)
example of a relay with multiple exit rules: 
```
reject 0.0.0.0/8:*
reject *:25
reject *:22
accept *:*
```

`action`: 
- `0`: reject
- `1`: accept


###  `descriptor_ipv6_policy_rules` _206'261'221 entries_
```
cid  name           type     notnull  dflt_value  pk
---  -------------  -------  -------  ----------  --
0    id             INTEGER  0                    1
1    descriptor_id  INTEGER  1                    0
2    action         INTEGER  1                    0
3    port_start     INTEGER  1                    0
4    port_end       INTEGER  1                    0
```

`action`: 
- `0`: reject
- `1`: accept


