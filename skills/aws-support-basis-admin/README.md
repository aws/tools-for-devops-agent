# SAP Basis Diagnostics

> **Note:** This skill is sample code. It isn't intended for production use without additional review and testing. Validate it in a non-production environment first.

## Purpose

Read-only diagnosis of an SAP NetWeaver ABAP system (including S/4HANA) that runs on Amazon EC2, for AWS Ops Agent (formerly AWS DevOps Agent). The agent runs fixed, reviewed `sapcontrol` and `hdbsql` commands on the SAP and HANA hosts through AWS Systems Manager Run Command. The operator approves every call in the chat. The skill never changes SAP, HANA, the operating system, the cluster or any AWS resource: when a fix is needed it describes the fix and names the owner.

The skill answers verdict first, with the numbers, the instance and host, and the UTC time behind each statement, and it separates confirmed facts from inferences.

## Key Capabilities

| Area | What it covers |
|---|---|
| Instances and state | Is SAP up, per instance; process lists, instance list, when each process started, host boot history |
| Work processes and queues | Per-instance work-process table, long-running requests, dispatcher queues and high-water marks, ICM, gateway, Web Dispatcher |
| Log, alerts, parameters | System log (filtered), dating an outage, CCMS alert tree, memory and paging counters, runtime and profile parameters |
| Locks and updates | Enqueue lock table, locks on one table, pending and failed update records |
| Jobs and spool | Jobs by status, aborted, running too long, waiting; spool; batch input; workflow |
| Interfaces | RFC destinations (names and types only), tRFC and qRFC errors, IDoc and ALE errors and backlog |
| Transports and upgrades | Modifiable, released and named requests, the import queue and logs; SUM and DMO progress |
| Outages | Which layer is down, the stop and start sequence in the system log, developer traces, host and AWS evidence |

32 checks plus the state preamble, the all-hosts first look and the outage window, in 7 chapters under `references/check-*.md`.

## How it works

1. **Connection maps.** The agent looks in memory for `understanding-agent-space-sap-<sid>-basis-connection-map` and `understanding-agent-space-sap-<sid>-hana-connection-map` and uses their values (instances, hosts, ABAP schema, hdbuserstore key name). It does not ask for what the maps hold. If a map is missing it offers discovery (one `GetSystemInstanceList` call returns the topology), a CSV template or typed fields, and saves the confirmed map. The maps hold names only, never a password.
2. **State first.** A preamble reads each instance's process list, start times and the host boot history before any health claim.
3. **Bundles.** Related checks are sent as one script, so one triage step needs one approval. One approval can name every application host.
4. **Approval.** The agent shows the exact script, what it reads and that it changes nothing, then waits. It reads the result with `get_command_invocation`, checks for truncation and reports.

`sapcontrol` runs as the SAP admin user on the host and needs no password. ABAP-table SQL uses an hdbuserstore key that already exists on the HANA host: no password passes through the agent, SSM or CloudTrail. Two alternatives (a Secrets Manager secret fetched on the host, or a customer script) are described in `references/credentials.md`.

## Prerequisites

### In the Agent Space
- Directed actions enabled, and an elevated role registered for the account (section "IAM"). Host-side checks are a directed action: the operator approves each `ssm send_command`, and they are not available in autonomous investigations. Without them the agent gives the script for a human to run and says the check was not run.
- Skill agent type: **Chat tasks** (`CHAT`). Use On-demand while testing.

### On the SAP and HANA hosts
- SSM Agent online (`PingStatus` `Online`) on every host the skill should reach, with an instance profile that allows it.
- `su - <sid>adm` must work from SSM (root). If the customer's hosts block it, `sapcontrol` cannot run.
- For the ABAP-table checks, a read-only database user and an hdbuserstore key on both HANA hosts (section "Set up the read-only database user", done once by the DBA).

### IAM
Every permission the skill needs, with the reason for each (AWS, host and database user), is listed in `references/permissions.md`.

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

**Elevated role (directed actions, approval per call).** `AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Scope the role to the SAP instances by tag, give it no other write permission, and rely on the approval card to review the exact script. For stronger control, expose the fixed commands through a custom SSM document or an MCP server whose tools are classified read-only and deny `AWS-RunShellScript`.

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

### Set up the read-only database user (DBA, once)
The same statements, indexed by object, and the view for the RFC destination list are in `references/monitoring-user-grants.md`. The agent uses that file to tell the DBA exactly which grant is missing.

The `sapcontrol` checks need none of this. The ABAP-table checks (jobs, spool, updates, batch input, workflow, RFC, IDoc, ALE, transports) need a user that can read only what they read. The agent never creates users, grants privileges or sets passwords. A DBA runs this once, on the tenant database that holds the ABAP schema, connected as the schema owner (not as `SYSTEM`, which has no grant rights on another user's schema). Grant on single tables, not the whole schema: a schema-wide grant would also expose business data the checks never read.

```sql
-- 1. The user. Follow the customer's password policy; do not put the password in a shared log. In hdbsql use DOUBLE quotes around it.
CREATE USER <MONITOR_USER> PASSWORD "<set interactively>" NO FORCE_FIRST_PASSWORD_CHANGE;

-- 2. Catalog and monitoring views (schema probe, record locks, schema sizes). Run as a user that may grant system privileges.
GRANT CATALOG READ TO <MONITOR_USER>;
GRANT MONITORING TO <MONITOR_USER>;

-- 3. Read access to exactly the ABAP tables the checks read
GRANT SELECT ON <ABAP_SCHEMA>.T000 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.DD07T TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.TEDS2 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.TBTCO TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.TSP01 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.VBHDR TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.APQI TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.SWWWIHEAD TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.ARFCSSTATE TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.TRFCQOUT TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.TRFCQIN TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.EDIDC TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E070 TO <MONITOR_USER>;
GRANT SELECT ON <ABAP_SCHEMA>.E07T TO <MONITOR_USER>;
```

`DD07T` and `TEDS2` decode the job, transport and IDoc status codes. If they are not granted, those decode sections fail with SQL 258, every other section still runs, and the skill reports the status letters as documented, not as confirmed on the system. Grant `DD07T`, `TEDS2` and `E07T` and rerun `check_background_jobs`, `check_sap_idoc_errors` and `check_transport_status` part 1 to see the system's own meanings.

**Never grant** `RFCDES` itself (its options column can hold host names and logon users; if the customer wants `check_rfc_connections`, create a view with only `RFCDEST` and `RFCTYPE` and grant the view), `USR02`, `USH02` or any other user master, secure store or credential table, or any privilege that writes (`INSERT`, `UPDATE`, `DELETE`, `CREATE ANY`, `DATA ADMIN`, `MONITORING ADMIN`). Do not use `SYSTEM` or the schema owner as the monitoring user. If one user is shared with the HANA DBA skill, review any broader grants it carries.

Register the key on both HANA hosts as `<hana_sid>adm`, in interactive mode so the password is typed at a prompt and never reaches a command line or shell history (SAP KB 2773109). The key must exist on both hosts because the primary can change. For a multi-tenant system add `@<TENANT>`:

```
hdbuserstore -i SET <USERSTORE_KEY> <hana_host>:3<HANA_NR>15 <MONITOR_USER>
```

Review what the user can do: `SELECT PRIVILEGE, OBJECT_TYPE, SCHEMA_NAME, OBJECT_NAME FROM SYS.GRANTED_PRIVILEGES WHERE GRANTEE = '<MONITOR_USER>' ORDER BY SCHEMA_NAME, OBJECT_NAME`. It should list only the grants above. SQL 258 in a check means a grant is missing: the agent names it once and stops, and never retries.

### First run and several SAP systems
The agent keeps one connection map per SAP system in its memory. On a new Agent Space the memory is empty, so the first question about a system starts with a short set-up:
1. Download the [CSV template](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-support-basis-admin/assets/sap-connection-map-template.csv) and fill in one row per SAP instance (SID, role, instance number, host, instance ID, HANA SID, ABAP schema). Names and IDs only: no passwords.
2. Attach the CSV to the chat, or paste its rows. The agent groups rows by SID, checks every row, shows one summary table and asks once for your go-ahead.
3. It saves one memory per system. Later questions use the right system's memory, and the agent asks which system you mean if you don't say.

If you prefer, the agent can discover the values itself from AWS Systems Manager for SAP and a filtered `hdbuserstore` listing, and you confirm them.

## Limitations

- Host-side checks need directed actions and an approval for every script. They cannot run in autonomous investigations.
- Kernel releases, operating systems and databases differ. Command output and column names can vary, so confirm a result looks right for your system.
- An empty result is not proof that nothing is wrong. An idle system or a missing grant can also return no rows.
- Job, IDoc and transport status meanings are unconfirmed on the system until the dictionary grants above are applied.
- Thresholds are conservative defaults, not SAP rules. Use the customer's own limits.
- `sapcontrol` answers about one instance. ST03N workload statistics, ST02 buffer hit ratios, SM59 connection tests and ABAP dump text are not readable here: ask for a GUI export.
- Protected `sapcontrol` functions work only locally as the SAP admin user; calls to another host with `-host` are not used.
- `rdisp/max_wprun_time` and `ztta/roll_area` may not be readable with `ParameterValue` when no profile sets them.
- The CCMS alert tree can show stale RED entries: compare the alert time with now before you call one current.
- Each approved command is a separate one-shot SSM call; the chat approval card offers Approve and Deny only.
- The cluster snapshot has a `crmsh` (SUSE) and a `pcs` (Red Hat) branch. Check the output matches your cluster stack.

## Agent Types

- **Chat tasks** (`CHAT`): diagnose a stopped or slow SAP system, stuck updates, jobs, interfaces and transports. Host-side checks need directed actions.

## Uploading to AWS Ops Agent

**Option A: Import from GitHub.** With a GitHub connection configured in the Agent Space, go to Settings, Add Skill, Import from repository, and point to the `skills/aws-support-basis-admin` directory.

**Option B: Upload a zip.** Build it so that `SKILL.md` sits at the root of the archive and leave out `README.md`, `CHANGELOG.md`, `.skilleval.yaml` and `evals/`:

```bash
cd skills/aws-support-basis-admin && zip -r ../aws-support-basis-admin.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

In the Ops Agent web app open Skills, Add skill, Upload skill, drag in the zip, select **Chat tasks**, and upload. Do not upload with `devops-agent skills upload-skill`: it creates a new asset on every run instead of a new version.

**Option C: Asset API.** Manage the skill with the Ops Agent Asset API and assign it to `CHAT`.

## How to use this skill

### Chat

- "Is SAP up? Check every instance."
- "Users cannot log on to SAP. What should we check first?"
- "SAP is slow. Which work processes are busy and are any queues full?"
- "Documents are not being saved." / "A user cannot change a document."
- "Which background jobs were canceled last night?"
- "IDocs are stuck. What is the oldest error and which destination?"
- "Are there open customer transports older than a month?"
- "Why did SAP stop on Friday night, and was it down the whole time between 21:00 and 03:00?" (The skill dates the outage from each instance's system log and will not start the system.)

### Investigation

This skill is for Chat tasks. Its host-side checks are directed actions that need an operator's approval for every script, so they do not run in autonomous investigations. In an investigation the agent can still use its AWS reads, and the skill's findings catalog and answer layout apply to what it reports.

## Related

- `aws-support-hana-dba`: HANA memory, SQL, backups and replication state
- Takeover, cluster actions and failover readiness are outside this skill.
- [AWS Systems Manager Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html)
- [AWS Systems Manager for SAP](https://docs.aws.amazon.com/ssm-sap/latest/userguide/what-is-ssm-for-sap.html)
- [sapcontrol web service reference](https://help.sap.com/docs/SAP_NETWEAVER_AS_ABAP_752)
