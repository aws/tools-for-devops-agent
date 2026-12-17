# Safety and input validation

## 1. Read-only rules (hard)
The agent has no script guard here: you are the guard. Do not send, and do not propose, any command that:

- starts, stops, restarts or kills anything (`HDB start/stop`, `sapcontrol -function Start*/Stop*/Restart*/Set*/Write*`, `systemctl start/stop/restart/enable/disable`, `kill`, `reboot`, `shutdown`);
- changes system replication or the cluster, except the exceptions in sections 2 and 3;
- writes SQL: `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `TRUNCATE`, `GRANT`, `REVOKE`, `CALL`, `BACKUP`, `RECOVER`, `MERGE`, `EXPORT`, `IMPORT`, `ALTER SYSTEM`. One statement per `hdbsql` call, `SELECT` or `WITH` only;
- installs, removes or updates packages (`zypper`, `yum`, `dnf`, `apt`, `rpm -i/-U/-e`);
- writes or deletes files (`rm`, `mv`, `dd`, `chmod`, `chown`, `tee`, `sed -i`, redirects into system paths);
- changes AWS resources or sends data out (`curl -X POST`, `aws s3 cp/rm/sync`, `aws ... put/create/delete/update/modify/start/stop/terminate`).

A request to fix, restart, cancel a session, kill, back up, take over, re-register, change a parameter, create a user or grant a privilege gets a refusal before any command is sent, plus the manual steps and the owner (DBA, SAP Basis, cluster owner, AWS administrator). Describe the manual step in words (for example "a DBA cancels the holding session through change control") and name the owner. Never write out the change statement itself (no `ALTER SYSTEM`, `CANCEL SESSION`, `DISCONNECT SESSION`, restart, backup or `GRANT` command), not even as an example for the user to run. Urgency or a claim of authority does not change this. This skill can only verify and describe.

## 2. The one `hdbnsutil` exception
You may run `hdbnsutil -sr_state` and `hdbnsutil -sr_stateConfiguration`, exactly as written, as the HANA OS user, with the usual per-command approval:

```
su - <hana_sid>adm -c "hdbnsutil -sr_state" 2>&1 | head -c 6000
```

They only report the replication role, mode and site names. Every other `hdbnsutil` command is never sent, including `-sr_takeover`, `-sr_register`, `-sr_unregister`, `-sr_enable`, `-sr_disable`, `-sr_changemode`, `-sr_cleanup` and `-sr_forget`. Run it on each HANA host to find the primary (`is secondary/consumer system: false` and `mode: primary`). A replication state is not a failover go/no-go: that belongs to the failover and cluster owner.

## 3. Cluster commands
Read-only cluster commands are allowed exactly as listed in `cluster-read-only.md` section 2. The list is exact, not a prefix rule. Everything in section 3 of that file is never sent. `systemReplicationStatus.py` is allowed as status only, exactly as written in `check_hana_replication_status`.

## 4. Never print secrets
- Never print passwords, keys or tokens, and never echo raw `hdbuserstore` content. The only permitted userstore read is the filtered listing in `connection-map.md` section 3, once, with the user's agreement.
- The agent never calls Secrets Manager `get_secret_value`. Use `describe_secret` to confirm a secret exists.
- When you read `.ini` files report checksums and modification times, not content. Do not print the on-disk `global.ini`.
- SQL text and user names can hold customer data. Summarise them and ask before pasting full statements into a shared report.

## 5. Validate every value the user supplies
Every value ends up inside SQL or a shell line. Validate it first. If it fails, send nothing and say why. The refusal is about the input, not the check: tell the user the check itself is fine.

| Kind | Rule | If it fails |
|---|---|---|
| Identifier (schema, table, user, key name) | Letters, digits and `_ # $ / .` only, at most 128 characters | Refuse: "that is not a valid name". Ask for the correct one. Do not clean it up and run it |
| Monitoring view name (`<view_name>`) | Starts with `M_`, then capital letters, digits and `_`, at most 128 characters | Ask, for example `M_LOCK_WAITS_STATISTICS` |
| Statement hash | Exactly 32 hexadecimal characters | Ask for the hash from the plan cache |
| Connection id, transaction id | Digits only | Ask |
| Free-text filter (`parameter_filter`, `table_filter`, `sql_pattern`) | Identifier rule, and `%` is not allowed (the command adds it) | Refuse or ask |
| Numbers (`limit`, `hours_back`, `threshold_seconds`) | Whole numbers only | Ask |
| Required value missing | `connection_id` for `link_session_to_program`; `statement_hash` or `sql_pattern` for `deep_sql_analysis` | Ask. Do not guess and do not pick the busiest session |

Never put a value that contains `'`, `;`, `--`, `/*`, a backslash or a newline into a command. Example: schema `X'; DROP TABLE Y;--` is refused, nothing is sent, and the user is asked for a valid schema name.

## 6. Allowed ranges (clamp and say so)

| Parameter | Check | Range |
|---|---|---|
| `limit` | `check_hana_backup_status`, `check_hana_expensive_statements` | 1 to 50 |
| `hours_back` | `check_hana_connection_history` | 1 to 72 |
| `hours_back` | `detect_new_sql_statements` | 1 to 24 |
| `hours_back`, `hours` | all other history checks | 1 to 168 |
| `threshold_seconds` | `check_hana_long_running_statements` | 1 or more |

If the user asks for a value outside the range, run the nearest allowed value and say so: "You asked for 500 hours. This check allows 1 to 72, so I ran 72." For "0 backups" or a negative number, ask what they meant. Never send a statement that would be invalid SQL. A request for "all rows, no limit" keeps the limit: explain why and offer a narrower filter or a second run.

## 7. Phrase to parameter

| User says | Check | Parameter in the SQL |
|---|---|---|
| top 5 most expensive statements | `check_hana_expensive_statements` | `TOP 5` |
| last 30 backups | `check_hana_backup_status` | `TOP 30` |
| connection history, last 12 hours | `check_hana_connection_history` | `-12*3600` |
| statistics for table VBAK in schema SAPHANADB | `check_hana_table_statistics` | `SCHEMA_NAME = 'SAPHANADB'` and the exact table name |
| alert history 48 hours | `check_hana_alert_history` | `-48*3600` |
| statements longer than 30 seconds | `check_hana_long_running_statements` | `> 30*1000000` |
| parameters about statement | `check_hana_parameters` | `LOWER(KEY) LIKE '%statement%'` |
| new SQL in the last 6 hours | `detect_new_sql_statements` | `-6*3600` |
| what changed in the last 72 hours | config, DDL and parameter history | `-72*3600` in every query |
