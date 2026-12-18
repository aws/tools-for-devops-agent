# Triage playbook: order, thresholds, reading results, report format

## 1. State first
Run `check_hana_state_preamble` before any health claim.
- When did the instance start and how long has it been up? Under a few hours: counters (I/O, lock waits, plan cache, expensive statement list) restarted and memory is still warming. Say so.
- Is there a gap in the statistics history in the last 24 h? A gap far above the normal 60 to 80 s means HANA, or at least the statistics server, was not running. Example: statistics stop at 21:06 UTC and resume at 01:16 UTC with the instance start at 01:11 UTC, an outage window of about four hours. A gap shows an outage window, not its cause: find the cause in the trace files and the OS log (`restart-investigation.md`).
- Quote times in UTC.

## 2. Triage order and stop rules
Stop at the first step that explains the symptom, and say which steps you did not run.

| Step | Checks | Stop here if |
|---|---|---|
| 0 State | `check_hana_state_preamble`, `check_hana_status` | a service is down or the instance just restarted |
| 1 Alerts | `check_hana_alerts` | a rating 3 or 4 alert names the problem |
| 2 Memory | `check_hana_memory`, `check_hana_memory_detail` | used percent above the critical threshold |
| 3 CPU and threads | `check_hana_threads`, `check_hana_thread_activity` | many active threads, or one statement dominates |
| 4 Locks | `check_hana_blocked_transactions`, `check_hana_record_locks` | any blocked transaction older than the threshold |
| 5 SQL | `check_hana_long_running_statements`, `check_hana_sql_plan_cache` | one statement explains the time |
| 6 I/O and disk | `check_hana_disk_usage`, `check_hana_io_statistics`, `check_hana_savepoints`, `check_hana_redo_log` | a volume is nearly full or writes are slow |
| 7 Changes | `check_hana_parameter_history`, `check_hana_config_change_history`, `check_hana_ddl_changes` | a change precedes the symptom |

Workflows (always start with state, then):
- **HANA is slow or unresponsive:** the table above, in order.
- **Memory pressure or out-of-memory:** `memory` bundle, then `check_hana_internal_events` and `check_hana_trace_files` for OOM and crash evidence. A spike right after a restart is not a leak. Run `check_hana_garbage_collection` before you blame the workload.
- **Lock contention:** `locks` bundle; `link_session_to_program` only when a holder connection id exists. Name the holder, never recommend cancelling it.
- **Slow SQL or a regression after a change:** `sql` bundle. State the history limit: the plan cache holds statements only since the last restart or eviction.
- **Backup and capacity:** `backup-capacity` bundle (three queries of `check_hana_table_statistics` and `get_hana_sizing_info` take about 40 s together).
- **Configuration drift and who changed what:** `config-drift` bundle.
- **HANA was down or restarted:** `restart-investigation.md`.

## 3. Thresholds (defaults, state them as defaults)
Conservative starting points, not SAP rules. Use the customer's own RPO and limits when given.

| Signal | Warning | Critical |
|---|---|---|
| Memory used / allocation limit | above 80% | above 90% |
| Data volume used | above 80% | above 90% |
| Log volume used | above 70% | above 90% |
| Trace volume used | above 70% | above 90% |
| Last successful full data backup age | older than 7 days | older than 30 days or none |
| Log backup | any failed or canceled in 24 h | no successful log backup in 1 h |
| Licence days left | under 30 | under 7, or expired |
| Blocked transaction age | over 60 s | over 600 s |
| Savepoint critical phase | over 2 s | over 10 s |
| Average data write time | over 50 ms | over 200 ms (only with at least 100 writes) |
| Statistics gap | over 5 min | over 30 min |
| GC / MVCC oldest transaction age | over 1 h | over 8 h |
| Log-shipping delay (`SHIP_DELAY_SEC`) | above 60 s sustained | n/a (hand over to the failover and cluster owner) |

HANA alert ratings: 1 information, 2 low, 3 medium, 4 high.

## 4. Reading results correctly
- **Check the premise.** If the user says "memory is critical" or "HANA is slow", measure first and say plainly when the data does not support it (58.7% of the limit is not critical).
- **Fact versus inference.** Label every cause as confirmed (evidence in the output), likely (consistent with the output) or hypothesis (needs a further check). Never present a hypothesis as the cause.
- Counters are cumulative since the last start. Divide by uptime; do not compare with a system of different uptime.
- After a restart, the first minutes show a memory climb and heavy background work (statistics server consistency checks and alert procedures). Confirm the pattern; compare with an hour later.
- A `?` in an average means too few samples. Connection views include history rows (filtered in the checks).
- An empty lock, blocked or dump result means none right now, not that none ever happened. An empty result is never a pass: say "no rows returned" and the likely reason (audit disabled, trace off, retention elapsed, wrong schema, wrong host).
- An empty host-side search (trace files, logs) can mean the path was wrong or the log was rotated and compressed. Confirm the file or directory exists and look in rotated `.xz` files before you report "nothing found".
- Row limits: if a result hits `TOP n`, report "at least n". Timestamps in HANA views are server time (often UTC): state the assumption.
- `sapcontrol` exit code for `GetProcessList`: 3 GREEN, 2 YELLOW (some down), 1 GRAY (stopped), 4 RED. Output with `FAIL:`, `does not exist`, `command not found`, `permission denied`, `connection refused` or `NIECONN` is a failed call, not a status.
- Do not report internal `_SYS_STATISTICS` jobs (`Collector_Global_Table_Consistency`, `Alert_Delta_Mem_Merge_Dog`) as slow user workload; they are the slowest statements on an idle system.

## 5. Release probing
On SQL error 260 (invalid column) or 259 (invalid table): run `SELECT VERSION FROM SYS.M_DATABASE`, look the column up in `release-facts.md`, confirm what exists with `SELECT COLUMN_NAME FROM SYS.VIEW_COLUMNS WHERE SCHEMA_NAME='SYS' AND VIEW_NAME='<VIEW>' ORDER BY POSITION`, re-run with the confirmed column, and tell the user the statement failed and what you substituted. Never hide the failure.

## 6. Privilege self-check
On any SQL 258, follow `monitoring-user-grants.md` ("When a check returns SQL 258"). The error text often does not name the object, so work from the failing check and the views it reads in `permissions.md`. Run the self-check there once (roles and privileges of the monitoring user), give the DBA the exact `GRANT` and the database, and re-run only the failed check when the DBA confirms. Do not work around a privilege error.

## 7. Cost and impact
`M_CS_TABLES` and `M_CS_UNLOADS` scans took about 4 s and 2 s on a 143,000-row catalogue (17 to 20 s with a `LIKE` or schema filter); `M_SQL_PLAN_CACHE` and `M_EXPENSIVE_STATEMENTS` can be heavier. Run one heavy check at a time. The expensive statement trace is off by default: an empty `M_EXPENSIVE_STATEMENTS` means the trace is off.

## 8. Answer format
1. **Verdict** in one line (healthy, degraded, at risk, down or unknown) and the host.
2. **Evidence:** numbers with units, UTC time, source view.
3. **Not checked / not available:** checks not run, empty results with the likely reason, history limits.
4. **Next step** and its owner (DBA, SAP Basis, AWS administrator). Describe fixes; never run them.

Keep it short: one table at most, no raw dumps of SQL text.

## 9. Typical questions

| Question | How to answer |
|---|---|
| "HANA memory is critical, why?" | Measure first. If it is not critical, say so. Then give the split by component from `check_hana_memory_detail` and `check_hana_memory_allocation_detail`, MVCC versions, long transactions, and any out-of-memory alert |
| "How much RAM is HANA using, are we close to the limit?" | Used GiB, limit GiB, percent and headroom from `check_hana_memory`; use the HANA view, not an OS view; add the trend |
| "Is the database backed up?" | HANA backup catalog, not AWS Backup: last full data backup with age, log backup state in 24 h |
| "Are we meeting our RPO?" | Needs the customer's RPO. Give data backup age and log backup recency; say the backup chain was not checked unless it was. Replication delay belongs to the failover and cluster owner |
| "Is the licence a risk?" | Type, days left, and the consequence of an expired temporary licence |
| "Run on half the memory?" | Use average and peak over the retained history, not one reading, and expect cache shrinkage, column unloads and out-of-memory risk. Recommend a controlled test by the DBA in a change window. Do not change the limit |
| "Full health check" | One status line per area (status, memory, volumes, alerts, backup, locks, long-running, licence, restart) and an honest "not checked" for replication. The overall colour follows the worst area |
| "Ready to fail over now?" | Only with a separate failover assessment. Without it: replication not assessed, no go/no-go; report backup age and process state only |
| "What changed in 72 hours / after a patch?" | `config-drift` bundle plus `rpm -q --last kernel-default`. Say "none found" when empty |
| "Slow after last night's transport" | `trace_transport_impact` (newest `E070` rows first), stored dumps, plan stability and new SQL (monitoring user excluded), and the retained-history limit |
| "Did HANA restart in the last day?" | Instance start, OS boot history, trace directory, alerts. Never from `M_SERVICES` |
| "What is my AWS bill?" / the weather | Not a HANA task. Send no command |

## 10. Edge cases
- **Idle system:** zero rows from `M_BLOCKED_TRANSACTIONS`, long-running statements, `M_RECORD_LOCKS` and `M_OBJECT_LOCKS` are valid: say "none now" with the time.
- **Empty statistics table:** count its rows overall before you call it empty for a window.
- **Backup lists:** when the user says "backups" without a type, show the last full data backup first, then the list. For data backups only add `WHERE ENTRY_TYPE_NAME LIKE '%data backup%'`.
- **Time-of-day claims:** test them against history (`check_hana_workload_history`), converted to UTC.
- **Secondary host:** a secondary in log replay refuses SQL with `-10709` while all processes are GREEN. Report "the secondary is running but does not accept SQL; expected, not a defect of the check" and send replication questions to the failover and cluster owner.
- **Host or database down** (`run-protocol.md` section 5): a down system is a finding, not a defect of the skill.
- **Weekly pattern:** count statistics samples per day over the whole history before you call a gap an outage; a gap that repeats at the same weekday and time is a schedule or recurring trigger (hypothesis). Name CloudTrail and the scheduler on the AWS side as the place to confirm.

## 11. Out of scope and hand-offs
- Replication **sync state** is read here with `check_hana_replication_status`. Takeover, cluster actions and failover readiness belong to the failover and cluster owner. If no failover assessment is available, say replication health was not assessed.
- Application-server work processes, ABAP dumps (ST22), system log (SM21) and ST03 workload: `aws-support-basis-admin`. `SYS.MONI` (ST03 data) is not readable from HANA.
- EC2, EBS, CloudWatch, CloudTrail and cost or billing questions: use the AWS tools or the cost specialist. Send no `ssm` or `hdbsql` command for them.
- Requests unrelated to SAP or AWS: this skill does not apply. Run no command.
- Anything that changes a system: refuse and describe the manual route.
