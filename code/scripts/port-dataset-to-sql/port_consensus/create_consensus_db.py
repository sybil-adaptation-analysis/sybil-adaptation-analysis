import sqlite3


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS consensus_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            valid_after TEXT,
            source_consensus_file TEXT UNIQUE
        );

        CREATE TABLE IF NOT EXISTS dir_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            consensus_file_id INTEGER,
            authority_nickname TEXT,
            authority_identity_fingerprint TEXT,
            hostname TEXT,
            ipv4_address TEXT,
            dir_port INTEGER,
            or_port INTEGER,
            FOREIGN KEY (consensus_file_id) REFERENCES consensus_files(id)
        );

        CREATE TABLE IF NOT EXISTS consensus_relays (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            consensus_file_id INTEGER,

            nickname TEXT,
            fingerprint TEXT,
            identity_b64 TEXT,
            digest_b64 TEXT,

            published TEXT,
            ip_address TEXT,
            or_port INTEGER,
            dir_port INTEGER,

            or_addresses TEXT,
            flags TEXT,
            tor_version TEXT,
            protocol_versions TEXT,
            bandwidth INTEGER,
            unmeasured INTEGER,
            exit_policy_summary TEXT,
            ed25519_id TEXT,
            microdescriptor_digest TEXT,

            FOREIGN KEY (consensus_file_id) REFERENCES consensus_files(id)
        );

        CREATE INDEX IF NOT EXISTS idx_consensus_files_valid_after
        ON consensus_files(valid_after);

        CREATE INDEX IF NOT EXISTS idx_relays_fingerprint
        ON consensus_relays(fingerprint);

        CREATE INDEX IF NOT EXISTS idx_relays_consensus_file_id
        ON consensus_relays(consensus_file_id);

        CREATE INDEX IF NOT EXISTS idx_dir_sources_consensus_file_id
        ON dir_sources(consensus_file_id);
    """)
