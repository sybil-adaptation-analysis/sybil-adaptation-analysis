# "The odd bandwidth numbers"

You show that values like 12,500,000 and 9,216,000 appear thousands of times among rejected relays and not among the controls' common values. It looks like one copied config file.

What you could do next:

- Count relays per value instead of descriptors, rejected vs never-rejected, and note which months.

- Never-rejected relays using the same value in the same weeks are candidates.

- The same value in different months means the operator came back.

- Do the GitHub search for these values and see if any projects use them. Search for what the operator typed, not the byte number: 
    Tor uses binary units, so 9,216,000 was probably 9000 KBytes, 1,363,148 1.3 MBytes, 13,107,200 100 Mbits, and 12,500,000 a plain 12500000.


Top-values in rejected fp for avg and burst:

