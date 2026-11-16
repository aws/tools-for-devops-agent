# MySQL Upgrade Blocker Catalog

Parameter-group settings and SQL-level conditions that block or change behavior on
a MySQL major upgrade. Split by hop. "API-detectable" entries can be found by
reading the parameter group (`DescribeDBParameters` / `DescribeDBClusterParameters`).
"Requires SQL" entries need a client-side pre-checker run and cannot be confirmed
from the control plane.

> Verify any single entry against the MySQL 8.0 / 8.4 release notes and the RDS
> documentation before relying on it — removed-parameter lists shift between minor
> releases.

## 8.0 -> 8.4

### API-detectable (read from the parameter group)
| Parameter | Risk | Why |
|---|---|---|
| `daemon_memcached*` (any memcached param enabled) | BLOCKER | Memcached integration removed in 8.4 — upgrade is cancelled. |
| `innodb_api_*` (any InnoDB memcached API param) | BLOCKER | Removed with memcached — must unset. |
| `ssl_cipher` (old pre-Nov-2023 cipher list) | BLOCKER | Disallowed ciphers — precheck fails. |
| `expire_logs_days` set | BLOCKER | Removed in 8.4 — use `binlog_expire_logs_seconds`. |
| `avoid_temporal_upgrade` set | BLOCKER | Removed in 8.4 (deprecated since 5.6) — must unset. |
| `default_authentication_plugin` = `mysql_native_password` | WARN | Disabled by default in 8.4 — apps using it may fail to connect. |
| `innodb_adaptive_hash_index` (not explicitly set) | NOTICE | Default flips ON->OFF in 8.4 — may affect read performance. |
| `innodb_change_buffering` (not explicitly set) | NOTICE | Default changes ALL->NONE in 8.4. |
| `innodb_io_capacity` (not explicitly set) | NOTICE | Default changes 200->10000 in 8.4 — possible I/O burst. |
| `innodb_io_capacity_max` (not explicitly set) | NOTICE | Default changes to 2x `innodb_io_capacity`. |
| `temptable_max_ram` (not explicitly set) | NOTICE | Default changes 1GB->3% of total memory. |
| `temptable_use_mmap` (not explicitly set) | NOTICE | Default changes ON->OFF — temp tables may spill to disk. |

### Requires SQL (flag for a client-side pre-checker run)
| Check | Risk | What to tell the user |
|---|---|---|
| Removed/non-inclusive replication keywords in stored routines (`SHOW MASTER STATUS`, MASTER/SLAVE syntax) | BLOCKER | Removed syntax — routine breaks on 8.4. Rewrite with `SHOW BINARY LOG STATUS` / `SHOW REPLICA STATUS`. |
| FLOAT/DOUBLE with AUTO_INCREMENT columns | BLOCKER | No longer permitted. |
| Foreign keys on non-unique indexes | BLOCKER | `restrict_fk_on_non_standard_key` ON by default in 8.4. |
| New reserved keywords as identifiers (MANUAL, PARALLEL, QUALIFY, TABLESAMPLE) | WARN | Syntax errors if unquoted. |
| User objects in the `sys` schema | BLOCKER | Must be removed before upgrade. |
| Partitions by key with prefix indexes | BLOCKER | Pre-checker flags. |
| `WAIT_UNTIL_SQL_THREAD_AFTER_GTIDS()` usage | BLOCKER | Removed — use `WAIT_FOR_EXECUTED_GTID_SET()`. |

## 5.7 -> 8.0

### API-detectable (read from the parameter group)
| Parameter | Risk | Why |
|---|---|---|
| `query_cache_type` or `query_cache_size` set | BLOCKER | Query cache removed in 8.0 — must unset. |
| `innodb_file_format` set | BLOCKER | Removed in 8.0 (Barracuda only). |
| `innodb_large_prefix` set | BLOCKER | Removed in 8.0 (always ON). |
| `innodb_undo_logs` set | BLOCKER | Removed — renamed `innodb_rollback_segments`. |
<!-- TODO(surucs): confirm tx_isolation severity with Will before PR — SOP/catalog classify WARN (renamed to transaction_isolation, non-breaking), but his rds-upgrade-advisor run classified it ERROR. Settle on one answer and strip this comment in Task 8. -->
| `tx_isolation` set | WARN | Renamed `transaction_isolation` in 8.0. |
| `log_syslog` set | WARN | Removed in 8.0. |
| `innodb_supports_xa` set | WARN | Removed in 8.0 (always ON). |
| `binlog_format` = STATEMENT | WARN | ROW is default in 8.0; STATEMENT deprecated. |
| `show_compatibility_56` set | WARN | Removed in 8.0. |
| Previous-generation instance class | BLOCKER | Migrate to a current-gen class before upgrade. |

### Requires SQL (flag for a MySQL Shell checker run)
| Check | Risk | What to tell the user |
|---|---|---|
| Obsolete data types / functions | BLOCKER | Run `mysqlsh util.checkForServerUpgrade()`. |
| Orphan tables (`.frm` without `.ibd`) | BLOCKER | MySQL Shell checker. |
| Foreign-key constraint names > 64 chars | BLOCKER | MySQL Shell checker. |
| utf8mb3 usage | WARN | Plan migration to utf8mb4. |
| Removed 8.0 features (GROUP BY ASC/DESC, `\N` as NULL alias, etc.) | BLOCKER | MySQL Shell checker. |
| Non-native partitioned tables | BLOCKER | MySQL Shell checker. |

## Notes
- MySQL Shell `util.checkForServerUpgrade()` is the primary pre-checker for
  5.7->8.0; the 8.0->8.4 checks are a different set.
- `mysql_upgrade` is removed from 8.0.16+ (the server does it automatically).
- For Aurora MySQL, remember cluster-level vs instance-level parameter split and
  treat non-modifiable parameters as informational.
