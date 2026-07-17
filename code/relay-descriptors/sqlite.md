# Structure for SQLite database for consensuses

## Fields / columns
```
router <nickname> <ipv4> <or_port> <socks_port> <dir_port>
plateform <plateform>
proto <protocols>
published <date> <time>
fingerprint <40-hex fingerprint>
uptime <updtime>
bandwidth <avg> <burst> <observed>
extra-info-digest <sha1-hex> <sha256-base64>
```

Careful: the fingerprint isn't stripped from " ". Needs to be sanitized, has form "AAAA BBBB CCCC ..."

all signatures are ignored.
