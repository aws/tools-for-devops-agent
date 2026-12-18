# Reading results: exit codes, signatures, messages and verdicts

## 1. `sapcontrol` exit codes
The `___RC=<n>___` line is the exit code of the `sapcontrol` call.
| Exit code | Meaning | Typical situation |
|---|---|---|
| 0 | The call succeeded (`GetSystemInstanceList`, `EnqGetLockTable`, `ABAPReadSyslog`, `GetAlertTree`, `ParameterValue`) | yes, for several calls |
| 1 | The call failed (for example `FAIL: DpAttachStartService failed`) | yes |
| 3 | `GetProcessList`: all processes of the instance run (GREEN) | yes, on the HANA instance and on running ABAP and central-services instances |
| 2 | `GetProcessList`: some processes run, some do not (YELLOW, partially available) | not observed |
| 4 | `GetProcessList`: all processes of the instance are stopped (GRAY) | yes, on stopped application and central-services instances |
| other | Not seen. `StartWait`, `StopWait` and related functions use their own codes; this skill never calls them | no |
The status exit codes apply to `GetProcessList`, `GetSystemInstanceList`, `GetInstanceProcessList` and `GetVersionInfo`. `GetSystemInstanceList` returned 0.
Do not read exit code 4 as an error and do not read exit 1 as "stopped": the first means every process is stopped, the second means the call itself failed. For a mix of GREEN and GRAY rows, read the `dispstatus` column of each row; the exit code alone is not enough. The summary line printed by the commands counts the rows.

`GetProcessList` columns: `name, description, dispstatus, textstatus, starttime, elapsedtime, pid`. `dispstatus` is GREEN (running), YELLOW (starting or degraded), GRAY (stopped) or RED (failed). A GRAY row has no start time.

## 2. Failure signatures (a `FAIL:` line is a result)
| Output | Meaning |
|---|---|
| `FAIL: DpAttachStartService failed` (exit 1) | The ABAP instance is not running; `sapstartsrv` is |
| `FAIL: IcmMniInit failed: Internal ICM error` (exit 1) | The ICM of an instance that is not running |
| `FAIL: GwMonDispConnTbl4 failed` (exit 1) | The gateway of an instance that is not running |
| `FAIL: No queue information available` (exit 1) | Dispatcher queue statistics need a running dispatcher |
| `FAIL: IAdministration.getLocks failed: Error` (exit 1) from `EnqGetLockTable` | The enqueue server of that central-services node is not running (its process list shows `enq_server` GRAY). In a cluster the other node holds the lock table: read that one. Observed on the standby node of a running system, so it is not an outage by itself. It is a finding only when every node gives it |
| `OK` and only a header row (exit 0) from `ABAPGetSystemWPTable` | No work processes to list; with a stopped dispatcher this is not "idle" |
| `FAIL: NIECONN_REFUSED` or `connection refused` | `sapstartsrv` is not running for that instance number, or the number is wrong |
| `FAIL: Invalid parameter` from `ParameterValue` | `ParameterValue` has no value for that name: the name is wrong, or the parameter is not set in a profile (the kernel default applies). Use the profile-file fallback in `check_sap_profile_parameters` |
| `FAIL: ... authentication` or `not authorized` | The function is protected and was not run as the SAP admin user locally |
| `su: user <sid>adm does not exist`, `su: ... No such file or directory` | Wrong SID, or the host has no such system |
| `command not found` | The tool is not installed on that host |
| `SQL_REFUSED on <host>: not accepting SQL ...` (printed by the SQL guard; the script stops) | That HANA host does not accept SQL: a replication secondary, a SQL port that is not open, or a userstore key that is not valid for that host. Use the other HANA host. If both print it, stop and hand over to the failover and cluster owner |
| hdbsql `-10709 Connection failed ... Connection refused (localhost:<port>)` | The same condition seen without the guard (scripts that do not start with it) |
| hdbsql `* 258: insufficient privilege` on one section | The monitoring user lacks a grant for that table. The other sections still run. Name the table and the grant in the README (read-only database user) |
Also not a status: a result that contains `FAIL:`, `does not exist`, `command not found`, `no such file`, `permission denied`, `authentication failed`, `connection refused` or `NIECONN`. Typical causes: instance stopped, wrong instance number, wrong SID.
Example read-out (observed): `GetProcessList` shows `dispstatus GRAY / textstatus Stopped` for `disp+work`: the application is down even though the host is up. Report the signature and the likely cause; do not retry in a loop.

### 2.1 Format of a `ParameterValue` answer (observed on a running instance)
| Call result | Lines printed |
|---|---|
| Value found | a blank line, a timestamp line `DD.MM.YYYY HH:MM:SS`, `ParameterValue`, `OK`, a blank line, the value on its own line |
| No value | a blank line, the timestamp, `ParameterValue`, `FAIL: Invalid parameter` |
The commands remove the blank, timestamp, `ParameterValue` and `OK` lines with `grep -v`, so what remains is the value or the `FAIL:` line. A directory parameter such as `DIR_TRANS` is printed as a line that starts with `/`. If the first line after the filter is empty or odd, run the call once without the filter and read it.

## 3. Typical system log messages
`ABAPReadSyslog` columns: `Time, Typ, Client, User, Tcode, MNo, Text, Severity`. `Typ` is the process type and number (`D0` dialog 0, `B11` batch 11, `U10` update 10, `V18` update 2, `S17` spool 17, `DP` dispatcher, `IC` ICM, `RD` gateway reader). `MNo` is the message key. Severity is GREEN, YELLOW, RED or GRAY.
| `MNo` | Text as printed | Read it as |
|---|---|---|
| `Q00` | Start AS ABAP instance | The instance was started |
| `Q4I`, `Q4J` | Server startup procedure started / finished (step: ...) | Start progress |
| `Q4E` | The status of AS ABAP instance has been changed from STARTING to ACTIVE | Start completed |
| `A10` | Initialization complete | A work process is initialised |
| `Q01`, `Q02` | Starts / Stops work process n (PID = ...) | A work process was started or stopped; many at once is a start or a stop of the instance |
| `Q0K` | Connection to message server (mshost = ...) opened | The server attached to the message server |
| `R2P` | Server in status YELLOW or GREEN (reason: ...) | State of the server in the system: reasons include "Suspended server not attached to message server", "Running", "Server in state STARTING" |
| `Q1V` | Server stopped (reason is DP_SUSPEND_REASON_MS_CONN_ERROR) | The server suspended itself because it lost the message server connection |
| `R0R` | The update was deactivated following a system error | Update is off; documents are not being saved by the update |
| `R0Z` | The update dispatch info was reset | Accompanies `R0R` |
| `Q0E` | Signal n received by operating system | The process got an OS signal (1 = hangup, 6 = abort). Does not say who sent it |
| `R0H` | Error handling canceled | Follows a signal in a work process |
| `IM1`, `IM2`, `IM3` | ICM started / terminated / ready for operation | Web entry point state |
| `Q41` | Snapshot n created; reason: Hard Shutdown | The kernel took a snapshot at a hard shutdown |
| `S00`, `S30` | SAP gateway started / closed | Gateway state |
| `D01` | Transaction canceled `<name>` | A transaction was ended by the system; the text carries the reason code |
| `ABD` | Short dump deleted with default tool RSSNAPDL | Housekeeping, not an error |
| `BPF`, `BPG` | Buffer load process started / ended | Normal at start |
Typical stop sequence: `Q1V` (suspended), `R0R` and `R0Z`, then `Q0E` from every process, `IM2`, `Q41`. Typical start sequence: `Q00`, `Q01` for each work process, `IM1`, `Q0K`, `R2P` YELLOW, `Q4I`, `Q4J`, `Q4E`, `A10`, `R2P` GREEN. **A start is not always logged as `Q00`.** A start can write `S00`, `Q01` for every work process, `IM1` and `Q4E` without a `Q00`. So treat any of these as a start marker: `Q00`, `Q01` (several at once), `IM1`, `IM3`, `S00`, `Q4E`. A stop with none of these after it means the instance has not been started again. To confirm that for a window, use the window check in `app-down-investigation.md` section 2.1 (it searches all six markers and counts the log lines in the window); never rely on the absence of `Q00` alone.
The log is read newest first. Many identical lines at the same second (one per work process) are one event; count them.

## 4. Work process table values
Columns of `ABAPGetWPTable` (one instance): `No, Typ, Pid, Status, Reason, Start, Err, Sem, Cpu, Time, Program, Client, User, Action, Table`. Columns of `ABAPGetSystemWPTable` (every instance of the system): the same with an `Instance` column first. Type `DIA` dialog, `UPD` update, `UP2` update 2, `BTC` batch, `SPO` spool, `ENQ` enqueue. `Status` is `Wait` (free), `Running`, or `Hold` or `Stop` (waiting on a resource or stopped); these values follow SM50.
`Running`, `Hold` and `Stop` rows and a filled `Time` column were not seen. `Time` is read as seconds in the current state; confirm on the first busy instance. Use the per-instance table for counts; the system-wide table lists every instance together, so two application servers return the same, doubled table.

## 5. Verdict rules (apply them yourself)
| Check | Rule |
|---|---|
| Instance health | Every process GREEN and exit 3 is running. Any GRAY is stopped or partly stopped; say which rows |
| Application available to users | Dispatcher GREEN, message server reachable (ASCS row), ICM GREEN. Anything else is "not available" with the reason |
| Update system | Zero pending update requests and no `R0R` in the window is healthy. Pending records older than the playbook threshold, or `R0R`, is a finding |
| Jobs | Canceled jobs in the window, active jobs far beyond their usual runtime, ready jobs waiting with no free batch process are findings; scheduled and released jobs are not |
| Interfaces | Any tRFC or qRFC entry in an error state, or an IDoc error, with its age and destination |
| Transports | A modifiable request owned by someone other than `SAP` and older than the customer's limit is hygiene; SAP-owned modifiable requests are shipped content and are reported as a count. A released request not yet imported in the target is a finding only when the import queue or log shows it |
Thresholds are in `triage-playbook.md` and are defaults, not SAP rules. Say so.

## 8. Output you must treat carefully
- An empty result is not a pass. Say "no rows returned" or "header only" and name the likely reason (instance stopped, filter too narrow, audit disabled, retention elapsed, wrong schema, wrong host).
- Row limits: most commands use `TOP n` or `head -n`. If the result hits the limit, report it as "at least n".
- SSM returns at most 24,000 characters. A missing `___RC=...___` line or a cut-off final line means truncation.
- Timestamps: `sapcontrol` answers `DD.MM.YYYY HH:MM:SS`, the log `YYYY MM DD HH:MM:SS`, ABAP columns `YYYYMMDD` and `HHMMSS`. Timestamps in HANA views are server time (often UTC). State the zone you assume.
- Do not paste secrets, tokens, password hashes, user lists or full statement text into reports without the user's go-ahead.
- `hdbsql -A` prints each column no wider than its data, so a header can be cut when the data is shorter than the name (a one-letter status column prints as `S`). The commands left-pad the one-letter and short code columns (`LPAD(..., 12) AS NAME`) so the header stays readable. If a header is still cut, read the column from the `SELECT` text instead of guessing.

## 9. Status letters when the system's own decode cannot be read
The commands decode job, transport and IDoc status codes from `DD07T` and `TEDS2` in the same script. The system's own meanings are **not read** when the monitoring user gets SQL 258 on `DD07T` or `TEDS2`. Until the DBA adds the grants (see the README, read-only database user), use these documented meanings and say that they come from SAP documentation, not from the system:
| Area | Letters or codes | Documented meaning |
|---|---|---|
| Job status (`TBTCO-STATUS`) | `P` scheduled, `S` released, `Y` ready, `R` active, `F` finished, `A` canceled, `Z` put active | Domain `BTCSTATUS` |
| Transport request status (`E070-TRSTATUS`) | `D` modifiable, `L` modifiable and protected, `R` released, `N` released with import protection | Domain `TRSTATUS` |
| IDoc status, error | outbound `02 04 05 07 09 11 20 23 26 29 31 34 37 40`; inbound `51 54 56 60 61 63 65 68` | `61` is a warning (processing despite syntax error); `63` is an error passing the IDoc to the application; `29` and `65` are errors in the ALE service; `40` means the application document was not created in the receiving system; `51` and `56` are inbound errors |
| IDoc status, backlog | `30` ready for dispatch, `64` ready to be passed to the application, `66` waiting for a predecessor | A backlog that is old is worse than a few fresh errors |
| IDoc direction (`EDIDC-DIRECT`) | `1` outbound, `2` inbound | |
| tRFC and qRFC states | `SYSFAIL`, `CPICERR`, `RETRY` (tRFC); `SYSFAIL`, `CPICERR`, `STOP`, `NOSEND`, `NOSENDS`, `WAITSTOP`, `ARETRY` (qRFC) | Names as used in the statements; the sections print the states that are present |
Batch input states (`APQI-QSTATE`) and `VBHDR-VBSTATE` values have no documented decode in this skill: print the values and ask the user or the DBA what they mean on the system.

## 10. Kernel patch level
Parse `kernel release` and `patch number` from `disp+work -V` (fallback: `sapcontrol GetVersionInfo`). PASS if the patch is at or above the customer's floor, else WARNING. The default floor of 100 is a conservative default, not an SAP recommendation for the release: ask the customer for their floor and say the default was used. Report it whenever the kernel comes up.

Kernel patch level, read-only (application host; `disp+work -V` prints the kernel release and patch; the fallback works while the instance is stopped). `disp+work -V` prints the lines `kernel release`, `kernel make variant`, `compiled on`, `compiled for` and `patch number`:
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
echo "=== disp+work -V (release and patch lines) ==="
su - <sap_sid>adm -c "disp+work -V" 2>&1 | grep -i -E 'kernel release|patch number|compiled|make variant' | head -n 10
echo "=== GetVersionInfo (fallback) ==="
OUT=$(sc <SAP_NR> GetVersionInfo); RC=$?
printf '%s\n' "$OUT" | grep -E 'disp\+work|sapstartsrv|enq_server|msg_server|gwrd|icman' | cut -c1-200 | head -n 10
echo "___RC=${RC}___"
```
