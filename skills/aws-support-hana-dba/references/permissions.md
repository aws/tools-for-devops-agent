# Permissions required

Everything the skill needs, in one place. The customer grants all of it. The skill grants nothing, creates no user and never reads a secret value.

Three layers must be in place before the checks work: AWS IAM, the SAP host, and the HANA monitoring user.

## 1. AWS IAM

### 1.1 Agent Space role (read-only, no approval needed)
The default `AIDevOpsAgentAccessPolicy` already covers most of this. Each action and why the skill uses it:

| Action | Used for |
|---|---|
| `ec2:DescribeInstances`, `ec2:DescribeTags` | Find the HANA hosts and check that they run |
| `ec2:DescribeRouteTables` | Network evidence when a host is unreachable |
| `ssm:DescribeInstanceInformation` | Check that SSM reaches each host (`PingStatus` `Online`) |
| `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations`, `ssm:ListCommands` | Read the result of an approved script |
| `ssm:DescribeAssociation`, `ssm:ListAssociations`, `ssm:DescribeAssociationExecutions`, `ssm:DescribeAssociationExecutionTargets`, `ssm:DescribeMaintenanceWindows`, `ssm:DescribeInstancePatchStates` | Restart investigation: scheduled patching or maintenance that stopped a host |
| `ssm-sap:ListApplications`, `ssm-sap:GetApplication`, `ssm-sap:ListComponents`, `ssm-sap:ListDatabases` | Discover SIDs, instance numbers and hosts for the connection map |
| `events:ListRules`, `events:ListTargetsByRule`, `scheduler:ListSchedules` | Restart investigation: scheduled stops |
| `cloudwatch:GetMetricStatistics`, `tag:GetResources` | Host metrics around an incident, tag lookup |
| `secretsmanager:ListSecrets`, `secretsmanager:DescribeSecret` | Names only, to record the secret name in the connection map |

The agent role needs no `secretsmanager:GetSecretValue`. If a call is denied, the agent names the action and carries on with the evidence it has. The JSON policy is in the README.

### 1.2 Elevated role (directed actions, one approval per script)
| Action | Scope | Used for |
|---|---|---|
| `ssm:SendCommand` | The SAP instances (by tag) and the document `AWS-RunShellScript` | Run the approved read-only script on a HANA host |
| `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations` | `*` | Read the output |

`AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Limit the role to the SAP instances by tag, give it no other write permission, and rely on the approval card to review each script. The trust policy must allow `sts:AssumeRole`, `sts:SetSourceIdentity` and `sts:TagSession` for the Ops Agent service principal with the confused-deputy conditions from the Ops Agent security documentation.

### 1.3 Instance profile of each SAP host
- The SSM Agent must run and the instance profile must allow it to register with Systems Manager (the managed policy `AmazonSSMManagedInstanceCore` or an equivalent).
- The profile does not need access to Secrets Manager for this skill. The credential is an `hdbuserstore` key already on the host.
- Long outputs are cut by Run Command. The skill checks every result for truncation and says so. Optional: send command output to an S3 bucket or CloudWatch Logs if your policy wants a copy.

## 2. Operating system on the HANA hosts

Run Command executes as `root`. The skill then switches to the HANA OS user with `su - <sid>adm -c "..."`. All commands are read-only.

| What | Needed for |
|---|---|
| `su` to `<sid>adm` allowed from root; `<sid>adm` can read its own `hdbuserstore` | Every SQL check (`hdbsql -U <key>`) |
| `hdbsql`, `sapcontrol`, `hdbnsutil`, `HDB` in the HANA installation | SQL, process state, replication role |
| `python` for `systemReplicationStatus.py` (part of the HANA installation, primary host only) | `check_hana_replication_status` |
| Read access to `/usr/sap/<SID>/HDB<nr>/<host>/trace` (list and search) | `check_hana_trace_files` |
| `stat` on the HANA configuration directory (`/hana/shared/<SID>/global/hdb/custom/config`): file permissions, owner, size and time only, never content | `check_hana_ini_files` |
| Read access to `/var/log/messages*`, `/var/log/zypp/history` and `last -x` | `restart-investigation.md` |
| Cluster tools: `crm_mon`, `crm`, `corosync-quorumtool`, `corosync-cfgtool`, `SAPHanaSR-showAttr`, `stonith_admin --list-registered`/`--history` (SUSE), or `pcs` (Red Hat) | Cluster snapshot. The exact list is in `cluster-read-only.md`. A missing tool prints a "not found" line and the check continues |

The skill never sends a start, stop, takeover, register, fence or any command that writes. See `safety-and-validation.md`.

## 3. HANA monitoring user

### 3.1 What it is
The copy-paste statements are in `monitoring-user-grants.md`.

- One database user for the skill, created by the DBA on the **system database and on the tenant**. Use a dedicated name, not `SYSTEM`.
- It is reached only through an `hdbuserstore` key on the HANA host, for the OS user `<sid>adm`. No password passes through the agent, Run Command or CloudTrail.
- Password lifetime disabled, so the key does not expire. Create it with `NO FORCE_FIRST_PASSWORD_CHANGE`.

### 3.2 Roles and system privileges
| Grant | Why |
|---|---|
| Role `MONITORING` | Read-only access to the system, monitoring and statistics views (`SYS.M_*`, `_SYS_STATISTICS`) |
| System privilege `CATALOG READ` | Unfiltered read of catalog metadata and system views (`SYS.TABLES`, `SYS.VIEWS`, `SYS.PROCEDURES`, `SYS.VIEW_COLUMNS`, `SYS.SCHEMAS`) |
| System privilege `AUDIT READ` | Read `SYS.AUDIT_LOG` for the parameter, DDL and audit checks |

The explicit `GRANT SELECT` list in the README repeats the views in section 3.3 on purpose. It keeps the checks working if a customer replaces `MONITORING` with a narrower custom role. SAP describes `MONITORING` as read-only; confirm on your release that it covers every view below, which is what the readiness check does.

### 3.3 Views each check reads
The list is derived from the SQL in `references/check-*.md`, so it matches what is sent. `SELECT` on these is all a check needs.

| Check | Views |
|---|---|
| `check_hana_backup_status` | `SYS.M_BACKUP_CATALOG` |
| `check_hana_disk_usage` | `SYS.M_DISKS`, `SYS.M_LOG_SEGMENTS` |
| `check_hana_redo_log` | `SYS.M_DISKS`, `SYS.M_LOG_BUFFERS`, `SYS.M_LOG_SEGMENTS` |
| `check_hana_savepoints` | `SYS.M_SAVEPOINTS` |
| `check_hana_persistence_history` | `SYS.M_SAVEPOINTS` |
| `check_hana_io_statistics` | `SYS.M_VOLUME_IO_TOTAL_STATISTICS` |
| `check_hana_license_status` | `SYS.M_LICENSE` |
| `check_hana_alerts` | `_SYS_STATISTICS.STATISTICS_CURRENT_ALERTS` |
| `check_hana_alert_history` | `_SYS_STATISTICS.STATISTICS_ALERTS_BASE`, `_SYS_STATISTICS.STATISTICS_ALERT_INFORMATION`, `_SYS_STATISTICS.STATISTICS_CURRENT_ALERTS` |
| `check_hana_parameters` | `SYS.M_INIFILE_CONTENTS` |
| `check_hana_parameter_history` | `SYS.M_INIFILE_CONTENT_HISTORY` |
| `check_hana_config_change_history` | `SYS.M_INIFILE_CONTENTS`, `SYS.AUDIT_LOG`, `SYS.M_INIFILE_CONTENT_HISTORY` |
| `check_hana_ini_files` | none (host command only) |
| `check_hana_ddl_changes` | `SYS.AUDIT_LOG`, `SYS.PROCEDURES`, `SYS.TABLES`, `SYS.VIEWS` |
| `check_hana_audit_trail` | `SYS.AUDIT_LOG`, `SYS.AUDIT_POLICIES`, `SYS.M_INIFILE_CONTENTS` |
| `check_hana_column_units` | `SYS.M_MONITOR_COLUMNS` |
| `check_hana_blocked_transactions` | `SYS.M_BLOCKED_TRANSACTIONS`, `SYS.M_OBJECT_LOCKS` |
| `check_hana_record_locks` | `SYS.M_RECORD_LOCKS` |
| `check_hana_lock_wait_chain` | `SYS.M_ACTIVE_STATEMENTS`, `SYS.M_BLOCKED_TRANSACTIONS`, `SYS.M_CONNECTIONS`, `SYS.M_OBJECT_LOCKS` |
| `link_session_to_program` | `SYS.M_ACTIVE_STATEMENTS`, `SYS.M_CONNECTIONS`, `SYS.M_OBJECT_LOCKS`, `SYS.M_TRANSACTIONS` |
| `check_hana_enqueue_statistics` | `SYS.M_BLOCKED_TRANSACTIONS`, `SYS.M_INIFILE_CONTENTS`, `SYS.M_LOCK_WAITS_STATISTICS`, `SYS.M_OBJECT_LOCKS`, `SYS.M_RECORD_LOCKS` |
| `check_hana_threads` | `SYS.M_SERVICE_THREADS` |
| `check_hana_thread_activity` | `SYS.M_JOBEXECUTORS`, `SYS.M_SERVICE_THREADS` |
| `check_hana_connections` | `SYS.M_CONNECTIONS` |
| `check_hana_connection_history` | `SYS.M_CONNECTIONS`, `_SYS_STATISTICS.HOST_CONNECTION_STATISTICS` |
| `check_hana_long_running_statements` | `SYS.M_ACTIVE_STATEMENTS` |
| `check_hana_memory` | `SYS.M_HOST_RESOURCE_UTILIZATION` |
| `check_hana_memory_detail` | `SYS.M_SERVICE_COMPONENT_MEMORY` |
| `check_hana_memory_allocation_detail` | `SYS.M_ACTIVE_STATEMENTS`, `SYS.M_CS_TABLES`, `SYS.M_HEAP_MEMORY`, `_SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS` |
| `check_hana_garbage_collection` | `SYS.M_MVCC_OVERVIEW`, `SYS.M_TRANSACTIONS` |
| `check_hana_column_store_unloads` | `SYS.M_CS_TABLES`, `SYS.M_CS_UNLOADS` |
| `check_hana_row_store_size` | `SYS.M_RS_TABLES` |
| `check_hana_internal_events` | `_SYS_STATISTICS.STATISTICS_CURRENT_ALERTS` |
| `check_hana_trace_files` | none (host command only) |
| `check_hana_table_statistics` | `SYS.M_CS_TABLES` |
| `check_hana_table_partitions` | `SYS.M_CS_TABLES` |
| `get_hana_sizing_info` | `SYS.M_CS_TABLES` |
| `check_hana_replication_status` | `SYS.M_SERVICE_REPLICATION` |
| `check_hana_sql_plan_cache` | `SYS.M_SQL_PLAN_CACHE` |
| `check_hana_statement_history` | `SYS.M_SQL_PLAN_CACHE` |
| `check_hana_plan_stability` | `SYS.M_SQL_PLAN_CACHE` |
| `detect_new_sql_statements` | `SYS.M_EXPENSIVE_STATEMENTS`, `SYS.M_SQL_PLAN_CACHE` |
| `deep_sql_analysis` | `SYS.M_ACTIVE_STATEMENTS`, `SYS.M_EXPENSIVE_STATEMENTS`, `SYS.M_SQL_PLAN_CACHE` |
| `check_hana_expensive_statements` | `SYS.M_ACTIVE_STATEMENTS`, `SYS.M_EXPENSIVE_STATEMENTS` |
| `trace_transport_impact` | `SYS.M_BLOCKED_TRANSACTIONS` |
| `check_hana_workload_classes` | `SYS.WORKLOAD_CLASSES` |
| `check_hana_workload_management` | none (host command only) |
| `check_hana_workload_class_config` | `SYS.WORKLOAD_CLASSES`, `SYS.WORKLOAD_MAPPINGS` |
| `check_hana_workload_history` | `_SYS_STATISTICS.HOST_CONNECTION_STATISTICS`, `_SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS` |
| `check_hana_delta_merge` | `SYS.M_DELTA_MERGE_STATISTICS` |
| `check_hana_state_preamble` | `SYS.M_DATABASE`, `_SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS` |
| `check_hana_status` | none (host command only) |
| `check_hana_service_restart` | `SYS.M_SERVICES` |
| `check_hana_system_info` | `SYS.M_SYSTEM_OVERVIEW` |
| `check_hana_tenants` | `SYS.M_DATABASES` |

Every check also uses `SELECT ... FROM DUMMY` and `SYS.M_DATABASE` (the state preamble), which any user can read.

### 3.4 Optional, ABAP schema only
`trace_transport_impact` and the schema probe read four ABAP tables. Grant them as the ABAP schema owner, on the tenant, only if you use that check:

```sql
GRANT SELECT ON <ABAP_SCHEMA>.T000 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E070 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E071 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.SNAP TO <MONITOR_USER>;
```

### 3.5 What the user must not have
No `DATA ADMIN`, `DATABASE ADMIN`, `USER ADMIN`, `ROLE ADMIN`, `INIFILE ADMIN`, `BACKUP ADMIN`, `AUDIT ADMIN`, `SERVICE ADMIN`, `EXECUTE` on procedures, or any `INSERT`, `UPDATE`, `DELETE` or DDL right. The skill sends none of those, and a read-only user limits the damage of a wrong command.

### 3.6 Reading a permission failure
| Result | Meaning | Fix |
|---|---|---|
| SQL 258 `insufficient privilege` | The user lacks a grant for the view in the message | The statement from `monitoring-user-grants.md`, or check the `MONITORING` role |
| SQL 259 invalid table, SQL 260 invalid column | The view or column does not exist on this HANA release | `release-facts.md`. This is not a permission problem |
| SQL 10 `authentication failed`, 414 `user is locked` | The key's password is wrong or the user is locked or expired | The DBA resets the password and re-creates the key |
| `SQL_REFUSED` | The host is a replication secondary or the SQL port is closed | Use the primary host |

## 4. What the customer must provide
1. The IAM roles in section 1, attached to the Agent Space.
2. SSM-managed HANA hosts with the SSM Agent online.
3. The monitoring user, its grants and the `hdbuserstore` key on each HANA host (README, "Set up the HANA monitoring user").
4. A tag on the SAP instances that the elevated role's condition matches.
5. A note of the secret name in the connection map (optional; the key is enough to run checks).
