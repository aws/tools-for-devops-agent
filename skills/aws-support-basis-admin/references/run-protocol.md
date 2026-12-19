# Run protocol: how to send a check, approve it and read the result

Read this before the first host-side check. The skill has no scripts: every command is written out in `references/check-*.md`, and you run it with the tools the agent already has.

## 1. Two kinds of check

| Kind | Examples | How it runs | Approval |
|---|---|---|---|
| AWS-side | EC2, SSM for SAP, CloudWatch, EventBridge, SSM associations | Read-only AWS API calls | None. Works in investigations, chat and scheduled evaluations |
| Host-side | `sapcontrol`, ABAP-table SQL with `hdbsql`, OS files, Pacemaker status | SSM Run Command: service `ssm`, operation `send_command`, document `AWS-RunShellScript` | Directed action: the Agent Space needs directed actions enabled and an elevated role, and the operator approves each call in chat. Not available in autonomous investigations |

Say which kind a check is before you run it. For a host-side check say it needs approval and what it reads. If directed actions are off, or the instance is not managed by SSM, do not try: report "not run: no way to execute on the host", give the exact script for a human to run, and carry on with the AWS-side checks. Never claim a result for a check that did not run.

AWS-side checks are written as AWS CLI text. The service is the first word after `aws`, the operation is the second word in snake_case (`describe-instances` becomes `describe_instances`), options become parameters. A `--query` is a JMESPath filter. If a call is denied, name the missing permission and continue. CloudTrail lookups are not available through `use_aws`: ask a helper that has the change-investigation skill, or say they were not read.

## 2. Choose the instance and build the script

Use the instances from the connection map (`connection-map.md`). If there is no map, use the instance ids the user confirmed. Never guess or loop over instances. Which host a command belongs on is in `routing.md`:

- `sapcontrol` for work processes, ICM, gateway, system log and profile parameters: the application server host, with that instance's own number as `<SAP_NR>`.
- The enqueue table: the node where the enqueue server runs (the ASCS host with `<ASCS_NR>`, then the other central-services node if it does not answer).
- ABAP-table SQL: the HANA host that accepts SQL. **Name both HANA instance ids in one approval.** The HANA primary can change and the map can be out of date: the SQL guard at the top of every ABAP-table script makes a host that does not accept SQL print `SQL_REFUSED` and stop, so use the output of the other host. Or read the replication role first (`safety-and-validation.md` section 2) and name only the primary.
- Transport directory files: the host that mounts the transport directory (usually an application or central-services host, not the HANA host).

One approval can name several instance ids in `InstanceIds`, so one call can read all application servers with the same script. Each script prints `hostname`: say which host each block came from.

Fill every `<placeholder>` from the connection map. Do not invent values. Each check in `references/check-*.md` is a complete script: send it as written after placeholder substitution. Three script shapes occur:

**`sapcontrol` with a filter.** The function is defined once at the top of the script. It runs one function as the SAP admin user and keeps the error text:

```
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetProcessList); RC=$?
printf '%s\n' "$OUT" | head -n 60 | cut -c1-200
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```

`___RC=<n>___` is the exit code (`interpretation.md` explains it). `TOTAL_LINES` tells you how much output the filter dropped.

**SQL in a quoted here-document.** The script switches to the HANA OS user and starts with the SQL guard. A single quote inside the SQL is written `'"'"'`; do not change the quoting. Every statement ends with `|| echo "SQL_ERROR rc=$?"` so a failed statement shows its SQL code. A section that prints neither rows nor a `rows selected` line failed.

```
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== <check name> ==="
hdbsql -U <USERSTORE_KEY> -j -A '<one SELECT>' || echo "SQL_ERROR rc=$?"
HDBEOF
```

For a multi-tenant system add `-d <TENANT>` after the key.

**Shell block as root** (file checks, trace reads, host boot history): send the block unchanged.

## 3. Bundles: one approval per triage step

Combine related checks of one step into one script, with the same OS user and the same instances. Keep to about ten commands and an output under 22,000 characters.

| Bundle | Send |
|---|---|
| `first-look` | `check_sap_state_preamble` on every application and central-services host; then `check_sap_first_look_all_hosts` on the same hosts (it detects each instance's type); then `abap_first_look` on both HANA hosts |
| `app-down` | `check_sap_state_preamble`, `check_sap_enqueue_server`, `check_sap_system_log`, then `app-down-investigation.md` |
| `slow` | `check_sap_work_process_snapshot`, `check_sap_dispatcher_queue`, `check_sap_icm_status`, `check_sap_ccms_alert_tree`, per application host |
| `locks-updates` | `check_sap_locks`, `check_sap_update_records` and `check_sap_update_failures` |
| `jobs` | `check_background_jobs`, `check_spool_requests`, `check_sap_batch_input_status` on the HANA host that accepts SQL |
| `interfaces` | `check_sap_rfc_errors` and `check_sap_qrfc_luw_errors`, `check_sap_idoc_errors`, `check_sap_ale_distribution`, `check_sap_workflow_errors` |
| `transports` | `check_transport_status` parts 1 and 2 (different hosts: two scripts) |

## 4. Propose the call

Show the operator exactly what will run, then wait:

```
service:    ssm
operation:  send_command
parameters: InstanceIds  = ["<INSTANCE_ID>", ...]
            DocumentName = "AWS-RunShellScript"
            Parameters   = {"commands": ["<the script, one string>"], "executionTimeout": ["120"]}
            Comment      = "basis <n>"
```

- **Keep the Comment short and plain** (`basis 4`, `basis first look`). Long, check-name-style comments were refused by the approval layer (`APPROVAL_PIN_PROJECTION_FAILED`). If a call is refused with that error, shorten the Comment and send again once.
- Use an `executionTimeout` of 120 seconds; 45 to 60 is enough for SUM, DMO and single `sapcontrol` calls.
- In one sentence say what the script reads, that it changes nothing and what you expect back.
- The approval covers only that command on those instances. The chat card offers Approve and Deny only; there is no reusable approval, so bundling is the only way to reduce approvals. Do not promise a time-limited approval. If an approval comes back malformed and nothing ran, say so and ask how to proceed: do not claim a result.

## 5. Read the result

Poll `ssm get_command_invocation` with the returned `CommandId` and each `InstanceId` until `Status` is `Success`, `Failed`, `TimedOut` or `Cancelled`. `InProgress` is not a result: wait a few seconds and read again. Read `StandardOutputContent`, `StandardErrorContent` and `ResponseCode`. Do not apply a JMESPath filter to the whole result.

- A script that ends with a failing command has `Status` `Failed` and a non-zero `ResponseCode`, but its output is still valid: a stopped SAP instance makes `sapcontrol` exit non-zero, so read the output before you call the command failed. A script that stops at the SQL guard exits 0 and prints `SQL_REFUSED`.
- **Truncation (SSM returns at most 24,000 characters).** A missing `___RC=...___` line, a missing `rows selected` line at the end of a section, or a cut-off final line means the output was cut. Say so, and narrow the check (shorter window, tighter filter, smaller `TOP n`, or one host at a time). Do not summarise the cut part. A bare `head -c` cuts silently; the filters in the checks keep each script under the cap.
- **`hdbsql -A` pads** every NVARCHAR and VARCHAR column to its declared width and cuts a header to the width of its widest value (a one-letter status prints as `S`). The statements wrap wide columns in `SUBSTR` and left-pad short codes with `LPAD`. Keep them. If a header is still cut, read the column from the `SELECT` text.
- "Show me everything" keeps the limit: explain the 24,000-character cap and offer a narrower window, a severity, or the newest-40 view.
- Say which host, instance and UTC time each result came from, and which numbers you read versus assumed.

## 6. Failure triage

| Symptom | Likely cause | Next step |
|---|---|---|
| `APPROVAL_PIN_PROJECTION_FAILED` | Long or check-name-style `Comment` | Shorten it (`basis 4`) and resend once |
| `InvalidInstanceId` on send | Instance stopped, not registered with SSM, other account or Region | `ssm describe_instance_information`; check the Region |
| Directed action unavailable or refused | Not enabled, or no elevated role for the account | Tell the user. Give the script for a human to run |
| `AccessDenied` on `send_command` | The elevated role lacks `ssm:SendCommand` | See the README (IAM) |
| Status stays `InProgress` | Slow host | Wait and read again; do not resend |
| `FAIL: NIECONN_REFUSED` | `sapstartsrv` of that instance is not running, or the instance number is wrong | `GetSystemInstanceList` from another instance; confirm `<SAP_NR>` |
| `FAIL: DpAttachStartService failed` | The ABAP instance is not running (`sapstartsrv` is) | Process list: dispatcher GRAY. Go to `app-down-investigation.md` |
| `FAIL: IcmMniInit failed`, `FAIL: GwMonDispConnTbl4 failed`, `FAIL: No queue information available` | The ABAP instance is not running | Same as above |
| `FAIL: IAdministration.getLocks failed` from `EnqGetLockTable` | The enqueue server of that central-services node is not running (the standby node in a cluster) | Read the other central-services node. A finding only if every node gives it |
| `FAIL: Invalid parameter` from `ParameterValue` | Wrong name, or the parameter is not set in a profile (kernel default) | Check the spelling, then the profile-file fallback line the command prints |
| `su: user ... does not exist` | Wrong SID in `<sap_sid>adm` | Use the SID from the map |
| `SQL_REFUSED on <host>` | The host is a replication secondary, the SQL port is closed, or the key is not valid there | Use the other HANA host (named in the same approval). If both print it, stop and hand over to the failover and cluster owner |
| `-10709 Connection refused` while `sapcontrol` shows HANA GREEN | A replication secondary, or the SQL port is not up | Do not retry. Read the replication role on each HANA host and use the primary; the map may be out of date |
| `-10104 Invalid value for KEY` | The key does not exist for that OS user | Report once; ask the DBA. Do not guess key names |
| `authentication failed` | Wrong or expired key or password | Stop. Ask the DBA. Do not retry in a loop |
| SQL 258 `insufficient privilege` | The read-only user lacks a grant | Follow `monitoring-user-grants.md` ("When a check returns SQL 258"): name the failing check and its tables from `permissions.md`, quote the exact grant, name the database, ask the DBA, then re-run only that check. `DD07T`, `TEDS2` and `E07T` are the usual missing grants. The other sections of the script still ran |
| SQL 259 or 260 | The HANA release or the customer system differs | Column probe in `triage-playbook.md` section 5; `release-facts.md` |
| A section prints nothing and no row count | The statement did not run | Re-run that statement alone |
| `0 rows selected` | The source is genuinely empty | Report as empty, not as healthy |
