# MySQL Upgrade Blockers — 5.7 → 8.0

> **Pre-attempt heuristic — NOT authoritative.** Flags likely blockers from the
> parameter group before an attempt. The authoritative pre-check is the engine's
> own dry-run (Phase 2: `PrePatchCompatibility.log` / `upgrade-prechecks.log`) and
> MySQL Shell `util.checkForServerUpgrade()`. Never report "safe to upgrade" from
> this list alone. Verify each entry against the MySQL 8.0 release notes.

## API-detectable (read from the parameter group)
| Parameter | Risk | Why |
|---|---|---|
| `query_cache_type` or `query_cache_size` set | BLOCKER | Query cache removed in 8.0 — must unset. |
| `sql_mode` contains `NO_AUTO_CREATE_USER` or another mode removed in 8.0 (`DB2`, `MAXDB`, `MSSQL`, `MYSQL323`, `MYSQL40`, `ORACLE`, `POSTGRESQL`, `NO_FIELD_OPTIONS`, `NO_KEY_OPTIONS`, `NO_TABLE_OPTIONS`) | BLOCKER | These modes were removed in 8.0 and an 8.0 server rejects them. Drop them from the value in the new `mysql8.0` group. Verify the list against the 8.0 release notes. |
| `innodb_file_format` set | BLOCKER | Removed in 8.0 (Barracuda only). |
| `innodb_large_prefix` set | BLOCKER | Removed in 8.0 (always ON). |
| `innodb_undo_logs` set | BLOCKER | Removed — renamed `innodb_rollback_segments`. |
| `tx_isolation` set | WARN | Renamed `transaction_isolation` in 8.0. ⚠️ One RDS precheck run classified this ERROR — confirm the severity with the base-skill author (Will) / against the live dry-run before finalizing. |
| `log_syslog` set | WARN | Removed in 8.0. |
| `innodb_supports_xa` set | WARN | Removed in 8.0 (always ON). |
| `binlog_format` = STATEMENT | WARN | ROW is default in 8.0; STATEMENT deprecated. |
| `show_compatibility_56` set | WARN | Removed in 8.0. |
| Previous-generation instance class | BLOCKER | Migrate to a current-gen class before upgrade. |

## Requires-SQL (flag for a MySQL Shell checker run)
| Check | Risk | What to tell the user |
|---|---|---|
| Obsolete data types / functions | BLOCKER | Run `mysqlsh util.checkForServerUpgrade()`. |
| Orphan tables (`.frm` without `.ibd`) | BLOCKER | MySQL Shell checker. |
| Foreign-key constraint names > 64 chars | BLOCKER | MySQL Shell checker. |
| utf8mb3 usage | WARN | Plan migration to utf8mb4. |
| Removed 8.0 features (GROUP BY ASC/DESC, `\N` as NULL alias, etc.) | BLOCKER | MySQL Shell checker. |
| Non-native partitioned tables | BLOCKER | MySQL Shell checker. |
