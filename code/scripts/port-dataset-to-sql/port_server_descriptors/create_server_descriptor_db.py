import sqlite3


def init_db(conn):
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS server_descriptors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            fingerprint TEXT,

            nickname TEXT,
            ipv4_address TEXT,
            or_port INTEGER,
            socks_port INTEGER,
            dir_port INTEGER,

            platform TEXT,
            protocols TEXT,
            published TEXT,
            uptime INTEGER,

            bandwidth_avg INTEGER,
            bandwidth_burst INTEGER,
            bandwidth_observed INTEGER,

            extra_info_digest_sha1 TEXT,
            extra_info_digest_sha256 TEXT,

            source_descriptor_file TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS descriptor_exit_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            descriptor_id INTEGER NOT NULL,
            rule_order INTEGER NOT NULL,

            action INTEGER NOT NULL,
            address_spec TEXT NOT NULL,
            port_spec TEXT NOT NULL,

            FOREIGN KEY (descriptor_id)
                REFERENCES server_descriptors(id)
                ON DELETE CASCADE,

            UNIQUE(descriptor_id, rule_order)
        );

        CREATE TABLE IF NOT EXISTS descriptor_ipv6_policy_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            descriptor_id INTEGER NOT NULL,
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

        CREATE INDEX IF NOT EXISTS idx_exit_policy_descriptor
        ON descriptor_exit_policy_rules(descriptor_id);

        CREATE INDEX IF NOT EXISTS idx_exit_policy_action
        ON descriptor_exit_policy_rules(action);

        CREATE INDEX IF NOT EXISTS idx_ipv6_policy_descriptor
        ON descriptor_ipv6_policy_rules(descriptor_id);
    """)
