def create_tables(conn):

    conn.executescript(
        """
        CREATE TABLE server_descriptors (
            id INTEGER PRIMARY KEY,
            fingerprint TEXT,
            ipv4_address TEXT,
            or_port INTEGER,
            socks_port INTEGER,
            dir_port INTEGER,
            platform TEXT,
            protocols TEXT,
            published INTEGER,
            consensus_time INTEGER NOT NULL,
            uptime INTEGER,
            bandwidth_avg INTEGER,
            bandwidth_burst INTEGER,
            bandwidth_observed INTEGER,
            or_address TEXT,
            or_address_port INTEGER,
            allow_single_hop_exits INTEGER,
            hidden_service_dir INTEGER,
            hibernating INTEGER,
            caches_extra_info INTEGER,
            tunnelled_dir_server INTEGER,
            source_descriptor_file TEXT NOT NULL,

            flag_authority INTEGER NOT NULL DEFAULT 0,
            flag_bad_exit INTEGER NOT NULL DEFAULT 0,
            flag_exit INTEGER NOT NULL DEFAULT 0,
            flag_fast INTEGER NOT NULL DEFAULT 0,
            flag_guard INTEGER NOT NULL DEFAULT 0,
            flag_hs_dir INTEGER NOT NULL DEFAULT 0,
            flag_middle_only INTEGER NOT NULL DEFAULT 0,
            flag_no_ed_consensus INTEGER NOT NULL DEFAULT 0,
            flag_stable INTEGER NOT NULL DEFAULT 0,
            flag_stale_desc INTEGER NOT NULL DEFAULT 0,
            flag_running INTEGER NOT NULL DEFAULT 0,
            flag_valid INTEGER NOT NULL DEFAULT 0,
            flag_v2_dir INTEGER NOT NULL DEFAULT 0
        );


        CREATE TABLE descriptor_exit_policy_rules (
            id INTEGER PRIMARY KEY,
            fingerprint TEXT,
            descriptor_id INTEGER NOT NULL,
            rule_order INTEGER NOT NULL,
            action INTEGER NOT NULL,
            address_spec TEXT NOT NULL,
            port_spec_start INTEGER NOT NULL,
            port_spec_end INTEGER NOT NULL
        );


        CREATE TABLE descriptor_ipv6_policy_rules (
            id INTEGER PRIMARY KEY,
            descriptor_id INTEGER NOT NULL,
            fingerprint TEXT NOT NULL,
            action INTEGER NOT NULL,
            port_start INTEGER NOT NULL,
            port_end INTEGER NOT NULL
        );


        CREATE TABLE rejected_fingerprints (
            id INTEGER PRIMARY KEY,
            fingerprint TEXT,
            year INTEGER,
            month INTEGER
        );


        CREATE TABLE staging_descriptors (
            id INTEGER PRIMARY KEY,
            digest TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            ipv4_address TEXT,
            or_port INTEGER,
            socks_port INTEGER,
            dir_port INTEGER,
            platform TEXT,
            protocols TEXT,
            published INTEGER NOT NULL,
            uptime INTEGER,
            bandwidth_avg INTEGER,
            bandwidth_burst INTEGER,
            bandwidth_observed INTEGER,
            or_address TEXT,
            or_address_port INTEGER,
            allow_single_hop_exits INTEGER,
            hidden_service_dir INTEGER,
            hibernating INTEGER,
            caches_extra_info INTEGER,
            tunnelled_dir_server INTEGER,
            source_descriptor_file TEXT NOT NULL
        );


        CREATE TABLE staging_exit_rules (
            descriptor_id INTEGER,
            fingerprint TEXT,
            rule_order INTEGER,
            action INTEGER,
            address_spec TEXT,
            port_start INTEGER,
            port_end INTEGER
        );


        CREATE TABLE staging_ipv6_rules (
            descriptor_id INTEGER,
            fingerprint TEXT,
            action INTEGER,
            port_start INTEGER,
            port_end INTEGER
        );


        CREATE TABLE consensus_states (
            digest TEXT,
            fingerprint TEXT,
            consensus_time INTEGER,

            flag_authority INTEGER DEFAULT 0,
            flag_bad_exit INTEGER DEFAULT 0,
            flag_exit INTEGER DEFAULT 0,
            flag_fast INTEGER DEFAULT 0,
            flag_guard INTEGER DEFAULT 0,
            flag_hs_dir INTEGER DEFAULT 0,
            flag_middle_only INTEGER DEFAULT 0,
            flag_no_ed_consensus INTEGER DEFAULT 0,
            flag_stable INTEGER DEFAULT 0,
            flag_stale_desc INTEGER DEFAULT 0,
            flag_running INTEGER DEFAULT 0,
            flag_valid INTEGER DEFAULT 0,
            flag_v2_dir INTEGER DEFAULT 0
        );
        """
    )

    conn.commit()


def create_indexes(conn):

    conn.executescript(
        """
        CREATE INDEX idx_staging_digest
        ON staging_descriptors(digest);

        CREATE INDEX idx_consensus_digest
        ON consensus_states(digest);

        CREATE INDEX idx_server_fp
        ON server_descriptors(fingerprint);

        CREATE INDEX idx_exit_descriptor
        ON descriptor_exit_policy_rules(descriptor_id);

        CREATE INDEX idx_ipv6_descriptor
        ON descriptor_ipv6_policy_rules(descriptor_id);
        """
    )

    conn.commit()


def condense_database(conn):

    print(
        "Selecting last Valid + Running consensus "
        "per fingerprint/month..."
    )

    conn.executescript(
        """
        DROP TABLE IF EXISTS selected;


        CREATE TABLE selected AS

        WITH ranked_consensus AS (

            SELECT
                c.*,

                ROW_NUMBER() OVER (

                    PARTITION BY
                        c.fingerprint,

                        strftime(
                            '%Y-%m',
                            c.consensus_time,
                            'unixepoch'
                        )

                    ORDER BY
                        c.consensus_time DESC,
                        c.rowid DESC

                ) AS rn

            FROM consensus_states c

            WHERE
                c.flag_valid = 1
                AND c.flag_running = 1
        )


        SELECT
            d.id AS old_id,

            c.fingerprint,
            c.digest,
            c.consensus_time,

            d.published,

            c.flag_authority,
            c.flag_bad_exit,
            c.flag_exit,
            c.flag_fast,
            c.flag_guard,
            c.flag_hs_dir,
            c.flag_middle_only,
            c.flag_no_ed_consensus,
            c.flag_stable,
            c.flag_stale_desc,
            c.flag_running,
            c.flag_valid,
            c.flag_v2_dir

        FROM ranked_consensus c

        JOIN staging_descriptors d

          ON d.digest = c.digest
         AND d.fingerprint = c.fingerprint

        WHERE c.rn = 1;
        """
    )

    count = conn.execute(
        """
        SELECT COUNT(*)
        FROM selected
        """
    ).fetchone()[0]

    print(
        f"Selected descriptor snapshots: "
        f"{count:,}"
    )

    copy_selected_descriptors(conn)
    copy_selected_rules(conn)

    conn.commit()


def copy_selected_descriptors(conn):

    conn.execute(
        """
        INSERT INTO server_descriptors (

            fingerprint,
            ipv4_address,
            or_port,
            socks_port,
            dir_port,
            platform,
            protocols,
            published,
            consensus_time,
            uptime,
            bandwidth_avg,
            bandwidth_burst,
            bandwidth_observed,
            or_address,
            or_address_port,
            allow_single_hop_exits,
            hidden_service_dir,
            hibernating,
            caches_extra_info,
            tunnelled_dir_server,
            source_descriptor_file,

            flag_authority,
            flag_bad_exit,
            flag_exit,
            flag_fast,
            flag_guard,
            flag_hs_dir,
            flag_middle_only,
            flag_no_ed_consensus,
            flag_stable,
            flag_stale_desc,
            flag_running,
            flag_valid,
            flag_v2_dir
        )

        SELECT

            d.fingerprint,
            d.ipv4_address,
            d.or_port,
            d.socks_port,
            d.dir_port,
            d.platform,
            d.protocols,
            d.published,
            s.consensus_time,
            d.uptime,
            d.bandwidth_avg,
            d.bandwidth_burst,
            d.bandwidth_observed,
            d.or_address,
            d.or_address_port,
            d.allow_single_hop_exits,
            d.hidden_service_dir,
            d.hibernating,
            d.caches_extra_info,
            d.tunnelled_dir_server,
            d.source_descriptor_file,

            s.flag_authority,
            s.flag_bad_exit,
            s.flag_exit,
            s.flag_fast,
            s.flag_guard,
            s.flag_hs_dir,
            s.flag_middle_only,
            s.flag_no_ed_consensus,
            s.flag_stable,
            s.flag_stale_desc,
            s.flag_running,
            s.flag_valid,
            s.flag_v2_dir

        FROM selected s

        JOIN staging_descriptors d
          ON d.id = s.old_id;
        """
    )

    conn.execute(
        """
        DROP TABLE IF EXISTS descriptor_map;
        """
    )

    conn.execute(
        """
        CREATE TABLE descriptor_map AS

        SELECT
            s.old_id,
            s.consensus_time,
            new.id AS new_id

        FROM selected s

        JOIN staging_descriptors old
          ON old.id = s.old_id

        JOIN server_descriptors new
          ON new.source_descriptor_file =
             old.source_descriptor_file

         AND new.consensus_time =
             s.consensus_time;
        """
    )
    # validate mappings
    duplicates = conn.execute(
        """
        SELECT
            old_id,
            consensus_time,
            COUNT(*)

        FROM descriptor_map

        GROUP BY
            old_id,
            consensus_time

        HAVING COUNT(*) > 1
        """
    ).fetchall()

    if duplicates:
        raise RuntimeError(
            "descriptor_map contains duplicate snapshot mappings"
        )

    selected_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM selected
        """
    ).fetchone()[0]

    mapped_count = conn.execute(
        """
        SELECT COUNT(*)
        FROM descriptor_map
        """
    ).fetchone()[0]

    if mapped_count != selected_count:
        raise RuntimeError(
            f"descriptor_map is incomplete: "
            f"{mapped_count:,} mappings for "
            f"{selected_count:,} selected snapshots"
        )


def copy_selected_rules(conn):

    conn.execute(
        """
        INSERT INTO descriptor_exit_policy_rules (
            fingerprint,
            descriptor_id,
            rule_order,
            action,
            address_spec,
            port_spec_start,
            port_spec_end
        )

        SELECT
            r.fingerprint,
            m.new_id,
            r.rule_order,
            r.action,
            r.address_spec,
            r.port_start,
            r.port_end

        FROM staging_exit_rules r

        JOIN descriptor_map m
          ON m.old_id = r.descriptor_id;
        """
    )


    conn.execute(
        """
        INSERT INTO descriptor_ipv6_policy_rules (
            descriptor_id,
            fingerprint,
            action,
            port_start,
            port_end
        )

        SELECT
            m.new_id,
            r.fingerprint,
            r.action,
            r.port_start,
            r.port_end

        FROM staging_ipv6_rules r

        JOIN descriptor_map m
          ON m.old_id = r.descriptor_id;
        """
    )
