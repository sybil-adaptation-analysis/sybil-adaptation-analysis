import sqlite3
import ipaddress

db_path = "/home/matvil/sybil-adaptation-analysis/code/tor_network.sqlite"

con = sqlite3.connect("db_path")
cur = con.cursor()

# encoders
def ip_encoder(ip: str) -> tuple[int, int, int]:
    """
    Encode an IPv4 or IPv6 address.

    Returns:
        (
            ip_version,  # 4 or 6
            ip_hi,       # upper 64 bits (0 for IPv4)
            ip_lo        # lower 64 bits (IPv4 value for IPv4)
        )
    """
    addr = ipaddress.ip_address(ip)

    if addr.version == 4:
        return 4, 0, int(addr)

    value = int(addr)
    ip_hi = value >> 64
    ip_lo = value & ((1 << 64) - 1)

    return 6, ip_hi, ip_lo
    
    

def 

def 

# TABLE consensus_relay
'''
    published -> unix timestamp
    ip_address
        -> ip_version
        -> ip_hi
        -> ip_lo
    or_addresses
        -> ip_version
        -> ip_hi
        -> ip_lo
        -> port
        
    flags
        -> flag_int (maybe generate new table for linking INT to TEXT eventhough it's already in this table itself)
    tor_version
        -> tor_version_int
        -> protocol_version_int
'''





# TABLE server_descriptors
'''
    ip_v4_address
        -> ip_version
        -> ip_hi
        -> ip_lo
    platform
        -> platform_int (maybe need external table)
    protocols
        -> protocols_int (maybe need table)
    published -> unix timestamp
'''


# TABLE descriptor_exit_policy_rules
'''
    address_spec
        -> network (169.254.0.0 encoded)
            -> address_spec_network_ip_version
            -> address_spec_network_ip_hi
            -> address_spec_network_ip_lo
        -> mask (16)
    port_spec
        -> port_start
        -> port_end
'''
