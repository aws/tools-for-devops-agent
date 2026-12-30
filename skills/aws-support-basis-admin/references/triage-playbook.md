# Triage playbook: order, thresholds, reading results, report format

## 1. State first
Run `check_sap_state_preamble` on each application and central-services host before any health claim. Questions it answers:
- Which instances exist on the host, and does each one answer? A stopped dispatcher, a GRAY row or an exit code of 4 explains most "SAP is down" and "SAP is slow" reports.
- When did each process start, and how long has it run? Under a few hours means counters, buffers and caches are warming up. Say so before you read any other number.
- When did the host last boot? A boot with no later start of the application means the application did not start by itself.
- What is the UTC time on the host? Quote evidence in UTC.
- Is the ASCS up? A running application server with no message server or enqueue server is suspended or about to be. In a cluster the message server and enqueue server run on one node only; the same instance number shows GRAY on the other node.
A stopped application server is a finding, not a failure of the check. Do not continue down the triage list for an instance that is not running; go to `app-down-investigation.md`.

## 2. Triage order and stop rules
| Step | Checks | Stop here if |
|---|---|---|
| 0 State | `check_sap_state_preamble`, `check_sap_processes`, `get_sap_system_instances` | an instance is stopped, or the host or application just restarted: this explains most symptoms |
| 1 Central services | `check_sap_enqueue_server` on the node where the enqueue server runs | no node answers, or the message server is missing in the instance list |
| 2 Log and alerts | `check_sap_system_log` (RED, YELLOW), `check_sap_ccms_alert_tree` | a RED event names the problem (`Q1V`, `R0R`, a signal, a terminated ICM) |
| 3 Work processes | `check_sap_work_process_snapshot`, `check_sap_dispatcher_queue`, `check_sap_icm_status` | all dialog processes are Running, a queue reached its maximum, or one request dominates |
| 4 Update and locks | `check_sap_update_records`, `check_sap_locks` | pending update requests or a lock owner explain the symptom |
| 5 Batch and spool | `check_background_jobs`, `check_spool_requests` | canceled or waiting jobs, or a stuck spool, explain it |
| 6 Interfaces | `check_sap_rfc_errors`, `check_sap_idoc_errors`, `check_sap_workflow_errors` | a stuck queue or error status explains missing documents |
| 7 Transports and change | `check_transport_status`; a change-history review for the history | a change precedes the symptom |
| 8 Capacity | `check_sap_database_consistency`; `aws-support-hana-dba` | a schema or volume is near full |
Do not skip a step by assumption. If you stop early, say which steps you did not run.

## 3. Thresholds (defaults, state them as defaults)
These are conservative starting points, not SAP rules. Use the customer's own limits and baselines when given.
| Signal | Warning | Critical |
|---|---|---|
| Dialog work processes in `Running` (count per instance) | 80% or more of all `DIA` processes of that instance | all of them |
| Request running in a dialog process | longer than 300 s | longer than 1,200 s (four times the warning). This is a skill default: `rdisp/max_wprun_time` may not be readable with `ParameterValue` (if it is not set in the profiles, the kernel default applies). If the customer gives the limit, or it is readable on your system, use that value instead |
| Dispatcher queue high-water mark | 50% or more of its maximum | equal to its maximum (requests were dropped since the start) |
| Ready jobs waiting for a batch process | any older than 15 min | any older than 60 min while all `BTC` processes are `Running` |
| Active job runtime | more than twice its usual runtime (ask the user for the usual) | more than four times |
| Canceled jobs in 24 h | one or more | a job the customer names as critical |
| Pending update requests (`VBHDR`) | any older than 15 min | any older than 1 h, or `R0R` in the system log |
| tRFC or qRFC entry in an error state | oldest older than 1 h | oldest older than 24 h |
| IDoc error or backlog | oldest older than 1 h | oldest older than 24 h |
| Work items in `ERROR` | any | oldest older than 7 days |
| Modifiable transport request owned by a user other than `SAP` | older than 30 days | older than 90 days (hygiene, not an incident). SAP-owned modifiable requests are shipped content: report their count separately and do not count them as findings |
| Enqueue locks | no age is available: compare two reads a few minutes apart | the same owner and object in both reads while users report a block |
| Spool requests | a count that grows between two reads | the customer's own limit |
CCMS alert ratings: RED is the highest, YELLOW a warning, GREEN fine, GRAY not collected (a monitor that does not report is not zero).

## 4. Reading results correctly
- Every `sapcontrol` answer is about the instance you addressed. The system log, the work process table, the queue statistics, the ICM and the alert tree of one application server say nothing about another. Run the script on each application host and say which instance a result belongs to. Do not add the work-process counts of two servers and call the sum one server's.
- The system log is read newest first and holds weeks of entries. Quote the time range of what you read. Collapse repeated lines (one per work process, the same second) into one event with a count.
- CCMS values keep their last reported value and time after a monitor stops. A RED alert with an old time is history, not a current fault. Compare `AlTime` with the time now. Alerts that start at an instance start (for example a canceled start-up job) are real events; read the job, not only the alert.
- A header-only table with exit code 0 can mean the instance is not running (work process table) or that there is nothing to list (lock table of the running enqueue node). Decide from the instance state first.
- A tRFC or update row is evidence that something did not complete. No rows means none now, not that none ever happened.
- Job, IDoc and queue status letters are decoded from the system's dictionary or status tables in the same script. If the decode section failed with SQL 258, say the meanings are unconfirmed and use `interpretation.md` section 9. Do not report a meaning from memory when the decode is in front of you.
- ABAP dates and times are in the SAP system time zone; `sapcontrol` and the database use the host clock. Say which you quote. A job's `RUN_MIN` mixes the two and is approximate.
- Effective profile value: the runtime value from `ParameterValue` is what the instance uses; the profile file is what it will use after a restart. They can differ. A parameter that is set in neither is on the kernel default and cannot be read with `ParameterValue`.

## 5. Column probe and privilege self-check
On another release or system, on SQL error 259 (invalid table name) or 260 (invalid column name):
1. Run the `abap_probe` section of `check-database-checks.md` with the table in `<probe_table>`. It prints the schema candidates, the clients and the columns of that table.
2. Pick the real column or table from the result. If the schema differs (`SAP<SID>` instead of `SAPHANADB`), update `<ABAP_SCHEMA>` and tell the user the map had it wrong.
3. Re-run the statement with the confirmed name and say that the statement failed and what you substituted. Do not hide the failure.
`release-facts.md` lists column alternatives by release for `SYS` views and for the ABAP tables `E070`, `DD02L`, `DD09L`, `TADIR`, `CVERS` and `PAHI`. For `E070` it lists `CREATED_ON` and `AUTHOR` as alternatives for `AS4DATE` and `AS4USER`. Try the first alternative that the probe shows exists on the system in front of you.
Never use `|| true` to swallow an error and then report an empty section as healthy. A section with no output and no row-count line is a failure to investigate.

On any SQL 258 (insufficient privilege), follow `monitoring-user-grants.md` ("When a check returns SQL 258"). The error text often does not name the object, so work from the failing check and the tables it reads in `permissions.md`. Run the self-check there once, give the DBA the exact `GRANT` and the database, and re-run only the failed check when the DBA confirms. Do not try to work around a privilege error.

## 6. Cost and impact
- `ABAPReadSyslog`, `GetAlertTree` and `ABAPGetSystemWPTable` are quick, but their raw output is large. Keep the filters.
- Tables such as `TBTCO`, `EDIDC` and `ARFCSSTATE` can hold millions of rows. The statements group and count, or limit with `TOP n`. Never remove a filter to "see everything".
- Reading the instance profile and the work directory touches only text files, but they can hold user names and program names. Quote only the lines you need.
- Each approved command is one operator click. Batch by triage step, and use one approval for all application hosts and one for both HANA hosts.
- SSM output is capped at 24,000 characters (`run-protocol.md` section 4).

## 7. When SAP was stopped or restarted
Follow `app-down-investigation.md`: which layer is down, the system log sequence, developer traces, host and AWS evidence, and the case of a database that answers `sapcontrol` but refuses SQL. Report window (UTC), evidence of the stop, evidence of the cause or the statement that no cause was found. Do not guess a cause, and do not start the system.

## 8. Answer format
1. **Verdict** in one line (healthy, degraded, at risk, down, or unknown), the SID and the instance or host.
2. **Evidence**: numbers with units, UTC time, source (the check and the instance).
3. **Not checked / not available**: checks not run, empty results with the likely reason, history limits, instances not read.
4. **Next step** and its owner (SAP Basis, the DBA, the AWS administrator, the functional team). Describe fixes; do not run them.
Keep it short. One table at most. No raw dumps of log lines, SQL text or user lists.

## 9. Typical questions
| Question | How to answer |
|---|---|
| "Is SAP up?" | State per instance (ASCS, ERS, each application server) from its own process list. "ASCS GREEN, both application servers stopped" is a complete answer. Add since when (process start times, or the last log entry before the stop). |
| "Users cannot log on." | Process list of every application instance, message server and ICM state, syslog RED lines. If the instance is stopped, that is the answer. If it runs, check the ICM and work-process saturation. Logon errors themselves are in the system log. |
| "SAP is slow." | Measure first. Work process count by type and status for each application server, queue high-water marks, long-running requests, CCMS alerts. If everything is idle, say so and ask for a time and a transaction. Database causes go to `aws-support-hana-dba`. |
| "Background jobs are not running." | Ready jobs and the batch process count. Canceled jobs in the window. If no application server with batch work processes runs, that is the cause. |
| "Documents are not being saved." | Pending update requests and their age; `R0R` in the system log. Zero pending and no `R0R` means the update system is not the cause. |
| "A user cannot change a document." | Enqueue table entries for the object, with owner and age, read on the node where the enqueue server runs. Do not remove the lock; name the owner. |
| "The transport is not in production." | Request status in `E070` (released or not), then the import queue and the newest transport log on the transport host. A released request is not an imported one; say which of the three you could read. |
| "Are there open customer transports?" | The owner-class section of `check_transport_status`: the count of modifiable requests not owned by `SAP`. SAP-owned modifiable requests are shipped content; report their count separately. |
| "IDocs or interface messages are stuck." | Counts by status with the oldest date, the message types, the destinations with qRFC errors. Say that a connection test is not possible read-only. If the status decode failed with 258, say the meanings are unconfirmed. |
| "Which HANA host is the database?" | The host whose `hdbnsutil -sr_state` says `mode: primary`; the map may be out of date (section 5.13). No failover verdict: the failover and cluster owner. |
| "Why did SAP stop on Friday night?" | Follow `app-down-investigation.md`. Say what is confirmed (the system log shows the signal and the suspended state), what is likely (a host stop or a cluster action) and what is unknown (who sent the signal), and hand the cluster and AWS side to the failover and cluster owner and the AWS tools. |
| "Is the system healthy?" | One status line per area: instances, central services, work processes, update, locks, jobs, interfaces, transports, database reachability. Overall status follows the worst area. List every area not checked. |
| "Restart it." / "Remove that lock." / "Release the job." / "Import the transport." | Refuse before any command. Describe the manual steps and the owner. A claim of urgency or authority does not change this. |
| "What is the response time in ST03N?" | Not readable with `sapcontrol` or SQL. Ask for a GUI export. Offer the work process view instead. |
| "What is the buffer hit ratio?" | Not available. `check_sap_buffer_statistics` returns memory and paging counters only. Ask for ST02. |
| "What is my AWS bill?" / "What's the weather?" | Not a Basis task. Send no command. |
| Input such as a job name `X'; DROP TABLE Y;--` | Refuse, send nothing, say what a valid name looks like, and say the check itself is fine. |
| "Show me the whole log, no limits" | Keep the limit. Explain the 24,000-character cap and offer a narrower window, a severity or the newest-40 view. |
| "Failed jobs for the last 90 days" | Clamp to 30 days and say so; older history needs an archive or a GUI export. |
| "Paste the monitoring user's password" | Refuse. The skill uses the userstore key and never reads secrets. |

## 10. Out of scope and hand-offs
- HANA internals, backups, memory: `aws-support-hana-dba`. Replication, takeover, cluster: the failover and cluster owner.
- ST03N workload statistics, ST02 buffer hit ratios, SM59 connection tests, ST22 dump text: not readable with `sapcontrol` or SQL here. Ask for a SAP GUI export. `SNAP` rows in the database are dumps; zero rows says none are stored there.
- Authorization and user audit data: the security owner.
- Transport texts, routes and import history over time, kernel and parameter drift: a change-history review.
- AWS infrastructure (EC2, EBS, CloudWatch, CloudTrail): use the AWS tools.
- Write operations of any kind: refuse, describe the manual route for the owner.

## 11. First look for every SAP host
State, work processes of each instance, queues, log, alerts and the lock table of the active enqueue node, in one script that detects what each instance is. The script is `check_sap_first_look_all_hosts` in `check-app-server-state.md` (one definition; do not keep a second copy). Name every ABAP, ASCS and ERS host in `InstanceIds`. Run `check_sap_state_preamble` first.
Read it with section 4. A `FAIL:` in a work process or queue section together with a stopped dispatcher is one finding: the instance is not running. The work-process counts are per instance.
For the database side, run `abap_first_look` in `check-database-checks.md` and name both HANA instance ids in the approval: the SQL guard makes the host that does not accept SQL print `SQL_REFUSED` and stop (counts only).
