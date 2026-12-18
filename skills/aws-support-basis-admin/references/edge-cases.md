# Observed edge cases

Each case says what the system printed and how to read it.

## 5.1 What a stopped application instance looks like
The instance directory exists, `sapstartsrv` answers, the ABAP processes are stopped.
| Call | Output | Exit code |
|---|---|---|
| `GetProcessList` | `disp+work` and `igswd_mt` GRAY, textstatus Stopped, no start time | 4 |
| `GetSystemInstanceList` | List printed; the stopped instances show GRAY | 0 |
| `ABAPGetWPTable` | `FAIL: DpAttachStartService failed` | 1 |
| `ABAPGetSystemWPTable` | `OK` and only the header row (no rows) | 0 |
| `GetQueueStatistic` | `FAIL: No queue information available` | 1 |
| `ICMGetThreadList`, `ICMGetConnectionList` | `FAIL: IcmMniInit failed: Internal ICM error` | 1 |
| `GWGetConnectionList` | `FAIL: GwMonDispConnTbl4 failed` | 1 |
| `GetVersionInfo`, `GetInstanceProperties`, `GetAlertTree`, `ABAPReadSyslog` | Answer normally from stored data | 0 |
`GetVersionInfo` and the log calls work when the instance is stopped, so the kernel release and the last events can still be read. The alert tree of a stopped instance shows old values with old times (a RED alert from the last host stop was still RED); read the time column.

## 5.2 The enqueue server answers while the application is stopped
On the same system the node whose enqueue server was running answered `EnqGetLockTable` with `OK` and the header only: no locks. That is a valid "none now". The application instances were stopped, so no user could hold a lock. Do not read an empty lock table as "no lock contention in general". The other central-services node, whose enqueue server was stopped, answered `FAIL: IAdministration.getLocks failed: Error` (exit 1); that is the standby node, not an outage (section 5.12).

## 5.3 The system log survives a stop and shows the stop
`ABAPReadSyslog` on the stopped instance returned entries from the previous start, newest first. Around each stop the same sequence appeared: a monitoring entry "Server stopped (reason is DP_SUSPEND_REASON_MS_CONN_ERROR)" (message `Q1V`), the update deactivated (`R0R`), the update dispatch info reset (`R0Z`), "Signal 1 received by operating system" from every work process (`Q0E`), the ICM terminated (`IM2`), a snapshot created with reason "Hard Shutdown" (`Q41`). A later start shows "Start AS ABAP instance" (`Q00`), startup steps (`Q4I`, `Q4J`), the instance status change to ACTIVE (`Q4E`) and "Initialization complete" (`A10`). Read the log's time range, not only its newest line. `interpretation.md` lists the message numbers.

## 5.4 Developer traces after a stop
`dev_w<n>` of every work process ended with "ThCheckAndSuspendEnqCall: wait, server state = DP_SUSPEND_STATE_SUSPENDED" repeated every second (the server was suspended because it had lost the message server connection), then "work process died => ThSigHandler: Signal" lines. The `.old` files hold the previous start. Together with the system log this says the application was suspended and then terminated by a signal; it does not say who sent the signal. See `app-down-investigation.md`.

## 5.5 Rows repeated in the instance list
`GetSystemInstanceList` showed the ASCS and ERS instances twice, once GREEN and once GRAY, with identical host, number and ports. Do not count the GRAY rows as extra instances. Confirm each instance with its own `GetProcessList` and say that the list had repeated rows. The host names in that list were cluster virtual names, and the list is the same from every application server.

## 5.6 `sapcontrol` is protected, and `OSExecute` exists
`GetInstanceProperties` lists the web methods that are protected and those that are available. The protected set (including `ABAPReadSyslog`, `EnqGetLockTable`, `GetAlertTree`, `ParameterValue`, `GetQueueStatistic`, the `ICM` and `GW` calls) answered a local call by the SAP admin user without a password. The available set also contains `OSExecute`, `SendSignal`, `Stop`, `Shutdown` and `EnqRemoveLocks`. That is why `run-protocol.md` has an allowlist and a never-send list.

## 5.7 HANA answers `sapcontrol` but refuses SQL
While the HANA processes were all GREEN (`GetProcessList` exit 3, start time hours ago), every `hdbsql` statement on the host used failed with `-10709: Connection failed (RTE:[89006] System call 'connect' failed, rc=111: Connection refused (localhost:30015))`. This is the signature of a host that is not accepting SQL: a replication secondary, or a SQL port that is not open. Do not retry, and do not call the database down. The SQL guard (`check-database-checks.md`) turns this into one `SQL_REFUSED` line; send the script to both HANA hosts, or read the role first. Section 5 of `app-down-investigation.md` has the procedure. The guard printed `SQL_REFUSED` on the secondary and returned rows on the primary again at 14:45 and 14:55 UTC.

## 5.8 SUM and DMO absent
Say "SUM is not running on this host", not "no upgrade errors".

## 5.9 Three time formats
`sapcontrol` prints `DD.MM.YYYY HH:MM:SS` at the top of each answer. The system log uses `YYYY MM DD HH:MM:SS`. ABAP date and time columns are `YYYYMMDD` and `HHMMSS`. HANA `CURRENT_TIMESTAMP` is the database server's clock. State the zone you assume and, when the SAP system uses another zone, say that ABAP dates are in that zone.

## 5.10 Kernel release
`GetVersionInfo` printed the binary versions of the instance. It works while the instance is stopped. `disp+work -V` printed the same release and patch on the running application servers (lines `kernel release`, `kernel make variant`, `compiled on`, `compiled for`, `patch number`; re-read at 14:55 UTC). Whether a kernel patch level is acceptable is a change-detection question (a change-history review); report the release and patch and compare with the customer's floor if they give one.

## 5.11 Long scans and polling
A script that reads several instances can take several seconds. Read again after a pause, not in a tight loop, and report only after `Success`, `Failed` or `TimedOut`.

## 5.12 A running, idle application instance (observed after the start)
- `ABAPGetWPTable`: one row per configured work process of the instance (`DIA`, `BTC`, `SPO`, `UPD`, `UP2`), all `Wait`; `Time`, `Program`, `User` empty. `ABAPGetSystemWPTable` returned the rows of both servers (see the section 4 row).
- `GetQueueStatistic`: columns `Typ, Now, High, Max, Writes, Reads`; all `Now` 0; `ABAP/UPD` high-water mark near 100 of 14,000 after the start (102 and 97 on the two servers); `ICM/Intern` 12 to 40 of 6,000. No queue came near its maximum.
- ICM: ten idle workers, `MAIN` and `WATCHDOG` running, no connections. Gateway: no connections.
- Cluster central services: the same instance number exists on both nodes. On the active node `msg_server` and `enq_server` were GREEN and the replicator GRAY; on the standby node the replicator was GREEN and `msg_server` and `enq_server` GRAY. `EnqGetLockTable` answered only on the active node; on the standby node it returned `FAIL: IAdministration.getLocks failed: Error` (exit 1). `GetSystemInstanceList` showed these instances twice, once GREEN and once GRAY (section 5.5). At 14:45 UTC the active node was on the host tagged ERS in EC2.
- Alerts that appear at an instance start are real events. A CCMS start-up batch job (`SAP_CCMS_MONI_BATCH_STARTUP_DP`) was canceled about 34 seconds after the start and raised the Background and AbortedJobs alerts; the job list (`check_background_jobs`) shows which job. Old RED alerts keep their original `AlTime`.
- Free-space counters in the alert tree printed negative values on every refresh: a monitor that cannot read the mount. Treat as a hypothesis until the monitor is checked.

## 5.13 The HANA primary can change
The connection map named one HANA host as the primary. That host, restarted a few hours earlier, was the replication secondary (`hdbnsutil -sr_state`: `mode: sync`, `is secondary/consumer system: true`) and refused SQL; the other host reported `mode: primary` and accepted SQL. Site names (`prisite`, `secsite`) do not tell which host is primary: the role is in `mode`. The takeover itself is outside this skill (the failover and cluster owner). Update the connection map when roles move. The cluster agreed: `crm_mon` showed the SAP HANA resource promoted on the host that reported `mode: primary`.

## 5.14 A parameter that `ParameterValue` cannot read
`ParameterValue` answered values for parameters that are set in a profile (`rdisp/wp_no_dia`, `rdisp/wp_no_btc`, `rdisp/wp_no_vb`, `rdisp/wp_no_vb2`, `rdisp/wp_no_spo`, `em/initial_size_MB`, `em/max_size_MB`, `abap/heap_area_total`, `login/fails_to_user_lock`, `DIR_TRANS`). For `rdisp/max_wprun_time` and `ztta/roll_area` it printed `FAIL: Invalid parameter`, and neither name appeared in the default profile or the instance profile. Read that as "not set in a profile, the kernel default applies and its value is not readable here", not as "the parameter does not exist" (the fallback in `check_sap_profile_parameters` prints exactly this, and did at 14:55 UTC). The values are in SAP's parameter documentation or RZ11 in the GUI; do not state a number you did not read.

## 5.15 `hdbsql -A` cuts every header to the width of its data
The header of a column is printed no wider than the widest value in it, for every column, not only one-letter codes. `LPAD(col, 12) AS NAME` keeps a header readable (useful for job status, clients, spool final flag, transport status and IDoc direction). The statements do not pad every column, so read each column from the `SELECT` text and its position, not from the printed header. `RPAD` does not help.

## 5.16 Alert-tree rows: `parent` and subtrees
The `parent` column of `GetAlertTree` is the row number of the parent node (rows counted from 0 below the header; the root has `-1`), not a depth. A node's children are the rows with that row number as `parent`, and a child row does not contain its parent's name, so a word search for `Filesystems` returned only the node itself. To see a subtree, read the RED and YELLOW rows under it from the default filter, or select by the `parent` value.

## 5.17 Cluster evidence for the HANA primary
The HSR primary probe in `routing.md` used its `crm_mon` branch on both HANA hosts and printed about 7,000 characters of XML. The HANA resource clone (`rsc_SAPHana_<SID>_HDB<nr>`) appears twice, once with `role="Slave"` (the secondary's host) and once with `role="Master"` (the primary's host); the topology resource (`rsc_SAPHanaTopology_...`) also contains "SAPHana" in its id but has `role="Started"` on both hosts, so match the role, not the id alone. The node attributes `hana_<sid>_clone_state` (`PROMOTED` or `DEMOTED`) and `hana_<sid>_sync_state` (`PRIM` or `SOK`) say the same. Both hosts returned the same cluster view, with the primary on the host that `hdbnsutil -sr_state` called primary.

## 5.18 Database privileges
The three dictionary and text tables `DD07T`, `TEDS2` and `E07T` are the ones most often not granted. Without them the status-code decode sections fail with SQL 258 while every other section runs. The destination list reads `RFCDES`: the skill never selects the options column, and the README advises granting only a view with the destination name and type (`monitoring-user-grants.md` section 3).
