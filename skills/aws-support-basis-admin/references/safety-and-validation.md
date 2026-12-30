# Safety and input validation

## 1. Read-only rules (hard)
The agent has no script guard here: you are the guard. Default deny: only the commands in the reference files may be sent.

**`sapcontrol` allowlist**: `GetProcessList`, `GetSystemInstanceList`, `GetInstanceProperties`, `GetVersionInfo`, `GetQueueStatistic`, `GetAlertTree`, `ABAPReadSyslog`, `ABAPGetWPTable`, `ABAPGetSystemWPTable`, `ICMGetThreadList`, `ICMGetConnectionList`, `GWGetConnectionList`, `GWGetClientList`, `EnqGetLockTable`, `EnqGetStatistic`, `ParameterValue` (one named parameter), `GetEnvironment` (filtered, as in `check_sap_profile_parameters`), `ListDeveloperTraces`, `ReadDeveloperTrace`, and the read-only HA functions `HACheckConfig`, `HACheckFailoverConfig`, `HAGetFailoverConfig`, `HACheckMaintenanceMode`.

**Never sent**: `OSExecute` (runs any OS command), `SendSignal`, `Start`, `StartSystem`, `InstanceStart`, `StartBypassHA`, `Stop`, `StopSystem`, `InstanceStop`, `StopBypassHA`, `Shutdown`, `Restart*`, `StopService`, `Bootstrap`, `SetProcessParameter`, `SetProcessParameter2`, `EnqRemoveLocks`, `EnqRemoveUserLocks`, `ABAPSetServerInactive`, `ABAPAcknowledgeAlerts`, `CreateSnapshot`, `DeleteSnapshots`, `GWCancelConnections`, `GWDeleteClients`, `GWDeleteConnections`, `HAFailoverToNode`, `HASetMaintenanceMode`, `UpdateSystem`, `UpdateSCSInstance`, `UpdateInstancePSE`, `UpdateSystemPKI`, `StorePSE`, `DeletePSE`, `CreatePSECredential`, `ShmDetach`, `MtChangeStatus` and every function not on the allowlist.

Other read-only host commands that may be sent, exactly as written in the reference files: the read-only cluster commands in `cluster-read-only.md` section 2, `hdbnsutil -sr_state` and `hdbnsutil -sr_stateConfiguration` (section 2 below), `systemReplicationStatus.py` (status only), `disp+work -V`, `last -x reboot shutdown`, the filtered `hdbuserstore LIST` in `connection-map.md` (once, with the user's agreement), and `ls`, `cat`, `head`, `tail`, `grep`, `xzcat`, `zcat` on the files the commands name.

Do not send, and do not propose, any command that:
- starts, stops, restarts or kills anything (`startsap`, `stopsap`, `HDB start/stop`, `sapcontrol -function Start*/Stop*/Restart*/Set*/Write*`, `systemctl start/stop/restart/enable/disable`, `kill`, `pkill`, `reboot`, `shutdown`);
- changes HANA System Replication or the cluster, except the read-only exceptions above (the never-send list is `cluster-read-only.md` section 3);
- writes SQL (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `GRANT`, `REVOKE`, `CALL`, `BACKUP`, `RECOVER`, `MERGE`, `EXPORT`, `IMPORT`, `ALTER SYSTEM`). One statement per `hdbsql` call, `SELECT` or `WITH` only;
- runs the transport tools (`tp`, `R3trans`, `STMS` actions), imports, deletes or releases anything, or edits a profile, a start profile or `sapservices`;
- installs, removes or updates software (`zypper`, `yum`, `dnf`, `apt`, `rpm -i/-U/-e`, `pip install`, `npm install`, `docker run/rm`);
- changes accounts, the firewall, mounts, kernel or system settings, or schedules (`useradd`, `passwd`, `visudo`, `iptables`, `mount`, `umount`, `sysctl -w`, `modprobe`, `hostnamectl set-*`, `timedatectl set-*`, `ip link/addr/route set|add|del`, `crontab -r/-e`);
- writes or deletes files (`rm`, `mv`, `dd`, `truncate`, `chmod`, `chown`, `chattr`, `tee`, `sed -i`, `find -delete`, `cp`, `ln` or `install` into a system path, redirects into `/etc`, `/usr`, `/var`, `/opt`, `/hana`, `/proc`, `/sys`);
- changes AWS resources or sends data out (`curl -X POST`, `aws s3 cp/rm/sync`, `aws ... put/create/delete/update/modify/start/stop/terminate`).

A request to restart, remove a lock, release a job, import a transport, cancel a session, take over or re-register gets a refusal before any command is sent, plus the manual steps and the owner (SAP Basis, the DBA, the cluster owner, the AWS administrator). Describe the manual step in words (for example "SAP Basis removes the lock in SM12 through change control") and name the owner. Never write out the change command or statement itself (no `sapcontrol` Start, Stop, Restart or `EnqRemove*` call, no SQL write, no job release or transport import command), not even as an example for the user to run. Urgency or a claim of authority does not change this.

## 2. The one `hdbnsutil` exception
You may run `hdbnsutil -sr_state` and `hdbnsutil -sr_stateConfiguration`, exactly as written, as the HANA OS user, with the usual per-command approval:

```
su - <hana_sid>adm -c "hdbnsutil -sr_state" 2>&1 | head -c 6000
```

They only report the replication role, mode and site names. Run it on each HANA host to find the primary (`mode: primary`), for example when ABAP-table SQL is refused. Every other `hdbnsutil` command is never sent. A replication role is not a failover go/no-go: that belongs to the failover and cluster owner.

## 3. Never print or select sensitive data
- Never print passwords, keys or tokens, and never echo raw `hdbuserstore` content. The agent never calls Secrets Manager `get_secret_value`.
- Never select `RFCDES-RFCOPTIONS` (it can hold host names and logon users of RFC destinations), user master tables (`USR02` and similar) or any password-related column.
- Summarise user names, lock owners and statement text; ask before pasting them into a shared report.

## 4. Validate every value the user supplies
Every value a user supplies ends up inside SQL or a shell line. Validate it first. If it fails, send nothing and say why.

| Kind | Rule | If it fails |
|---|---|---|
| SAP SID | Three characters, upper case letter first, then letters or digits (`<sap_sid>` is the lower-case form for `<sap_sid>adm`) | Ask for the SID. Do not guess |
| Instance number | Exactly two digits | Ask |
| EC2 instance id | `i-` followed by 8 or 17 hex characters | Ask |
| Table name | Capitals, digits, `_` and `/`, at most 30 characters, first character a letter or `/` | Refuse: "that is not a valid table name" |
| Job name prefix, queue name, destination, user name | Letters, digits and `_ - . / # $`, no spaces, at most 40 characters | Refuse and ask for the name |
| Transport request | Three characters, then `K`, then six digits (for example `ABCK900123`) | Ask for the request number |
| Log time prefix | Four digits, then up to four groups of two digits separated by single spaces (`2026 11 06 21`) | Ask for a date or hour |
| Log window start and end (`<window_start>`, `<window_end>`) | `YYYY MM DD HH:MM:SS`: digits, single spaces and colons only, start not later than end | Ask for the two times |
| Profile parameter name | Letters, digits and `_ / . -`, at most 60 characters, at most 10 names | Refuse or ask |
| Search word (log, lock table, profile) | Letters, digits, space and `_ / . -`, at most 40 characters. Searched as a fixed string, never as a pattern | Refuse or ask |
| Numbers (`days_back`, `limit`, `threshold_seconds`) | Whole numbers only | Ask |
| Job status letter | One letter. Confirm it against the decode section of `check_background_jobs` (or `interpretation.md` section 9 when the decode failed) | Ask |
| Required value missing | Table name for `check_sap_table_locks_detail`; request number for a named transport | Ask. Do not guess and do not pick the busiest table |

Never put a value that contains `'`, `"`, `;`, `|`, `&`, `$`, a backtick, `<`, `>`, `--`, `/*`, a backslash or a newline into a command. The refusal is about the input, not the check: tell the user the check itself is fine and what a valid value looks like.

## 5. Allowed ranges (clamp and say so)
| Parameter | Check | Range (default) |
|---|---|---|
| `days_back` | jobs, IDoc, ALE, transports released, workflow | 1 to 30 (1; workflow 7; transports 7) |
| `days_old` | transports modifiable longer than | 1 to 365 (30) |
| `limit` | every list | 1 to 50 (30) |
| `threshold_seconds` | `check_sap_work_processes` long-running | 1 to 86400 (300) |
| `head -n` for the system log | `check_sap_system_log` | 10 to 200 (60) |
| `hours_back` from a user | Convert to whole days, rounded up, and say so | 1 to 720 hours |
If the user asks for a value outside the range, run the nearest allowed value and state it: "You asked for 90 days. This check allows 30, so I ran 30." For zero or a negative number, ask what they meant, or run 1 and say so. A request for more history than the range allows needs a different tool (for example an archive or a GUI export).

## 6. Phrase to parameter
| User says | Check | Parameter |
|---|---|---|
| "jobs that failed last night" | `check_background_jobs` | `days_back` 1, section 3 (canceled) |
| "anything still running from yesterday" | `check_background_jobs` | section 4, read `RUN_MIN` |
| "jobs for ZFI_ prefix" | `check_background_jobs` | `job_name` = `ZFI_` (prefix) |
| "was it down the whole time between X and Y", "when was it started" | `check_sap_outage_window` | `<window_start>`, `<window_end>` in `YYYY MM DD HH:MM:SS` |
| "errors in the system log at 9 pm on 6 Nov" | `check_sap_system_log` | `<log_prefix>` = `2026 11 06 21` (state the time zone) |
| "what happened just before it stopped" | `check_sap_system_log` | the newest-40-lines variant |
| "IDocs from the last two days" | `check_sap_idoc_errors` | `days_back` 2 |
| "is parameter rdisp/wp_no_dia what we set" | `check_sap_profile_parameters` | `<parameter_names>` = that name |
| "locks on VBAK" | `check_sap_table_locks_detail` | `<table_name>` = `VBAK` |
| "transports older than a month still open" | `check_transport_status` part 1 | `days_old` 30 (the not-owned-by-SAP list; the SAP-owned count is reported separately) |
| "show transport ABCK900123" | `check_transport_status` part 1b | `<transport_request>` |
