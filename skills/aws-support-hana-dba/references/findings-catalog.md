# Findings catalog

Raise a finding only from this catalog. Each finding has a stable ID, a severity, the value you observed and the check that produced it. Quote them as `HANA-MEM-001 (HIGH)`. The thresholds are skill defaults: **no SAP or AWS document publishes them as limits**, so state them as defaults and let the customer's own limit override. A reading with no default here, or with no customer limit, is reported as `INFO` with the value and no severity claim. Severity meanings are in `severity-definitions.md`.

If the confirming signal is missing (a trace is off, a statistics table is empty, a grant is missing), report the finding as `INFO (unconfirmed)` and name the missing signal. Never raise a finding from an empty result.

| ID | Finding | Source check | Default trigger | Severity |
|---|---|---|---|---|
| HANA-STATE-001 | HANA is not running on a running host | `check_hana_status` | `GetProcessList` exit 4 or 1 (RED or GRAY processes), or `-10709` with processes not GREEN | CRITICAL |
| HANA-STATE-002 | HANA restarted recently | `check_hana_state_preamble` | uptime under a few hours | INFO (explains cold counters; say so) |
| HANA-STATE-003 | Gap in the statistics history | `check_hana_state_preamble` | gap over 5 min; over 30 min | MEDIUM; HIGH |
| HANA-MEM-001 | Memory used against the allocation limit | `check_hana_memory` | above 80%; above 90% | MEDIUM; HIGH |
| HANA-MEM-002 | Long transaction blocks version cleanup (MVCC) | `check_hana_garbage_collection` | oldest transaction older than 1 h; older than 8 h | MEDIUM; HIGH |
| HANA-MEM-003 | Out-of-memory evidence | `check_hana_trace_files`, `check_hana_internal_events` | `out of memory` text, a crash dump or an out-of-memory alert in the window | HIGH (CRITICAL if HANA went down) |
| HANA-LOCK-001 | Blocked transaction | `check_hana_blocked_transactions` | blocked longer than 60 s; longer than 600 s | MEDIUM; HIGH |
| HANA-SQL-001 | Long-running or dominant statement | `check_hana_long_running_statements`, `check_hana_sql_plan_cache` | no published limit: workload-specific | INFO |
| HANA-BKP-001 | Last successful full data backup is old | `check_hana_backup_status` | older than 7 days; older than 30 days or none | MEDIUM; HIGH |
| HANA-BKP-002 | Backup failure | `check_hana_backup_status` | any failed or canceled backup in 24 h; no successful log backup in 1 h | MEDIUM; HIGH |
| HANA-DSK-001 | Data volume filling | `check_hana_disk_usage` | above 80%; above 90% | MEDIUM; HIGH |
| HANA-DSK-002 | Log volume filling | `check_hana_disk_usage`, `check_hana_redo_log` | above 70%; above 90% (HANA freezes near 100%) | MEDIUM; CRITICAL |
| HANA-DSK-003 | Trace volume filling | `check_hana_disk_usage` | above 70%; above 90% | MEDIUM; HIGH |
| HANA-IO-001 | Slow data writes | `check_hana_io_statistics` | average write above 50 ms; above 200 ms, with at least 100 writes | MEDIUM; HIGH |
| HANA-IO-002 | Slow savepoint critical phase | `check_hana_savepoints` | above 2 s; above 10 s | MEDIUM; HIGH |
| HANA-LIC-001 | Licence expiry | `check_hana_license_status` | under 30 days; under 7 days or expired | MEDIUM; HIGH |
| HANA-ALR-001 | HANA alert | `check_hana_alerts`, `check_hana_alert_history` | rating 3 (medium); rating 4 (high) | MEDIUM; HIGH |
| HANA-CFG-001 | Parameter or configuration change in the window | `check_hana_parameter_history`, `check_hana_config_change_history`, `check_hana_ini_files` | a change precedes the symptom | INFO (evidence of correlation, not a cause by itself) |
| HANA-AUD-001 | Direct DDL outside system schemas | `check_hana_ddl_changes` | any in the window | MEDIUM |
| HANA-AUD-002 | Auditing effectively off | `check_hana_audit_trail` | the highest layer sets `global_auditing_state` to false | INFO (policy decision of the customer) |
| HANA-REPL-001 | Replication not in sync | `check_hana_replication_status` | `ERROR` or `UNKNOWN` status, exit code 11 or 12, or `SFAIL`; secondary not fully recoverable | HIGH (hand over to the failover and cluster owner) |
| HANA-REPL-002 | Replication catching up, or delayed | `check_hana_replication_status` | `SYNCING` or `INITIALIZING`; `SHIP_DELAY_SEC` above 60 s sustained | INFO; MEDIUM |

Rules for using the catalog:
- A finding records the observed value, the host, the UTC time and the threshold source ("skill default" unless the customer gave a limit).
- One finding per cause. A restart (`HANA-STATE-002`) explains many other readings: report it first and say which readings it explains.
- Do not combine findings into a score. Do not raise a finding for a check that did not run.
