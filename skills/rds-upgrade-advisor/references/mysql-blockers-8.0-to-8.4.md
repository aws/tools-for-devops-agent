# MySQL Upgrade Blockers — 8.0 → 8.4

> **Pre-attempt heuristic — NOT authoritative.** Flags likely blockers from the
> parameter group before an attempt. The authoritative pre-check is the engine's
> own dry-run (Phase 2: `PrePatchCompatibility.log` / `upgrade-prechecks.log`).
> Never report "safe to upgrade" from this list alone. Verify each entry against
> the MySQL 8.4 release notes before relying on it.

## API-detectable (read from the parameter group)
| Parameter | Risk | Why |
|---|---|---|
| `daemon_memcached*` (any memcached param enabled) | BLOCKER | Memcached integration removed in 8.4 — upgrade is cancelled. |
| `innodb_api_*` (any InnoDB memcached API param) | BLOCKER | Removed with memcached — must unset. |
| `ssl_cipher` (old pre-Nov-2023 cipher list) | BLOCKER | Disallowed ciphers — precheck fails. |
| `expire_logs_days` set | BLOCKER | Removed in 8.4 — use `binlog_expire_logs_seconds`. |
| `avoid_temporal_upgrade` set | BLOCKER | Removed in 8.4 (deprecated since 5.6) — must unset. |
| `default_authentication_plugin` = `mysql_native_password` | WARN | Disabled by default in 8.4 — apps using it may fail to connect. |
| `innodb_adaptive_hash_index` (not explicitly set) | NOTICE | Default flips ON→OFF in 8.4 — may affect read performance. |
| `innodb_change_buffering` (not explicitly set) | NOTICE | Default changes ALL→NONE in 8.4. |
| `innodb_io_capacity` (not explicitly set) | NOTICE | Default changes 200→10000 in 8.4 — possible I/O burst. |
| `innodb_io_capacity_max` (not explicitly set) | NOTICE | Default changes to 2x `innodb_io_capacity`. |
| `temptable_max_ram` (not explicitly set) | NOTICE | Default becomes 3% of total memory, clamped to a 1 GiB minimum and 4 GiB maximum (was always 1 GiB). Small instances keep 1 GiB. It only grows on larger instances. |
| `temptable_max_mmap` (not explicitly set) | NOTICE | Default changes 1 GiB→0 (mmap temp files disabled). |
| `temptable_use_mmap` (not explicitly set) | NOTICE | Default changes ON→OFF — temp tables that outgrow `temptable_max_ram` go to InnoDB on-disk temp tables instead of mmap files. |

## Requires-SQL (flag for a client-side pre-checker run)
| Check | Risk | What to tell the user |
|---|---|---|
| Removed/non-inclusive replication keywords in stored routines (`SHOW MASTER STATUS`, MASTER/SLAVE syntax) | BLOCKER | Removed syntax — routine breaks on 8.4. Rewrite with `SHOW BINARY LOG STATUS` / `SHOW REPLICA STATUS`. |
| FLOAT/DOUBLE with AUTO_INCREMENT columns | BLOCKER | No longer permitted. |
| Foreign keys on non-unique indexes | BLOCKER | `restrict_fk_on_non_standard_key` ON by default in 8.4. |
| New reserved keywords as identifiers (MANUAL, PARALLEL, QUALIFY, TABLESAMPLE) | WARN | Syntax errors if unquoted. |
| User objects in the `sys` schema | BLOCKER | Must be removed before upgrade. |
| Partitions by key with prefix indexes | BLOCKER | Pre-checker flags. |
| `WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS()` usage | BLOCKER | Removed — use `WAIT_FOR_EXECUTED_GTID_SET()`. |
