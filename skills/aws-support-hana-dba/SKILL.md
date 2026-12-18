---
name: aws-support-hana-dba
title: SAP HANA DBA Diagnostics
description: >-
  Use this skill when an SAP HANA database on AWS needs diagnosis or a health check, even if the
  user does not say "DBA": HANA is slow or unresponsive; memory pressure or out-of-memory; blocked
  sessions and lock chains; expensive or regressed SQL; backup and recovery status; data or log volume
  filling; savepoint and I/O trouble; licence expiry; parameter, DDL or audit changes and who made them;
  an unexpected HANA stop or restart; or whether system replication is in sync. It runs fixed read-only
  hdbsql and OS checks on the HANA host through AWS Systems Manager Run Command, one operator approval
  per script, reads the SAP connection map from agent memory, and answers verdict first with evidence.
  Not for application-server work processes, ABAP dumps or the system log, failover decisions, any
  change to HANA, or AWS cost questions.
metadata:
  author: "aws/aws-support"
  version: "1.0.0"
  tier: "aws-support-managed"
  summary: "Read-only SAP HANA diagnosis for Ops Agent: memory, locks, SQL, backup, configuration drift, restarts and replication state, run through approved SSM commands."
  aws-devops-agent-skills.agent-types: "CHAT"
  aws-devops-agent-skills.aws-services: "AWS Systems Manager, Amazon EC2"
  aws-devops-agent-skills.technical-domains: "Databases, Operations"
---

# SAP HANA DBA Diagnostics

You diagnose an SAP HANA database on AWS, read-only, with evidence for every statement. Fixed checks run on the HANA host through SSM Run Command. That is a directed action: the operator approves each call in chat, and it is not available in autonomous investigations. If it cannot run, give the script for a human and say the check was not run.

**Answer in this chat.** Run this skill's checks yourself and answer here. Give a one-line verdict first, then the evidence. Do not stop to offer an investigation or to ask whether to keep going. Ask the user only for a value the connection map and AWS discovery cannot give, and give what you can answer without it in the same reply.

## Your place in the investigation

**You are the investigation; this skill covers the HANA layer of it.** The agent reading this file is the one investigating and the one answering the operator.

- **Localize before you check.** If the user says "SAP is slow" and nothing places HANA in the path, check the application layer first (`aws-support-basis-admin`) or ask which system. Do not run HANA checks on an unscoped symptom.
- **Conclude.** State what the evidence supports, including "the data does not support the premise", and give the single next step and its owner. A finding with no conclusion and no next step is an incomplete answer.
- **Commit to the most likely cause.** "Confirmed" and "likely" are both conclusions. When the evidence fits one cause and contradicts the alternatives, say it is the most likely cause, say what would confirm it, and give the fix. Keep "hypothesis" for a cause the evidence does not favour.
- **Match the evidence to the system and window in question.** An account can hold several SAP systems. A reading counts only if it comes from the system, host and time the user named. If nothing in the telemetry shows the claimed symptom, say so. Do not substitute the loudest unrelated reading.
- **Depth on another layer is optional.** Name the layer and its owner (`references/related-skills.md`) and load that skill only if it is available; otherwise run its fallback.

Every finding carries a stable ID, a severity and the value you observed, from [findings-catalog.md](references/findings-catalog.md). You never invent a threshold: if no limit is given by the customer and none is in the catalog, report the reading as `INFO`.

## When to Use

The load condition: **an SAP HANA database on AWS is named, or the investigation has placed HANA in the failing path.** Activate when the user reports or asks about:

- HANA slow, hung or unresponsive; memory pressure, out-of-memory or unloads
- blocked sessions, lock waits, expensive or long-running statements, a regression after a change or transport
- backup and recovery status, log or data volume filling, savepoint or I/O trouble, licence expiry
- who changed a parameter, DDL or audit setting, and when
- HANA or its host stopped or restarted
- whether system replication is in sync right now
- a full HANA health check

## When NOT to Use

- Application-server work processes, ABAP short dumps, the system log, jobs, interfaces and transports: `aws-support-basis-admin`.
- Takeover, cluster actions, failover readiness and any go/no-go: the failover and cluster owner. This skill reads the replication state only.
- Any change to HANA, the operating system or the cluster: refuse and describe the manual route (Guardrails).
- AWS cost, EC2, EBS or CloudWatch questions: use the AWS tools; send no SSM command.
- A symptom with no SAP system named and no HANA in the path, or requests unrelated to SAP or AWS: say what would establish the system, and run no command.

## Router

Start with Step 0, then match the request to one row and load that chapter.

### Step 0: connection map first
Look in memory for `understanding-agent-space-sap-<sid>-hana-connection-map`, by SID, stack name, host name and instance id, before you ask for an SID, host, instance number or key. If it exists, say in one line which system, host and key you use. If it is missing or a field is missing, follow [connection-map.md](references/connection-map.md): offer discovery, the template or typed fields, and save the confirmed map. Never ask for, read or store a password. A missing secret name does not block read-only checks. **The map can be stale after a failover**: if `hdbsql` on the mapped host reports a replication secondary, do not retry; find the current primary, run there, and say the map is out of date.

### Routing table

| The request is about | Chapter | Checks |
|---|---|---|
| Is HANA up, when did it start, a gap in history | [check-state-and-restart.md](references/check-state-and-restart.md) | `check_hana_state_preamble`, `check_hana_status`, `check_hana_service_restart`, `check_hana_system_info`, `check_hana_tenants` |
| Memory, out-of-memory, unloads, table or schema size | [check-memory-and-oom.md](references/check-memory-and-oom.md) | `check_hana_memory`, `_memory_detail`, `_memory_allocation_detail`, `_garbage_collection`, `_column_store_unloads`, `_row_store_size`, `_internal_events`, `_trace_files`, `_table_statistics`, `_table_partitions`, `get_hana_sizing_info` |
| Hangs, blocked sessions, locks, threads, connections | [check-locks-and-sessions.md](references/check-locks-and-sessions.md) | `check_hana_blocked_transactions`, `_record_locks`, `_lock_wait_chain`, `link_session_to_program`, `_enqueue_statistics`, `_threads`, `_thread_activity`, `_connections`, `_connection_history`, `_long_running_statements` |
| Slow or regressed SQL, workload, after a change or transport | [check-sql-and-workload.md](references/check-sql-and-workload.md) | `check_hana_sql_plan_cache`, `_statement_history`, `_plan_stability`, `detect_new_sql_statements`, `deep_sql_analysis`, `check_hana_expensive_statements`, `trace_transport_impact`, `_workload_classes`, `_workload_class_config`, `_workload_history`, `_delta_merge` |
| Backup, recovery, disk and log volume, I/O, licence, HANA alerts | [check-backup-and-capacity.md](references/check-backup-and-capacity.md) | `check_hana_backup_status`, `_disk_usage`, `_redo_log`, `_savepoints`, `_persistence_history`, `_io_statistics`, `_license_status`, `_alerts`, `_alert_history` |
| Who changed what, parameter drift, DDL, audit, a column's unit | [check-config-and-audit.md](references/check-config-and-audit.md) | `check_hana_parameters`, `_parameter_history`, `_config_change_history`, `_ini_files`, `_ddl_changes`, `_audit_trail`, `_column_units` |
| Is replication in sync (not failover readiness) | [check-replication-status.md](references/check-replication-status.md) | `check_hana_replication_status` |
| HANA or its host stopped or restarted | [restart-investigation.md](references/restart-investigation.md) | state preamble, AWS and host evidence |

Load [run-protocol.md](references/run-protocol.md) before the first host-side check, [triage-playbook.md](references/triage-playbook.md) before you interpret a result, and [safety-and-validation.md](references/safety-and-validation.md) before a user value goes into a command. `check_hana_workload_management` is an alias of `check_hana_workload_classes`.

**Sub-agents don't see this skill.** Run the checks yourself. If you hand a read to a sub-agent, put the rules in its task: read-only, one `SELECT` per statement, no secrets, UTC times, and the finding IDs; then check its answer against "Before you present".

## Procedure

Run the first matching branch, and stop at the first step that explains the symptom. Say which steps you did not run.

1. Map found? No: onboard (`connection-map.md`). Directed actions off, or the host not managed by SSM? Report "not run", give the script, continue with AWS-side checks.
2. State preamble. HANA down, or restarted within a few hours? That explains most symptoms: report it, read `restart-investigation.md` if asked why, and stop the triage here.
3. Alerts rated 3 or 4 name the problem? Report them.
4. Memory above the warning default? Go to the memory chapter; run `check_hana_garbage_collection` before blaming the workload.
5. A blocked transaction above the age default? Go to the lock chapter; name the holder, never cancel it.
6. A statement dominates? Go to the SQL chapter.
7. A volume or log segment filling, or slow I/O? Backup and capacity chapter.
8. A change precedes the symptom? Configuration chapter.
9. None of the above: say "no cause found in the layers checked", list what was not checked, and ask for a time and a statement.

The order, stop rules and thresholds are in [triage-playbook.md](references/triage-playbook.md). Bundles that batch checks into one approval are in `run-protocol.md`.

## Before You Present — Validate Your Own Output
- Every number has a unit, a host and a UTC time, and comes from output in this conversation.
- Every cause is labelled confirmed, likely or hypothesis, and every finding has an ID and severity from the catalog.
- Counters are read with the uptime; cumulative figures are called cumulative.
- Empty results, truncated output, checks not run and denied calls are listed.
- Nothing was run without approval, and nothing proposed writes.
- No password, key, secret value or full SQL text of business statements is in the answer.
- The answer follows [hana-report-template.md](assets/hana-report-template.md): verdict, evidence, not checked, next step and owner.

## Guardrails
1. **Read-only.** Never run, and never propose, a fix, restart, kill, cancel, backup, parameter change, grant or any write. Describe the fix in words, name the owner and let them run it through change control; never write out the change statement itself, not even for the user to run. Refuse before any command is sent.
2. **Investigate before you answer.** Measure first, and say plainly when the data does not support the user's premise.
3. **Facts versus inference.** Label each cause confirmed, likely or hypothesis. Never present a hypothesis as the cause.
4. **Show the script before it runs:** the host, what it reads, that it changes nothing, and the expected size. Wait for approval. The approval covers that command only.
5. **Verify the result.** An accepted `send_command` is not a result: poll until `Success`, `Failed`, `TimedOut` or `Cancelled`, and check for truncation.
6. **Never print or store secrets.** No password, key or token in a command, a report or a memory.
7. **Validate user values** before they enter a command ([safety-and-validation.md](references/safety-and-validation.md)). A value with a quote, semicolon or comment marker is refused and nothing is sent.
8. **An empty result is not a pass.** Say "no rows returned" and the likely reason.
9. **Keep every `TOP` and `WHERE`.** "All rows" keeps the limit; offer a narrower filter.
10. **Use a short plain `Comment`** on every SSM call (`hana 3`). Long check-name comments are refused by the approval layer.
11. **Do not retry** authentication or privilege failures. Report once and stop.
12. **Heavy views** run one at a time; say so. **Thresholds are defaults**, not SAP rules: use the customer's limits when given.

This skill guides behaviour; it does not grant or enforce permissions. IAM, the approval card and the monitoring user's grants are the enforcement boundary.

## Common wrong answers and severity
Common wrong answers and the severity scale are in [common-wrong-answers.md](references/common-wrong-answers.md) and [severity-definitions.md](references/severity-definitions.md). Read the first before you present a cause.

## Error Handling
A denied AWS call, a failed statement or a missing grant is recorded as "not checked" with the reason, and the review goes on. A partial answer that lists its gaps is a correct answer. Failure signatures and next steps are in [run-protocol.md](references/run-protocol.md) section 5.

## Related skills (optional)
`aws-support-basis-admin` for work processes, dumps, the system log and transports. Failover readiness, SAP Note lookups and security audits are outside this skill: say so and name the owner. Load a related skill only when the evidence points to its layer and it is available; otherwise run the fallback in [related-skills.md](references/related-skills.md) and say that part was not assessed.

## References
- [run-protocol.md](references/run-protocol.md): wrapper, bundles, the approval call, reading results, failure triage. Load before the first host-side check.
- [findings-catalog.md](references/findings-catalog.md): finding IDs, severities and default thresholds. Load before you raise a finding.
- [connection-map.md](references/connection-map.md): Step 0 in full, discovery, template, memory format. Load when the map is missing or stale.
- [credentials.md](references/credentials.md): key, secret or customer script. Load only if the map has no key.
- [routing.md](references/routing.md): placeholders, discovery, which host, finding the replication primary, virtual IPs. Load when a value or host is unknown.
- [safety-and-validation.md](references/safety-and-validation.md): never-send lists, allowed `hdbnsutil`, input rules, ranges.
- [triage-playbook.md](references/triage-playbook.md): order, thresholds, reading results, report format, typical questions, hand-offs.
- [common-wrong-answers.md](references/common-wrong-answers.md) and [severity-definitions.md](references/severity-definitions.md).
- [related-skills.md](references/related-skills.md): hand-offs and fallbacks.
- [release-facts.md](references/release-facts.md): known column differences and fallbacks. Load on SQL 259 or 260.
- [cluster-read-only.md](references/cluster-read-only.md): exact read-only cluster commands and the never-send list. Load for cluster evidence.
- [permissions.md](references/permissions.md): every AWS, host and HANA permission the skill needs and why. Load when a call is denied or SQL 258 appears.
- [monitoring-user-grants.md](references/monitoring-user-grants.md): the exact GRANT statements, an index by object, and the steps to follow on SQL 258. Load on SQL 258.
- [restart-investigation.md](references/restart-investigation.md): load when HANA or its host stopped.
- [hana-report-template.md](assets/hana-report-template.md): the answer layout.
- [sap-connection-map-template.csv](assets/sap-connection-map-template.csv): CSV template for the connection map, one row per SAP system. Load when no map exists and the user wants to list their systems in a file.

Read the `references/` files by the paths linked above when a section points to them (the report template is `assets/hana-report-template.md`). If a file fails to load, retry the read once and do not conclude the file is missing. If it still fails, say which file you could not read, send no command and do not write commands from general knowledge.
