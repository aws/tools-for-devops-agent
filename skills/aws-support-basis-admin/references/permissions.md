# Permissions required

Everything the skill needs, in one place. The customer grants all of it. The skill grants nothing, creates no user and never reads a secret value.

Three layers must be in place before the checks work: AWS IAM, the SAP hosts, and (for ABAP-table checks) the database user.

## 1. AWS IAM

### 1.1 Agent Space role (read-only, no approval needed)
The default `AIDevOpsAgentAccessPolicy` already covers most of this.

| Action | Used for |
|---|---|
| `ec2:DescribeInstances`, `ec2:DescribeTags` | Find the SAP hosts and check that they run |
| `ec2:DescribeRouteTables` | Network evidence when a host is unreachable |
| `ssm:DescribeInstanceInformation` | Check that Systems Manager reaches each host (`PingStatus` `Online`) |
| `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations`, `ssm:ListCommands` | Read the result of an approved script |
| `ssm:DescribeAssociation`, `ssm:ListAssociations`, `ssm:DescribeAssociationExecutions`, `ssm:DescribeAssociationExecutionTargets`, `ssm:DescribeMaintenanceWindows`, `ssm:DescribeInstancePatchStates` | Outage investigation: scheduled patching or maintenance that stopped a host |
| `ssm-sap:ListApplications`, `ssm-sap:GetApplication`, `ssm-sap:ListComponents`, `ssm-sap:ListDatabases` | Discover SIDs, instances and hosts for the connection map |
| `events:ListRules`, `events:ListTargetsByRule`, `scheduler:ListSchedules` | Outage investigation: scheduled stops |
| `cloudwatch:GetMetricStatistics`, `tag:GetResources` | Host metrics around an incident, tag lookup |
| `secretsmanager:ListSecrets`, `secretsmanager:DescribeSecret` | Names only, to record the secret name in the connection map |

No `secretsmanager:GetSecretValue` is needed. If a call is denied the agent names the action and carries on. The JSON policy is in the README.

### 1.2 Elevated role (directed actions, one approval per script)
| Action | Scope | Used for |
|---|---|---|
| `ssm:SendCommand` | The SAP instances (by tag) and the document `AWS-RunShellScript` | Run the approved read-only script on a host |
| `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations` | `*` | Read the output |

`AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Limit the role to the SAP instances by tag, give it no other write permission, and rely on the approval card to review each script. The trust policy must allow `sts:AssumeRole`, `sts:SetSourceIdentity` and `sts:TagSession` for the Ops Agent service principal with the confused-deputy conditions from the Ops Agent security documentation.

### 1.3 Instance profile of each SAP host
The SSM Agent must run and the instance profile must let it register with Systems Manager (the managed policy `AmazonSSMManagedInstanceCore` or equivalent). No Secrets Manager access is needed: the database credential is an `hdbuserstore` key already on the HANA host.

## 2. Operating system on the SAP hosts
Run Command executes as `root`. The skill switches to the SAP OS user with `su - <sid>adm -c "..."`. All commands are read-only.

| What | Needed for |
|---|---|
| `su` to `<sid>adm` allowed from root | Every `sapcontrol` call. If the customer's hosts block it, `sapcontrol` cannot run |
| `sapcontrol` and `disp+work -V` from the SAP kernel | Instance state, work processes, queues, ICM, gateway, system log, alert tree, kernel patch level |
| Read `/usr/sap/<SID>/SYS/profile` (`DEFAULT.PFL`) and `/usr/sap/sapservices` | Database host and schema discovery, instance list |
| Read the instance `work` directory under `/usr/sap/<SID>/<instance>/work` | Start and stop evidence |
| Read `/usr/sap/trans` and `/usr/sap/<SID>/SUM` (list and read logs) | Transport and upgrade (SUM, DMO) progress |
| Read `/var/log/messages*` and `last -x` | Outage investigation |
| `hdbsql` and the HANA OS user's `hdbuserstore` on the HANA hosts | ABAP-table checks (HANA host, not the application host) |
| `hdbnsutil -sr_state` on a HANA host | Find the primary when SQL is refused |
| Cluster tools: `crm_mon`, `corosync-quorumtool`, `corosync-cfgtool`, `SAPHanaSR-showAttr`, `stonith_admin --list-registered` / `--history` (SUSE) or `pcs` (Red Hat) | Cluster snapshot. The exact list is in `cluster-read-only.md`. A missing tool prints a "not found" line and the check continues |

The skill never sends a start, stop, send-signal, takeover or any command that writes. See `safety-and-validation.md`.

## 3. Database user (ABAP-table checks only)
The full statements are in `monitoring-user-grants.md`.

### 3.1 What it is
- One read-only database user on the tenant database that holds the ABAP schema, reached only through an `hdbuserstore` key on each HANA host. No password passes through the agent, Run Command or CloudTrail.
- It is not the SAP application's own database user and has no rights beyond the grants below.

### 3.2 Roles and system privileges
| Grant | Why |
|---|---|
| System privilege `CATALOG READ` | Schema probe, `SYS.SCHEMAS`, `SYS.TABLE_COLUMNS`, `SYS.VIEW_COLUMNS`, schema sizes |
| Role `MONITORING` | `SYS.M_OBJECT_LOCKS`, `SYS.M_RECORD_LOCKS`, `SYS.M_TABLE_PERSISTENCE_STATISTICS`, `SYS.M_DATABASES` |

### 3.3 ABAP tables each check reads
`SELECT` on exactly these tables, in the ABAP schema. The list is derived from the SQL in `references/check-*.md`.

| Check | Tables and views |
|---|---|
| `check_sap_state_preamble` | none (`sapcontrol` or host command only) |
| `check_sap_first_look_all_hosts` | none (`sapcontrol` or host command only) |
| `check_sap_processes` | none (`sapcontrol` or host command only) |
| `get_sap_system_instances` | none (`sapcontrol` or host command only) |
| `check_sap_dispatcher_queue` | none (`sapcontrol` or host command only) |
| `check_sap_icm_status` | none (`sapcontrol` or host command only) |
| `check_sap_gateway_status` | none (`sapcontrol` or host command only) |
| `check_sap_web_dispatcher` | none (`sapcontrol` or host command only) |
| `check_background_jobs` | `<ABAP_SCHEMA>.DD07T`, `<ABAP_SCHEMA>.TBTCO` |
| `check_spool_requests` | `<ABAP_SCHEMA>.TSP01` |
| `check_sap_update_records` | `<ABAP_SCHEMA>.VBHDR` |
| `check_sap_batch_input_status` | `<ABAP_SCHEMA>.APQI` |
| `check_sap_workflow_errors` | `<ABAP_SCHEMA>.SWWWIHEAD` |
| `abap_probe` | `<ABAP_SCHEMA>.T000`, `SYS.SCHEMAS`, `SYS.TABLE_COLUMNS` |
| `check_sap_database_consistency` | `SYS.M_TABLE_PERSISTENCE_STATISTICS` |
| `abap_first_look` | `<ABAP_SCHEMA>.ARFCSSTATE`, `<ABAP_SCHEMA>.EDIDC`, `<ABAP_SCHEMA>.SWWWIHEAD`, `<ABAP_SCHEMA>.TBTCO`, `<ABAP_SCHEMA>.TSP01`, `<ABAP_SCHEMA>.VBHDR` |
| `check_sap_table_locks_detail` | `SYS.M_OBJECT_LOCKS`, `SYS.M_RECORD_LOCKS` |
| `check_rfc_connections` | `<ABAP_SCHEMA>.RFCDES` |
| `check_sap_rfc_errors` | `<ABAP_SCHEMA>.ARFCSSTATE`, `<ABAP_SCHEMA>.TRFCQIN`, `<ABAP_SCHEMA>.TRFCQOUT` |
| `check_sap_idoc_errors` | `<ABAP_SCHEMA>.EDIDC`, `<ABAP_SCHEMA>.TEDS2` |
| `check_sap_ale_distribution` | `<ABAP_SCHEMA>.EDIDC` |
| `check_sap_system_log` | none (`sapcontrol` or host command only) |
| `check_sap_outage_window` | none (`sapcontrol` or host command only) |
| `check_sap_buffer_statistics` | none (`sapcontrol` or host command only) |
| `check_sap_profile_parameters` | none (`sapcontrol` or host command only) |
| `check_sum_status` | none (`sapcontrol` or host command only) |
| `check_dmo_progress` | none (`sapcontrol` or host command only) |
| `check_transport_status` | `<ABAP_SCHEMA>.DD07T`, `<ABAP_SCHEMA>.E070`, `<ABAP_SCHEMA>.E07T` |

The destination list uses the `OPSAGENT_RFCDEST` view in `monitoring-user-grants.md` section 3 instead of the `RFCDES` table.

### 3.4 What the user must not have
`RFCDES` itself, `USR02`, `USH02` and any user master, secure store or credential table, and every privilege that writes (`INSERT`, `UPDATE`, `DELETE`, DDL, `DATA ADMIN`, `USER ADMIN`).

### 3.5 Reading a permission failure
| Result | Meaning | Fix |
|---|---|---|
| SQL 258 `insufficient privilege` | The user lacks a grant for the table or view the failed check reads | The statement from the index in `monitoring-user-grants.md` |
| SQL 259 invalid table, SQL 260 invalid column | The table or column does not exist on this release or schema | `release-facts.md`. This is not a permission problem |
| Authentication error, user locked | The key's password is wrong, or the user is locked or expired | The DBA resets the password and re-creates the key |
| `SQL_REFUSED` | The host is a replication secondary or the SQL port is closed | Use the other HANA host |

## 4. What the customer must provide
1. The IAM roles in section 1, attached to the Agent Space.
2. SSM-managed SAP and HANA hosts with the SSM Agent online.
3. `su - <sid>adm` working from Run Command.
4. For ABAP-table checks: the database user, its grants (`monitoring-user-grants.md`) and the `hdbuserstore` key on both HANA hosts.
5. A tag on the SAP instances that the elevated role's condition matches.
