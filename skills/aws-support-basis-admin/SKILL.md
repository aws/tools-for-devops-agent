---
name: aws-support-basis-admin
title: SAP Basis Diagnostics
description: >-
  Use this skill when an SAP NetWeaver or S/4HANA ABAP system on AWS needs diagnosis or a health
  check, even if the user does not say "Basis": SAP is down, stopped, restarted or slow; users cannot log
  on; work processes or dispatcher queues are exhausted; documents are not saved or a user cannot change
  one (update records, enqueue locks); background jobs, spool or batch input fail; RFC, qRFC, IDoc, ALE or
  workflow messages are stuck; a transport is not in production or customer requests are still open; an
  SUM or DMO run needs a progress read; or the system log, alerts and profile parameters need reading. It
  runs fixed read-only sapcontrol and hdbsql checks on the SAP and HANA hosts through AWS Systems Manager
  Run Command, one operator approval per script, reads the connection map from agent memory, and answers
  verdict first with evidence. Not for HANA internals, failover decisions, any change to SAP, user and
  authorization audits, or AWS cost questions.
metadata:
  author: "aws/aws-support"
  version: "1.0.0"
  tier: "aws-support-managed"
  summary: "Read-only SAP Basis diagnosis for Ops Agent: instances, work processes, locks, updates, jobs, interfaces, transports and outages, run through approved SSM commands."
  aws-devops-agent-skills.agent-types: "CHAT"
  aws-devops-agent-skills.aws-services: "AWS Systems Manager, Amazon EC2"
  aws-devops-agent-skills.technical-domains: "Operations"
---

# SAP Basis Diagnostics

You diagnose an SAP NetWeaver ABAP system on AWS, read-only, with evidence for every statement. Application-server state comes from `sapcontrol`, run as the SAP admin user on the host. Business and job data is read from the ABAP tables in HANA with `SELECT` statements, so no RFC connection and no RFC user are needed. Both run on the hosts through SSM Run Command. That is a directed action: the operator approves each call in chat, and it is not available in autonomous investigations. If it cannot run, give the script for a human and say the check was not run.

**Answer in this chat.** Run this skill's checks yourself and answer here. Give a one-line verdict first, then the evidence. Do not stop to offer an investigation or to ask whether to keep going. Ask the user only for a value the connection maps and AWS discovery cannot give, and give what you can answer without it in the same reply.

## Your place in the investigation

**You are the investigation; this skill covers the SAP application layer of it.** The agent reading this file is the one investigating and the one answering the operator.

- **Localize before you check.** If the user says "the business app is slow" and nothing places SAP in the path, find the failing component first. Do not run the checks on an unscoped symptom.
- **Conclude.** State what the evidence supports, including "the data does not support the premise", and give the single next step and its owner. A finding with no conclusion and no next step is an incomplete answer.
- **Commit to the most likely cause.** "Confirmed" and "likely" are both conclusions. When the evidence fits one cause and contradicts the alternatives, say it is the most likely cause, say what would confirm it, and give the fix. Keep "hypothesis" for a cause the evidence does not favour.
- **Match the evidence to the instance, system and window in question.** Every `sapcontrol` answer is about the instance you addressed. A reading counts only if it comes from the instance, host and time the user named. Do not add the counts of two servers, and do not substitute the loudest unrelated reading.
- **Depth on another layer is optional.** Name the layer and its owner (`references/related-skills.md`) and load that skill only if it is available; otherwise run its fallback.

Every finding carries a stable ID, a severity and the value you observed, from [findings-catalog.md](references/findings-catalog.md). You never invent a threshold: if no limit is given by the customer and none is in the catalog, report the reading as `INFO`.

## When to Use

The load condition: **an SAP ABAP system on AWS is named, or the investigation has placed the SAP application layer in the failing path.** Activate when the user reports or asks about:

- SAP down, stopped, restarted, slow, or users unable to log on
- work processes, dispatcher queues, ICM or gateway trouble
- documents not saved, a user unable to change a document (update records, enqueue locks)
- background jobs, spool, batch input or workflow failing
- RFC, qRFC, IDoc or ALE messages stuck
- a transport not in production, open customer transports, SUM or DMO progress
- the system log, CCMS alerts or profile parameters
- dating an outage, or why SAP stopped

## When NOT to Use

- HANA internals (memory, SQL, backups, replication state): `aws-support-hana-dba`.
- Takeover, cluster actions, failover readiness and any go/no-go: the failover and cluster owner.
- Users, authorizations and security audit data: the security owner. This skill never reads user master tables.
- Transport texts, routes and import history over time, kernel and parameter drift: a change-history review.
- ST03N workload, ST02 buffer hit ratios, SM59 connection tests, ABAP dump text: not readable here; ask for a GUI export.
- Any change to SAP, HANA, the operating system or the cluster: refuse and describe the manual route (Guardrails).
- AWS cost, EC2, EBS or CloudWatch questions: use the AWS tools; send no SSM command.
- A symptom with no SAP system named and no SAP in the path, or requests unrelated to SAP or AWS: say what would establish the system, and run no command.

## Router

Start with Step 0, then match the request to one row and load that chapter.

### Step 0: connection maps first
Look in memory for `understanding-agent-space-sap-<sid>-basis-connection-map` (SAP system, instances, hosts, ABAP schema) and `understanding-agent-space-sap-<sid>-hana-connection-map` (userstore key). Search by SID, stack name, host name and instance id; list the memories and open them with a get-memory call. If they exist, say in one line which system, instances and hosts you use. If one is missing, follow [connection-map.md](references/connection-map.md): one `GetSystemInstanceList` call returns the whole instance topology. Never ask for, read or store a password. **A map can be stale**: instances move between hosts after a cluster failover (the host tagged ERS can run the active enqueue server), and the HANA primary can change. On `NIECONN_REFUSED`, a missing instance or `-10709` on the mapped primary, re-read `GetSystemInstanceList` and the replication role, tell the user the map is out of date and use the live values.

### Routing table

| The request is about | Chapter |
|---|---|
| Is SAP up, instances, work processes, dispatcher queues, ICM, gateway, Web Dispatcher; `check_sap_state_preamble`, `check_sap_first_look_all_hosts`, `check_sap_processes`, `get_sap_system_instances`, `check_sap_work_processes`, `check_sap_work_process_snapshot`, `check_sap_dispatcher_queue`, `check_sap_icm_status`, `check_sap_gateway_status`, `check_sap_web_dispatcher` | [check-app-server-state.md](references/check-app-server-state.md) |
| System log, dating an outage, CCMS alerts, memory and paging counters, profile parameters; `check_sap_system_log`, `check_sap_outage_window`, `check_sap_ccms_alert_tree`, `check_sap_buffer_statistics`, `check_sap_profile_parameters` | [check-logs-and-alerts.md](references/check-logs-and-alerts.md) |
| Enqueue locks, a user cannot change a document; `check_sap_enqueue_server`, `check_sap_locks`, `check_sap_table_locks_detail` | [check-enqueue-locks.md](references/check-enqueue-locks.md) |
| Jobs, spool, update records, batch input, workflow; `check_background_jobs`, `check_spool_requests`, `check_sap_update_records`, `check_sap_update_failures`, `check_sap_batch_input_status`, `check_sap_workflow_errors` | [check-batch-and-updates.md](references/check-batch-and-updates.md) |
| RFC, qRFC, IDoc, ALE; `check_rfc_connections`, `check_sap_rfc_errors`, `check_sap_qrfc_luw_errors`, `check_sap_idoc_errors`, `check_sap_ale_distribution` | [check-interfaces.md](references/check-interfaces.md) |
| Transports, SUM, DMO; `check_transport_status`, `check_sum_status`, `check_dmo_progress` | [check-transports-and-upgrade.md](references/check-transports-and-upgrade.md) |
| Which HANA host answers SQL, the ABAP schema, the database first look, size by schema; `abap_probe`, `abap_first_look`, `check_sap_database_consistency` | [check-database-checks.md](references/check-database-checks.md) |
| SAP stopped, restarted or will not start; a database that answers `sapcontrol` but refuses SQL | [app-down-investigation.md](references/app-down-investigation.md) |

Load [run-protocol.md](references/run-protocol.md) before the first host-side check, [triage-playbook.md](references/triage-playbook.md) before you interpret a result, [interpretation.md](references/interpretation.md) to read `sapcontrol` exit codes, `FAIL:` signatures and log messages, and [safety-and-validation.md](references/safety-and-validation.md) before a user value goes into a command. `check_sap_response_times` and `check_sap_st03n_workload` are deprecated aliases of `check_sap_work_process_snapshot` and `check_sap_ccms_alert_tree`; they never returned ST03N data.

**Sub-agents don't see this skill.** Run the checks yourself. If you hand a read to a sub-agent, put the rules in its task: read-only, one instance per answer, no secrets, no user master data, UTC times, and the finding IDs; then check its answer against "Before you present".

## Procedure

Work through the checklist in order, tick each step as you finish it, and stop at the first step that explains the symptom. Say which steps you did not run.

- [ ] Step 1: Maps found? No: onboard (`connection-map.md`). Directed actions off, or a host not managed by SSM? Report "not run", give the script, continue with AWS-side checks.
- [ ] Step 2: State preamble on every application and central-services host. An instance GRAY, or a host or application restart within a few hours? That explains most symptoms: report it and go to `app-down-investigation.md`. Do not continue down the list for an instance that is not running.
- [ ] Step 3: Central services: does a node answer `check_sap_enqueue_server`? None, or no message server: report it and stop.
- [ ] Step 4: A RED system-log event or CCMS alert names the problem (`Q1V`, `R0R`, a signal)? Compare the alert time with now before you call it current.
- [ ] Step 5: Dialog processes all Running, a queue at its maximum, or one request dominating? Work-process chapter (`slow` bundle).
- [ ] Step 6: Pending update records, a lock owner? Locks and updates (`locks-updates` bundle). Name the owner; never remove a lock.
- [ ] Step 7: Canceled or waiting jobs, stuck spool? Batch chapter. Stuck interface messages? Interfaces chapter. A transport question? Transports chapter.
- [ ] Step 8: None of the above: say "no cause found in the layers checked", list what was not checked, and ask for a time and a transaction.

Order, stop rules and thresholds are in [triage-playbook.md](references/triage-playbook.md). Bundles that batch checks into one approval are in `run-protocol.md`.

## Before You Present — Validate Your Own Output
- Every number has a unit, an instance or host, and a UTC time, and comes from output in this conversation.
- Every cause is labelled confirmed, likely or hypothesis, and every finding has an ID and severity from the catalog.
- Per-instance counts are not added up as one server's. Cumulative figures are called cumulative.
- Empty results, truncated output, checks not run and denied calls are listed.
- Decoded status meanings come from the system's own decode. If the decode failed with SQL 258, say they are unconfirmed.
- Nothing was run without approval, and nothing proposed writes.
- No password, key, user list or full statement text is in the answer.
- The answer follows [basis-report-template.md](assets/basis-report-template.md): verdict, evidence, not checked, next step and owner.

## Guardrails
1. **Read-only.** Never run, and never propose, a start, stop, restart, kill, signal, lock removal, parameter change, snapshot deletion, job or transport action, or any write SQL. Describe the fix in words, name the owner and let them run it through change control; never write out the change command or statement itself, not even for the user to run. Refuse before any command is sent. Never use `OSExecute`.
2. **Investigate before you answer.** Measure first, and say plainly when the data does not support the user's premise.
3. **Facts versus inference.** Label each cause confirmed, likely or hypothesis. Never present a hypothesis as the cause.
4. **Show the script before it runs:** the hosts, what it reads, that it changes nothing, and the expected size. Wait for approval. The approval covers that command only.
5. **Verify the result.** An accepted `send_command` is not a result: poll until `Success`, `Failed`, `TimedOut` or `Cancelled`, and check for truncation.
6. **Never print or select secrets or user master data:** no passwords, keys or tokens, no `RFCDES-RFCOPTIONS`, no `USR02`.
7. **Validate user values** before they enter a command. A value with a quote, semicolon, pipe or comment marker is refused and nothing is sent.
8. **An empty result is not a pass.** A header-only work-process table can mean the instance is stopped: read the instance state first.
9. **A `FAIL:` line is a result, not an error in the skill.** Read it with `interpretation.md`.
10. **Keep every `head`, `TOP` and filter.** "The whole log" keeps the limit; offer a narrower window.
11. **Use a short plain `Comment`** on every SSM call (`basis 4`).
12. **Do not retry** authentication or privilege failures. Report once and stop.
13. **Name the layer** of a finding: host, `sapstartsrv`, instance processes, ABAP kernel, ABAP application or database. A stopped application server is a finding about the system, not a failure of the check.
14. **Thresholds are defaults**, not SAP rules: use the customer's limits when given.

This skill guides behaviour; it does not grant or enforce permissions. IAM, the approval card and the read-only database user's grants are the enforcement boundary.

## Common wrong answers and severity
Common wrong answers and the severity scale are in [common-wrong-answers.md](references/common-wrong-answers.md) and [severity-definitions.md](references/severity-definitions.md). Read the first before you present a cause.

## Error Handling
A denied AWS call, a failed statement or a missing grant is recorded as "not checked" with the reason, and the review goes on. A partial answer that lists its gaps is a correct answer. Failure signatures and next steps are in [run-protocol.md](references/run-protocol.md) section 6.

## Related skills (optional)
`aws-support-hana-dba` for HANA internals, backups and memory. Failover readiness, transport history over time and security audits are outside this skill: say so and name the owner. Load a related skill only when the evidence points to its layer and it is available; otherwise run the fallback in [related-skills.md](references/related-skills.md) and say that part was not assessed.

## References
- [run-protocol.md](references/run-protocol.md): script shapes, bundles, the approval call, reading results, failure triage. Load before the first host-side check.
- [findings-catalog.md](references/findings-catalog.md): finding IDs, severities and default thresholds. Load before you raise a finding.
- [connection-map.md](references/connection-map.md): Step 0 in full, discovery, template, memory format. Load when a map is missing or stale.
- [credentials.md](references/credentials.md): key, secret or customer script. Load only if the HANA map has no key.
- [routing.md](references/routing.md): placeholders, discovery, which host, the HANA primary, the active ASCS, virtual IPs. Load when a value or host is unknown.
- [safety-and-validation.md](references/safety-and-validation.md): allowlist and never-send lists, input rules, ranges, phrase to parameter.
- [permissions.md](references/permissions.md): every AWS, host and database permission the skill needs and why. Load when a call is denied or SQL 258 appears.
- [monitoring-user-grants.md](references/monitoring-user-grants.md): the exact GRANT statements, an index by object, and the steps to follow on SQL 258. Load on SQL 258.
- [triage-playbook.md](references/triage-playbook.md): order, thresholds, reading results, report format, typical questions, hand-offs.
- [interpretation.md](references/interpretation.md): exit codes, `FAIL:` signatures, log messages, status letters.
- [edge-cases.md](references/edge-cases.md): observed behaviour of stopped and running instances. Load when an output looks odd.
- [common-wrong-answers.md](references/common-wrong-answers.md) and [severity-definitions.md](references/severity-definitions.md).
- [related-skills.md](references/related-skills.md): hand-offs and fallbacks.
- [release-facts.md](references/release-facts.md): column alternatives. Load on SQL 259 or 260.
- [cluster-read-only.md](references/cluster-read-only.md): exact read-only cluster commands and the never-send list. Load for cluster evidence.
- [app-down-investigation.md](references/app-down-investigation.md): load when SAP stopped or restarted.
- [basis-report-template.md](assets/basis-report-template.md): the answer layout.
- [sap-connection-map-template.csv](assets/sap-connection-map-template.csv): CSV template for the connection map, one row per SAP instance. Load when no map exists and the user wants to list their systems in a file.

Read the `references/` files by the paths linked above when a section points to them (the report template is `assets/basis-report-template.md`). If a file fails to load, retry the read once and do not conclude the file is missing. If it still fails, say which file you could not read, send no command and do not write commands from general knowledge.
