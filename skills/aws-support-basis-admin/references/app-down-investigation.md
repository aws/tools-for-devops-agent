# Investigating a stopped, restarted or unreachable SAP application

Use this when `check_sap_state_preamble` shows an application instance GRAY, when users cannot log on, when the system log shows a stop, or when SQL is refused while `sapcontrol` answers. It links the SAP evidence to the host and to AWS. Everything below is read-only. Cluster behaviour (fencing, maintenance mode, failover) is the area of the failover and cluster owner; the HANA side of a restart is in `aws-support-hana-dba`. Report what the evidence shows and hand the rest over.

## 1. Which layer is down
Run `check_sap_state_preamble` on every host and read the three layers in order.
| Evidence | Meaning |
|---|---|
| SSM `InvalidInstanceId`, or the host missing from `ssm describe-instance-information` | The host is stopped, not registered with SSM, or in another account or Region. No host check can run. AWS-side evidence only |
| `FAIL: NIECONN_REFUSED` for the instance | `sapstartsrv` of that instance is not running (host up, service down) or the instance number is wrong |
| `GetProcessList` answers, all rows GRAY, exit 4 | The instance is stopped; `sapstartsrv` runs. This is the common case after a host stop |
| `ABAPGetWPTable` says `FAIL: DpAttachStartService failed` | Same: the ABAP instance is not running |
| Dispatcher GREEN but users cannot log on | Look at the ICM, the message server (`GetSystemInstanceList`, the ASCS row) and the work process table |
| ASCS answers, application instances GRAY | The application was stopped or terminated; central services stayed up |
| ASCS GRAY too | The central services host stopped or the cluster moved or stopped them; the failover and cluster owner |
A stopped application server is a finding about the system. Do not call it a defect of the check, and do not retry.

## 2. Evidence from SAP, in this order
1. **Instance state and times:** the process list gives start time and uptime of each process; `GetVersionInfo` and `GetInstanceProperties` work on a stopped instance and give the instance name and kernel.
2. **System log** (`check_sap_system_log`, severity RED and YELLOW, then the newest 40 lines). The log survives a stop and ends at the last entry. Look for the sequence in `interpretation.md` section 3: server suspended, update deactivated, signal received, ICM terminated, snapshot "Hard Shutdown". Read the time range the output covers.
3. **Developer traces** of the instance (below). They show whether the server was suspended (lost the message server) and whether the processes died by signal.
4. **`sapstartsrv.log`** in the same work directory shows start and stop requests received by the service and who made them (user and host), when it is available.
5. **Host evidence** (section 3) and **AWS evidence** (section 4).

### 2.1 Dating an outage from the system log
Date the outage from each instance's own system log, never from the host boot history. A host reboot only says when the host restarted, not whether SAP was running before it.
- **Start of the outage:** the last stop sequence before the period in question: `Q1V` (server stopped or suspended), `R0R` and `R0Z` (update deactivated), `Q0E` signals, `IM2` (ICM terminated), `Q41` (snapshot "Hard Shutdown"). Quote its first line.
- **End of the outage:** the first start marker after it. A start is any of `Q00`, `Q01` (several at once), `IM1`, `IM3`, `S00`, `Q4E`; a start can be logged without `Q00` (see `interpretation.md` section 3).
- **"Down the whole time" is confirmed only** when `check_sap_outage_window` finds no start marker in the window on that instance, and the log covers the whole window (its oldest line is older than the window start). Otherwise say "likely".
- Run it on every application server; each instance has its own log.

Run `check_sap_outage_window` (`check-database-checks.md`) for the window, on every application host in one approval. Use it, not the RED/YELLOW time-window variant of `check_sap_system_log`: a start writes GRAY and GREEN lines, which that variant drops.

### Developer traces and `sapstartsrv` log (read-only, on the application host)
`<INSTANCE_NAME>` is the instance directory name (for example `D12`); `ls -d /usr/sap/<SAP_SID>/*<SAP_NR>` shows it, and `GetInstanceProperties` prints it as `INSTANCE_NAME`. Read one file at a time; reading every `dev_w*` file overflowed the output cap on some systems.
```bash
W=/usr/sap/<SAP_SID>/<INSTANCE_NAME>/work
if [ ! -d "$W" ]; then echo "WORKDIR_NOT_FOUND on $(hostname): $W"; ls -d /usr/sap/<SAP_SID>/[A-Z]*[0-9][0-9] 2>&1; exit 0; fi
echo "=== newest files in the work directory on $(hostname) ==="; ls -lt "$W" | head -n 15 | cut -c1-140
for f in dev_disp dev_rd sapstartsrv.log; do
  echo "=== last 30 lines of $f ==="
  if [ -f "$W/$f" ]; then tail -n 30 "$W/$f" | cut -c1-200; else echo "file not found: $f"; fi
done
echo "=== lines about suspend, signal, shutdown or message server in dev_disp (last 25) ==="
grep -n -i -E 'suspend|signal|shutdown|message server|ms_conn' "$W/dev_disp" 2>/dev/null | tail -n 25 | cut -c1-200
```
One work process trace, current and previous start (`<wp>` is a number from 0 to 99):
```bash
W=/usr/sap/<SAP_SID>/<INSTANCE_NAME>/work
for f in dev_w<wp> dev_w<wp>.old; do
  echo "=== last 25 lines of $f ==="
  if [ -f "$W/$f" ]; then tail -n 25 "$W/$f" | cut -c1-200; else echo "file not found: $f"; fi
done
```
Read it: repeated "ThCheckAndSuspendEnqCall: wait, server state = DP_SUSPEND_STATE_SUSPENDED" means the application server suspended itself because it lost the message server or enqueue connection. "work process Wn died => ThSigHandler: Signal" means the process was ended by a signal; a signal "sent by kill, sigsend, raise" does not say who sent it. Traces are customer-system logs and can contain user names and program names; quote only the lines you need.

## 3. Host evidence
Boot history and the rotated message logs, on the host of the stopped instance. `<log_date>` is `YYYY-MM-DD` (UTC) and `<hh>` is the hour, two digits. The log formats below are those of SUSE hosts; if a file has another layout, read the first lines and adapt, and say so.
```bash
echo "=== boot and shutdown history on $(hostname) ==="; last -x reboot shutdown 2>/dev/null | head -n 8
echo "=== message log files that hold <log_date> ==="
for f in /var/log/messages /var/log/messages-*; do
  [ -f "$f" ] || continue
  case "$f" in *.xz) C="xzcat" ;; *.gz) C="zcat" ;; *) C="cat" ;; esac
  n=$($C "$f" 2>/dev/null | grep -c "^<log_date>")
  [ "$n" -gt 0 ] && echo "$f: $n lines"
done
echo "=== reboot, shutdown and power-off lines around <log_date> <hh>:00 ==="
for f in /var/log/messages /var/log/messages-*; do
  [ -f "$f" ] || continue
  case "$f" in *.xz) C="xzcat" ;; *.gz) C="zcat" ;; *) C="cat" ;; esac
  $C "$f" 2>/dev/null | grep -E "^<log_date>T<hh>" | grep -i -E 'reboot|poweroff|power-off|shutdown|systemd-logind|sapinit|sapstartsrv' | head -n 20 | cut -c1-220
done
```
Read it:
- An empty search can mean the lines were rotated into a compressed file, or the host's journal is volatile. The script reads `.xz` and `.gz` files for that reason. Say which files you searched.
- `last -x reboot shutdown` shows when the host booted. A boot after the instance stopped, with no start entry in the system log, means the application did not start by itself. Whether it should is set by the `Autostart` parameter of the instance profile (`check_sap_profile_parameters` with `<parameter_filter>` `Autostart`). Report the value, not an assumption.
- Cluster state is read with the read-only commands in `cluster-read-only.md` (status with fail counts, configuration, fencing history, `SAPHanaSR-showAttr`, quorum; one approval for both nodes, section 4). Never send a cluster command that changes state (section 3 of that file).

## 4. AWS evidence (read-only, no approval)
- `ec2 describe_instances`: `LaunchTime` changes on every stop and start of the instance.
- CloudTrail `StopInstances`, `StartInstances`, `RebootInstances` for the instance ids in the window: event time, principal, source IP, user agent (through a helper that has the change-investigation skill; CloudTrail calls through the general AWS tool may be blocked). The principal tells you who: a person, a service, or the instance's own role (an AWS fencing agent). An OS-initiated shutdown or reboot writes no `StopInstances` event.
- Schedules that target the hosts, all read-only: `events list_rules` and `list_targets_by_rule`, `scheduler list_schedules`, `ssm describe_maintenance_windows`, `ssm describe_association` for associations such as a patch install (schedule, target tag, operation), `ssm list_commands` with `InvokedAfter` and `InvokedBefore` around the stop, and `ec2 describe_tags` for tags such as `auto-stop` and `auto-start`. A patch run shows up in `list_commands` even when no output is stored.
A helper's reading ("cluster fencing", "scheduled patching") is a first guess. Check it against the host logs before you repeat it.

## 5. The database answers `sapcontrol` but refuses SQL
Observed: all HANA processes GREEN, every `hdbsql` statement refused with `-10709 ... Connection refused (localhost:30015)`. Do not call the database down and do not retry in a loop.
1. Read the replication role on each HANA host (`run-protocol.md`, the only allowed `hdbnsutil` use): `su - <hana_sid>adm -c "hdbnsutil -sr_state"`. A host with `mode: primary` accepts SQL; a secondary does not.
2. Run the ABAP-table checks on the primary. Tell the user the map is out of date if the roles moved.
3. If both hosts report primary or neither does, stop and hand over to the failover and cluster owner.
4. State that the application server can only run when the primary database is reachable; a refused connection on the host you used does not by itself mean the application lost its database.
5. If you could not read the role, say "not checked" and list the host that refused.

## 6. Worked example (anonymized): application stopped after a host stop
This shows how the evidence fits together. It is not a finding about the system you are investigating. Reach your own conclusion, and label each link confirmed, likely or hypothesis.
Setting: an ABAP system with central services on two cluster hosts and two application servers. Users could not log on. The HANA processes were running.
Confirmed by evidence:
1. `GetSystemInstanceList` showed the ASCS and ERS rows (one GREEN row each, and a repeated GRAY row) and both application servers GRAY. `GetProcessList` of an application instance showed the dispatcher and the IGS watchdog GRAY with exit code 4. `ABAPGetWPTable` said `FAIL: DpAttachStartService failed`. `EnqGetLockTable` on the ASCS answered with an empty table.
2. The system log, read newest first, ended at `<HH:MM:SS>` on `<date>` with this sequence: "Server stopped (reason is DP_SUSPEND_REASON_MS_CONN_ERROR)" (`Q1V`), the update deactivated (`R0R`) and its dispatch info reset (`R0Z`), about 40 seconds later "Signal 1 received by operating system" from every work process (`Q0E`), the ICM terminated (`IM2`), a snapshot with reason "Hard Shutdown" (`Q41`). There was no later "Start AS ABAP instance" (`Q00`).
3. Earlier in the same log the sequence had occurred once before, on the same weekday and the same minute two weeks earlier, followed by a start twelve days later.
4. The work process traces showed the suspended state every second until the processes died on a signal.
5. The CCMS tree still held a RED operating-system alert dated about a month after the last application log entry, at the time of a later host stop. That shows the host stopped again while the application stayed down.
Conclusion (confirmed chain, links labelled): the application server lost its message server connection, suspended itself, and was terminated by a signal; it then stayed stopped for weeks (confirmed: no start entry in the log, and a later host stop is visible in the CCMS tree with the application still down). The stop times match a recurring weekday and time (confirmed for the two occurrences read). That the central services host or the cluster went away just before is likely, because the suspend reason names the message server connection (not proven; the ASCS was running when read). Who or what sent the signal is unknown (the traces do not say). Whether the application should start by itself after the host starts is unknown until the `Autostart` value is read.
Next evidence: CloudTrail for the principal and time of the host stops, the host boot history, the cluster logs and any scheduled patch or maintenance job (hand over to the failover and cluster owner and the AWS administrator), and the `Autostart` parameter.
What to tell the owners (describe, do not change): the application servers do not restart on their own after a host stop, so the system stays down until someone starts it; decide whether `Autostart` is wanted and whether the stop should be coordinated with the application servers (stop them first, start central services before them). SAP Basis owns the start order, the AWS administrator owns the host schedule, the failover and cluster owner owns the cluster side.

## 7. How to report
Answer first, in one line, using only what your evidence supports: "The application servers of `<SID>` have been stopped since `<time>` UTC (`<confirmed | likely | hypothesis>`); the cause is `<cause or unknown>`." Then the evidence table (time, source, fact), then what is confirmed, likely and unknown, then the owners. Do not reuse the conclusion of the worked example in section 6 unless your own evidence shows the same chain. Do not start the system; describe the start order and the owner.
