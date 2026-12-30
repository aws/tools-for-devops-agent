# Run protocol: how to send a check, approve it and read the result

Read this before the first host-side check. The skill has no scripts: every command is written out in `references/check-*.md`, and you run it with the tools the agent already has.

## 1. Three kinds of check

| Kind | Examples | How it runs | Approval |
|---|---|---|---|
| AWS-side | EC2 describe, SSM for SAP, CloudWatch, EventBridge, SSM associations | Read-only AWS API calls | None |
| Host-side | HANA SQL (`hdbsql`), `sapcontrol`, OS files and logs | SSM Run Command: service `ssm`, operation `send_command`, document `AWS-RunShellScript` | Directed action: the operator approves each call in chat. Not available in autonomous investigations |

Say which kind a check is before you run it. For a host-side check, say it needs approval and what it reads. If directed actions are off, or the instance is not managed by SSM, do not try: report "not run: no way to execute on the host", give the exact script for a human to run, and carry on with the AWS-side checks. Never claim a result for a check that did not run.

AWS-side checks are written as AWS CLI text. The service is the first word after `aws`, the operation is the second word in snake_case (`describe-instances` becomes `describe_instances`), options become parameters. A `--query` is a JMESPath filter. If a call is denied, name the missing permission and continue. CloudTrail lookups are not available through `use_aws`; ask a helper that has the change-investigation skill, or say they were not read.

## 2. The wrapper and the bundle

Every HANA check is a list of `hdbsql` statements (and `echo` headers). Put one or more checks into this wrapper, fill every `<placeholder>` from the connection map, and send it as one script. Do not change the quoting: a single quote inside the SQL is written `'"'"'`.

```bash
OUT=$(su - <hana_sid>adm << 'HDBEOF' 2>&1
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
<the statements of the checks, in order>
HDBEOF
)
echo "TOTAL_BYTES=${#OUT}"; echo "$OUT" | head -c 20000; echo; echo "PRINTED_LIMIT=20000"
```

- For a multi-tenant system add `-d <TENANT>` after the key in every `hdbsql` call.
- The guard line makes a host that does not accept SQL (a replication secondary, a closed port, a key that is not valid there) print one `SQL_REFUSED` line and stop. Name both HANA instance ids in one approval and use the output of the host that did not print it. If both refuse, or both run, stop and hand over to the failover and cluster owner.
- Every statement ends with `|| echo "SQL_ERROR rc=$?"`. An error is printed with its SQL code. A section that prints neither rows nor a `rows selected` line failed: re-run that statement alone.
- Shell blocks that run as root (trace files, `.ini` checksums, `check_hana_status`, cluster commands) are sent as their own script, not inside the `<hana_sid>adm` wrapper.

**Bundles.** One approval per bundle. Keep one OS user per script, at most about ten statements and an output under 20,000 characters. Run heavy views (`M_CS_TABLES` filtered by schema or `LIKE`, `M_SQL_PLAN_CACHE`, `M_EXPENSIVE_STATEMENTS`, `M_CS_UNLOADS`) one at a time, outside peak hours for repeats, and say so.

| Bundle | Checks, in order |
|---|---|
| `first-look` | `check_hana_state_preamble`, `check_hana_memory`, `check_hana_disk_usage`, `check_hana_alerts`, `check_hana_blocked_transactions`, `check_hana_backup_status`, `check_hana_license_status`. Send `check_hana_status` (root) with it as a second script when the host state is unknown |
| `memory` | `check_hana_memory`, `check_hana_memory_detail`, `check_hana_memory_allocation_detail`, `check_hana_garbage_collection`, `check_hana_row_store_size`; then `check_hana_column_store_unloads` and `check_hana_trace_files` (root) |
| `locks` | `check_hana_blocked_transactions`, `check_hana_record_locks`, `check_hana_lock_wait_chain`, `check_hana_enqueue_statistics`; then `link_session_to_program` for a holder id |
| `sql` | `check_hana_long_running_statements`, `check_hana_sql_plan_cache`, `detect_new_sql_statements`; then `check_hana_plan_stability` |
| `backup-capacity` | `check_hana_backup_status`, `check_hana_disk_usage`, `check_hana_redo_log`, `check_hana_savepoints`, `check_hana_io_statistics`, `check_hana_license_status` |
| `config-drift` | `check_hana_parameters`, `check_hana_parameter_history`, `check_hana_config_change_history`, `check_hana_ddl_changes`, `check_hana_audit_trail`; then `check_hana_ini_files` (root) |
| `restart` | `check_hana_state_preamble`, then `restart-investigation.md` |

## 3. Propose the call

Show the operator exactly what will run, then wait:

```
service:    ssm
operation:  send_command
parameters: InstanceIds  = ["<INSTANCE_ID>"]            (both HANA hosts when the primary is unknown)
            DocumentName = "AWS-RunShellScript"
            Parameters   = {"commands": ["<the script, one string>"]}
            Comment      = "hana <n>"
```

- **Keep the Comment short and plain** (`hana 1`, `hana first look`). Long, check-name-style comments were refused by the approval layer (`APPROVAL_PIN_PROJECTION_FAILED`). If a call is refused with that error, shorten the Comment and send again once.
- In one sentence say what the script reads, that it changes nothing, and what you expect back (rows, size).
- The approval covers only that command on that instance. The chat card offers Approve and Deny only; there is no reusable approval, so bundling is the only way to reduce approvals. Do not promise a time-limited approval.
- Never send a script that contains a write, whatever the user says (`safety-and-validation.md`).

## 4. Read the result

Poll `ssm get_command_invocation` with the returned `CommandId` and the same `InstanceId` until `Status` is `Success`, `Failed`, `TimedOut` or `Cancelled`. `InProgress` is not a result: wait a few seconds and read again (a heavy view can take 15 s or more). Read `StandardOutputContent`, `StandardErrorContent` and `ResponseCode`. Do not apply a JMESPath filter to the result; read the full object.

- `TOTAL_BYTES` above `PRINTED_LIMIT` means the output was cut: say "output was truncated at 20,000 of N bytes" and offer a narrower window, fewer columns or a smaller `TOP n`. A missing `rows selected` line at the end of a section also means that section was cut. Do not summarise the cut part.
- Columns of type NVARCHAR and VARCHAR are padded to their declared width by `hdbsql -A`. Wrap wide ones in `SUBSTR(<col>, 1, <n>)`. A header for a view with very wide columns can fill the whole cap by itself.
- A cut-off last line without the markers also means truncation (SSM returns at most 24,000 characters).
- Say which host and which UTC time each result came from.

## 5. Failure triage

| Symptom | Likely cause | Next step |
|---|---|---|
| `APPROVAL_PIN_PROJECTION_FAILED` | Long or check-name-style `Comment` | Shorten it (`hana 12`) and resend once |
| `InvalidInstanceId` on send | Instance stopped, not registered with SSM, other account or Region | `ssm describe_instance_information`; check the Region |
| Directed action unavailable or refused | Not enabled, or no elevated role for the account | Tell the user. Give the script for a human to run |
| `AccessDenied` on `send_command` | The elevated role lacks `ssm:SendCommand` | See the README permissions |
| `SQL_REFUSED` | Host is a replication secondary, SQL port closed, or the key is not valid there | Use the other HANA host; do not retry on this one |
| `-10709 Connection failed ... refused`, processes GRAY or RED | HANA is down on a running host | A down system is a finding, not a defect of the skill |
| `-10709` and processes GREEN | HANA is up but not accepting SQL (secondary, or SQL port issue) | Same as `SQL_REFUSED` |
| `-10104 Invalid value for KEY` | The userstore key does not exist for that OS user | Report once, ask for the key name, do not guess other names, do not run `hdbuserstore LIST` |
| `authentication failed` | Credential problem | Stop. Do not retry (it locks the monitoring user). Ask the DBA. Mention the secret name from the map now |
| SQL 258 `insufficient privilege` | The monitoring user lacks a grant | Follow `monitoring-user-grants.md` ("When a check returns SQL 258"): name the failing check and its views from `permissions.md`, quote the exact grant, name the database, ask the DBA, then re-run only that check |
| SQL 259 or 260 | Release differs | `release-facts.md`; confirm the column with `SYS.VIEW_COLUMNS`; tell the user what you substituted |
| Status stays `InProgress` | Heavy view or slow host | Wait and read again; do not resend |
