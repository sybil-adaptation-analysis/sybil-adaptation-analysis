import sqlite3

def init_db(conn):
    conn.execute("PRAGMA foreign_keys = ON")
    '''
            - hibernating
                bool ..
                if 1, then relay was hibernating when descriptor was published
                At most once

            - hidden-service-dir
                no extra arguments
                At most once

            - allow-single-hop-exits
                no extra arguments
                At most once

            - or-address
                “or-address” SP ADDRESS “:” PORT NL
ADDRESS = IP6ADDR | IP4ADDR IPV6ADDR = an ipv6 address, surrounded by square brackets. IPV4ADDR = an ipv4 address, represented as a dotted quad. PORT = a number between 1 and 65535 inclusive.
example: 
    or-address [2001:470:6f:347:fcbf:9b80:71d5:85a7]:1111
    split into: 
     - or-address
     - or-address-port
right now, this item can practically only be used to advertise a single IPv6 endpoint for the relay

            - tunnelled-dir-server
                no extra arguments
                At most once

            - caches-extra-info
                At most once.
                No arguments, but extra arguments SHOULD be accepted and ignored

    '''

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS server_descriptors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            fingerprint TEXT,

            ipv4_address TEXT,
            or_port INTEGER,
            socks_port INTEGER,
            dir_port INTEGER,

            platform TEXT,
            protocols TEXT,
            published INTEGER,
            uptime INTEGER DEFAULT 0,

            bandwidth_avg INTEGER DEFAULT 0,
            bandwidth_burst INTEGER DEFAULT 0,
            bandwidth_observed INTEGER DEFAULT 0,

            or_address TEXT,
            or_address_port INTEGER DEFAULT 0,

            allow_single_hop_exits INTEGER DEFAULT 0,
            hidden_service_dir INTEGER DEFAULT 0,
            hibernating INTEGER DEFAULT 0,
            caches_extra_info INTEGER DEFAULT 0,
            tunnelled_dir_server INTEGER DEFAULT 0,
            
            source_descriptor_file TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS descriptor_exit_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            fingerprint TEXT,
            descriptor_id INTEGER NOT NULL,
            rule_order INTEGER NOT NULL,

            action INTEGER NOT NULL,
            address_spec TEXT NOT NULL,
            port_spec_start INTEGER NOT NULL,
            port_spec_end INTEGER NOT NULL,

            FOREIGN KEY (descriptor_id)
                REFERENCES server_descriptors(id)
                ON DELETE CASCADE,

            UNIQUE(descriptor_id, rule_order)
        );

        CREATE TABLE IF NOT EXISTS descriptor_ipv6_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            descriptor_id INTEGER NOT NULL,
            fingerprint TEXT NOT NULL,

            action INTEGER NOT NULL,

            port_start INTEGER NOT NULL,
            port_end INTEGER NOT NULL,

            FOREIGN KEY (descriptor_id)
                REFERENCES server_descriptors(id)
                ON DELETE CASCADE,

            UNIQUE(
                descriptor_id,
                action,
                port_start,
                port_end
            )
        );

        CREATE INDEX IF NOT EXISTS idx_server_desc_fingerprint
        ON server_descriptors(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_server_desc_published
        ON server_descriptors(published);

        CREATE INDEX IF NOT EXISTS idx_server_desc_fp_published
        ON server_descriptors(fingerprint, published);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_descriptor
        ON descriptor_exit_policy_rules(descriptor_id);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_fingerprint
        ON descriptor_exit_policy_rules(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_fp_order
        ON descriptor_exit_policy_rules(
            fingerprint,
            rule_order
        );

        CREATE INDEX IF NOT EXISTS idx_ipv6_policy_descriptor
        ON descriptor_ipv6_policy_rules(descriptor_id);

        CREATE INDEX IF NOT EXISTS idx_ipv6_policy_fingerprint
        ON descriptor_ipv6_policy_rules(fingerprint);
    """)


