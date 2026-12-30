# SAP HANA DBA Diagnostics

> **Note:** This skill is sample code. It isn't intended for production use without additional review and testing. Validate it in a non-production environment first.

## Purpose

Read-only diagnosis of an SAP HANA database that runs on Amazon EC2, for AWS Ops Agent (formerly AWS DevOps Agent). The agent runs fixed, reviewed `hdbsql` statements and a few OS checks on the HANA host through AWS Systems Manager Run Command. The operator approves every call in the chat. The skill never changes HANA, the operating system, the cluster or any AWS resource: when a fix is needed it describes the fix and names the owner.

The skill answers verdict first, with the numbers, the host and the UTC time behind each statement, and it separates confirmed facts from inferences.

## Key Capabilities

| Area | What it covers |
|---|---|
| State and restart | Is HANA up, when did it start, gaps in the statistics history, why a host stopped or restarted |
| Memory and out-of-memory | Used against limit, components, allocators, garbage collection, unloads, trace files, table and schema size |
| Locks and sessions | Blocked transactions, lock chains, record locks, threads, connections |
| SQL and workload | Plan cache, expensive and long-running statements, new or regressed SQL, workload classes and trends |
| Backup and capacity | Backup catalog, disk and log volume, savepoints, I/O, licence, HANA alerts |
| Configuration and audit | Parameter drift and history, `.ini` checksums, DDL changes, audit state, who changed what |
| Replication state | Whether system replication is in sync right now (not failover readiness) |

55 checks in 7 chapters, each defined once in `references/check-*.md`.

## How it works

1. **Connection map.** The agent looks in memory for `understanding-agent-space-sap-<sid>-hana-connection-map` and uses its values (hosts, SID, instance number, hdbuserstore key name). It does not ask for what the map holds. If the map is missing it offers discovery, a CSV template or typed fields, and saves the confirmed map. The map holds names only: never a password.
2. **State first.** A short preamble reads the start time, uptime and gaps in the statistics history before any health claim.
3. **Bundles.** Related checks are sent as one script, so one triage step needs one approval.
4. **Approval.** The agent shows the exact script, what it reads and that it changes nothing, then waits. It reads the result with `get_command_invocation`, checks for truncation and reports.

The HANA credential is an hdbuserstore key that already exists on the HANA host for the HANA OS user. No password passes through the agent, SSM or CloudTrail. Two alternatives (a Secrets Manager secret fetched on the host, or a customer script) are described in `references/credentials.md`.

## Prerequisites

### In the Agent Space
- Directed actions enabled, and an elevated role registered for the account (section "IAM" below). Host-side checks are a directed action: the operator approves each `ssm send_command`, and they are not available in autonomous investigations. Without them the agent gives the script for a human to run and says the check was not run.
- Skill agent type: **Chat tasks** (`CHAT`). Use On-demand while testing.

### On the SAP hosts
- SSM Agent online (`PingStatus` `Online`) and an instance profile that allows it.
- A HANA monitoring user and an hdbuserstore key on the HANA host (section "Set up the HANA monitoring user", done once by the DBA).
- `python` is needed on the primary only for `systemReplicationStatus.py` (part of the HANA installation).

### IAM
Every permission the skill needs, with the reason for each (AWS, host and HANA user), is listed in `references/permissions.md`.

Both policies are the customer's to grant. The skill grants nothing.

**Agent Space role (read-only, no approval).** The default AIDevOpsAgentAccessPolicy already covers most of this. Trim it to what you want the agent to read. If a call is denied the agent names the action and carries on.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DiscoveryAndCommandStatus",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances", "ec2:DescribeTags", "ec2:DescribeRouteTables",
        "ssm:DescribeInstanceInformation", "ssm:GetCommandInvocation", "ssm:ListCommandInvocations", "ssm:ListCommands",
        "ssm:DescribeAssociation", "ssm:ListAssociations", "ssm:DescribeAssociationExecutions", "ssm:DescribeAssociationExecutionTargets",
        "ssm:DescribeMaintenanceWindows", "ssm:DescribeInstancePatchStates",
        "ssm-sap:ListApplications", "ssm-sap:GetApplication", "ssm-sap:ListComponents", "ssm-sap:ListDatabases",
        "events:ListRules", "events:ListTargetsByRule", "scheduler:ListSchedules",
        "cloudwatch:GetMetricStatistics", "tag:GetResources"
      ],
      "Resource": "*"
    },
    {
      "Sid": "SecretNamesOnly",
      "Effect": "Allow",
      "Action": ["secretsmanager:ListSecrets", "secretsmanager:DescribeSecret"],
      "Resource": "*"
    }
  ]
}
```

The agent role does not need `secretsmanager:GetSecretValue`, and the skill never reads a secret value.

**Elevated role (directed actions, approval per call).** `AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Scope the role to the SAP instances by tag, give it no other write permission, and rely on the approval card to review the exact script. For stronger control, expose the fixed statements through a custom SSM document or an MCP server whose tools are classified read-only and deny `AWS-RunShellScript`.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SendToTaggedSapInstances",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": "arn:aws:ec2:*:*:instance/*",
      "Condition": {"StringEquals": {"ssm:resourceTag/<SAP_TAG_KEY>": "<SAP_TAG_VALUE>"}}
    },
    {
      "Sid": "RunShellScriptDocument",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": "arn:aws:ssm:*:*:document/AWS-RunShellScript"
    },
    {
      "Sid": "ReadResults",
      "Effect": "Allow",
      "Action": ["ssm:GetCommandInvocation", "ssm:ListCommandInvocations"],
      "Resource": "*"
    }
  ]
}
```

The trust policy of the elevated role must allow `sts:AssumeRole`, `sts:SetSourceIdentity` and `sts:TagSession` for the Ops Agent service principal with the confused-deputy conditions from the [Ops Agent security documentation](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html).

### Set up the HANA monitoring user (DBA, once)
The same statements, indexed by object, are in `references/monitoring-user-grants.md`. The agent uses that file to tell the DBA exactly which grant is missing.

The agent never creates users or grants. A DBA does this once, on the system database and on the tenant. The grant list below is derived from the SQL of the 55 checks: read-only `SELECT` on the monitoring views the checks use, plus the built-in `MONITORING`, `CATALOG READ` and `AUDIT READ` privileges. It does not include `AUDIT OPERATOR` (a write privilege) and gives no access to ABAP business data.

```sql
-- 1. Create the user. Choose a strong password. In hdbsql, use DOUBLE quotes around the password in CREATE USER.
CREATE USER <MONITOR_USER> PASSWORD "<CHANGE_ME>" NO FORCE_FIRST_PASSWORD_CHANGE;
ALTER USER <MONITOR_USER> DISABLE PASSWORD LIFETIME;

-- 2. Read-only roles and privileges
GRANT MONITORING TO <MONITOR_USER>;
GRANT CATALOG READ TO <MONITOR_USER>;
GRANT AUDIT READ TO <MONITOR_USER>;

-- 3. Views the checks read
GRANT SELECT ON SYS.AUDIT_LOG TO <MONITOR_USER>;
GRANT SELECT ON SYS.AUDIT_POLICIES TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_ACTIVE_STATEMENTS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_BACKUP_CATALOG TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_BLOCKED_TRANSACTIONS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_CONNECTIONS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_CS_TABLES TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_CS_UNLOADS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_DATABASE TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_DATABASES TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_DELTA_MERGE_STATISTICS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_DISKS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_EXPENSIVE_STATEMENTS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_HEAP_MEMORY TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_HOST_RESOURCE_UTILIZATION TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_INIFILE_CONTENTS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_INIFILE_CONTENT_HISTORY TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_JOBEXECUTORS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_LICENSE TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_LOCK_WAITS_STATISTICS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_LOG_BUFFERS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_LOG_SEGMENTS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_MONITOR_COLUMNS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_MVCC_OVERVIEW TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_OBJECT_LOCKS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_RECORD_LOCKS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_RS_TABLES TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SAVEPOINTS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SERVICES TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SERVICE_COMPONENT_MEMORY TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SERVICE_REPLICATION TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SERVICE_THREADS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SQL_PLAN_CACHE TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_SYSTEM_OVERVIEW TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_TRANSACTIONS TO <MONITOR_USER>;
GRANT SELECT ON SYS.M_VOLUME_IO_TOTAL_STATISTICS TO <MONITOR_USER>;
GRANT SELECT ON SYS.PROCEDURES TO <MONITOR_USER>;
GRANT SELECT ON SYS.TABLES TO <MONITOR_USER>;
GRANT SELECT ON SYS.VIEWS TO <MONITOR_USER>;
GRANT SELECT ON SYS.WORKLOAD_CLASSES TO <MONITOR_USER>;
GRANT SELECT ON SYS.WORKLOAD_MAPPINGS TO <MONITOR_USER>;
GRANT SELECT ON _SYS_STATISTICS.HOST_CONNECTION_STATISTICS TO <MONITOR_USER>;
GRANT SELECT ON _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS TO <MONITOR_USER>;
GRANT SELECT ON _SYS_STATISTICS.STATISTICS_ALERTS_BASE TO <MONITOR_USER>;
GRANT SELECT ON _SYS_STATISTICS.STATISTICS_ALERT_INFORMATION TO <MONITOR_USER>;
GRANT SELECT ON _SYS_STATISTICS.STATISTICS_CURRENT_ALERTS TO <MONITOR_USER>;
```

Optional, only if you use `trace_transport_impact` and the schema probe (tenant, run as the ABAP schema owner, not as `SYSTEM`; replace `<ABAP_SCHEMA>`):

```sql
GRANT SELECT ON <ABAP_SCHEMA>.T000 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E070 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E071 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.SNAP TO <MONITOR_USER>;
```

Register the key on the HANA host as `<sid>adm`, in interactive mode so the password is typed at a prompt and never reaches a command line or shell history (SAP KB 2773109). For a multi-tenant system add `@<TENANT>`:

```
hdbuserstore -i SET <USERSTORE_KEY> <hana_host>:3<instance number>15 <MONITOR_USER>
```

Verify as the monitoring user: `hdbsql -U <USERSTORE_KEY> "SELECT * FROM SYS.M_DATABASE"` and one `SELECT` from each group above. SQL 258 (insufficient privilege) means a grant did not land: the most common causes are running the script on the system database only, or running the ABAP grants as `SYSTEM`. The agent reports 258 once, names the missing grant and stops; it never retries, because repeated failures lock the user.

### First run and several SAP systems
The agent keeps one connection map per SAP system in its memory. On a new Agent Space the memory is empty, so the first question about a system starts with a short set-up:
1. Download the [CSV template](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-support-hana-dba/assets/sap-connection-map-template.csv) and fill in one row per SAP system (SIDs, HANA instance number, host instance IDs, `hdbuserstore` key, secret name). Names and IDs only: no passwords.
2. Attach the CSV to the chat, or paste its rows. The agent checks every row, shows one summary table and asks once for your go-ahead.
3. It saves one memory per system. Later questions use the right system's memory, and the agent asks which system you mean if you don't say.

If you prefer, the agent can discover the values itself from AWS Systems Manager for SAP and a filtered `hdbuserstore` listing, and you confirm them.

## Limitations

- Host-side checks need directed actions and an approval for every script. They cannot run in autonomous investigations.
- Column names differ between HANA releases, and scale-out and multi-tenant layouts differ again. `references/release-facts.md` lists known column differences and fallbacks. Confirm a column before you rely on it.
- An empty result is not proof that nothing is wrong. An idle system, a disabled trace or a missing grant can also return no rows.
- Thresholds are conservative defaults, not SAP rules. Use the customer's own limits.
- Replication state is read; failover readiness, takeover and cluster actions are not assessed.
- The expensive statement trace is off by default; with it off `check_hana_expensive_statements` returns nothing.
- Application-server work processes, ABAP dumps, the system log and ST03 workload are not readable from HANA. Use the SAP Basis skill.
- The cluster snapshot uses `crmsh` (SUSE) and has a `pcs` (Red Hat) branch. Check the output matches your cluster stack.
- Each approved command is a separate one-shot SSM call; the chat approval card offers Approve and Deny only.

## Agent Types

- **Chat tasks** (`CHAT`): diagnose a slow or stopped HANA system, answer health and backup questions, read replication state. Host-side checks need directed actions.

## Uploading to AWS Ops Agent

**Option A: Import from GitHub.** With a GitHub connection configured in the Agent Space, go to Settings, Add Skill, Import from repository, and point to the `skills/aws-support-hana-dba` directory.

**Option B: Upload a zip.** Build it so that `SKILL.md` sits at the root of the archive and leave out `README.md`, `CHANGELOG.md`, `.skilleval.yaml` and `evals/`:

```bash
cd skills/aws-support-hana-dba && zip -r ../aws-support-hana-dba.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

In the Ops Agent web app open Skills, Add skill, Upload skill, drag in the zip, select **Chat tasks**, and upload. Do not upload with `devops-agent skills upload-skill`: it creates a new asset on every run instead of a new version.

**Option C: Asset API.** Manage the skill with the Ops Agent Asset API and assign it to `CHAT`.

## How to use this skill

### Chat

- "HANA looks slow on instance i-0123456789abcdef0. What should we check first?"
- "Is HANA memory critical? We think it is running out."
- "There is a blocked session. Who holds the lock and what is it running?" (The skill will not kill it; it names the holder and the owner.)
- "Are we backed up? When was the last full data backup?"
- "Did HANA restart last night, and why?"
- "Who changed a HANA parameter in the last 72 hours?"
- "Is system replication in sync right now?"

### Investigation

This skill is for Chat tasks. Its host-side checks are directed actions that need an operator's approval for every script, so they do not run in autonomous investigations. In an investigation the agent can still use its AWS reads, and the skill's findings catalog and answer layout apply to what it reports.

## Related

- `aws-support-basis-admin`: work processes, dumps, system log, jobs, interfaces and transports on the application servers
- Takeover, cluster actions and failover readiness are outside this skill.
- [AWS Systems Manager Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html)
- [AWS Systems Manager for SAP](https://docs.aws.amazon.com/ssm-sap/latest/userguide/what-is-ssm-for-sap.html)
- [SAP HANA administration guide](https://help.sap.com/docs/SAP_HANA_PLATFORM)
