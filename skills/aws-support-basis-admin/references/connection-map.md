# Onboarding: the SAP system connection map (Step 0)

Purpose: before the first command, the agent must know which AWS account, SAP system, instances, hosts, SAP admin user, ABAP schema and database it is working with. The map is kept as one agent memory per SAP system. It holds **names, numbers and ids only, never passwords, never secret values, never the content of a profile or a user list**.

Two maps work together. This one (`understanding-agent-space-sap-<sid>-basis-connection-map`) describes the SAP application side. The HANA map (`understanding-agent-space-sap-<hana-sid>-hana-connection-map`, from `aws-support-hana-dba`) holds the userstore key, the monitoring user and the HANA hosts. The ABAP-table checks need the HANA map's key; the `sapcontrol` checks need only this map.

## 1. Fields in the map
| Field | Example (placeholder) | How to get it |
|---|---|---|
| account_id | `123456789012` | Agent Space association |
| region | `us-east-1` | Instance location |
| sap_system_name | free text, for example `SAP S/4 dev` | Ask the user |
| sap_sid | `ABC` | `ls /usr/sap` on an application host, or `SAPSYSTEMNAME` in `DEFAULT.PFL` |
| os_user | `abcadm` | `<sap_sid in lower case>adm` |
| instances (one line each) | role `ASCS`, name `ASCS10`, number `10`, host `<host>`, instance id `i-0123456789abcdef0` | `GetSystemInstanceList` (hosts, numbers, features) plus EC2 describe for the instance ids (section 2) |
| hana_sid, hana_instance_no, hana_db_name | `HDB`, `00`, `HDB` | `dbs/hdb/dbname` and `SAPDBHOST` in `DEFAULT.PFL`, or the HANA map |
| abap_schema | `SAPHANADB` | `dbs/hdb/schema` in `DEFAULT.PFL`, or `SYS.SCHEMAS` (section 3) |
| default_client | `100` | `T000` through `abap_probe` |
| cluster | free text: none, Pacemaker with ENSA2, and so on | Ask, or read `crm_mon -1` once |
| time_zone | the SAP system time zone, for example `UTC` | Ask the user; ABAP dates use it |
| environment | prod, test, dev | Ask |
| owner / contact | team name | Ask |
Instance roles come from the `features` column of `GetSystemInstanceList`: `MESSAGESERVER|ENQUE` is the ASCS, `ENQREP` the ERS, `ABAP|GATEWAY|ICMAN|IGS` an application server. Roles of cluster hosts can swap after a failover; the map records where each instance ran when it was written. The EC2 role tags are install-time labels: a host tagged ERS can run the active central-services instance, so read the process list, not the tag. The same holds for the HANA hosts: the map's "primary" is a label from the day it was written, and the live role is whichever host reports `mode: primary`.

## 2. What can be discovered, and how
Read-only AWS calls (no approval; names and ids only):
- `ssm-sap list_applications`, `get_application`, `list_components`, `get_component`, `list_databases`: registered SAP applications, components, SIDs, instance numbers and hosts, when the customer registered the system. A `REGISTRATION_FAILED` entry is a finding, not a mapping.
- `ec2 describe_instances` filtered by the `Name` tag, then `ssm describe_instance_information` for `PingStatus`. Launch Wizard names look like `LaunchWizard-<APP>:<ROLE>:<host>`. An instance that is not `Online` cannot be reached by SSM.
- Never call Secrets Manager `get_secret_value`. This skill needs no secret.

One host call (one approval) gives the rest. Run `check_sap_state_preamble` on any application host: it lists the instance directories, prints `GetSystemInstanceList` (every instance of the system with host, number and role) and the process list of each local instance. on some systems one call from one instance returned the whole topology: the ASCS, the ERS and two application servers on four hosts.

## 3. Host-side discovery of the database settings (one approval)
Reads names from the default profile. It prints parameter names and values for six parameters; the filter drops any line that mentions a password, secret or token. Run on an application host as root. The profile path is often a symbolic link, and `ls -l` on the link itself prints one line, so the listing uses a trailing slash.
```bash
P=/usr/sap/<SAP_SID>/SYS/profile
echo "=== profile directory on $(hostname) ==="; ls -l "$P/" 2>&1 | cut -c1-160 | head -n 30
echo "=== database settings in DEFAULT.PFL ==="
grep -v '^[[:space:]]*#' "$P/DEFAULT.PFL" 2>/dev/null | grep -v -i -E 'passw|secret|token' | grep -i -E '^(SAPSYSTEMNAME|SAPDBHOST|dbs/hdb/(schema|dbname|port)|rdisp/mshost|enque/serverhost)' | head -n 20
echo "=== instance services registered on this host ==="
grep -o -E 'pf=[^ ]+' /usr/sap/sapservices 2>/dev/null | head -n 12
```
Read it: the parameter names are standard, but a system may set none of them in the default profile (the schema can come from the secure store instead). A missing line is "not set here", not an error. Confirm the schema with the `abap_probe` section of the check chapters (`references/check-*.md`) before you use it.

## 4. Step 0 procedure for the agent
1. Look in memory for `understanding-agent-space-sap-<sid>-basis-connection-map` (or any memory that names the system). Match on account id and SID.
2. If found and complete: use it, state in one line which system, instances and hosts you are using, and continue.
3. If found but a field is `unconfirmed`: continue with what is there and ask once for the missing field. A missing owner or time zone does not block read-only checks; a missing instance number does.
4. If not found, say plainly that this system has no saved map and offer three ways, discovery first:
   - run the discovery (sections 2 and 3) and confirm the findings with the user;
   - the user attaches the filled-in template (section 5);
   - the user types the fields.
5. Check the user's answers: the SID is three characters, upper case letters and digits; instance numbers are two digits; instance ids start with `i-`; the schema name has letters, digits and `_` only. Reject values with quotes, semicolons or spaces.
6. Show the proposed memory, get the user's go-ahead, then save it (section 6).
7. If the user declines to share, proceed only where the live instance list gives the values, and say the map was not saved.
Several systems in one account: one memory per SAP system. If the user does not say which system, ask; never default to the first.
If you cannot open a memory body (only names and descriptions are visible), say so and rebuild the map from the discovery in sections 2 and 3.

## 5. Template for the customer (CSV)
One row per instance. Save as plain CSV and attach it, or paste the rows.

**Excel is not supported yet.** If the user attaches an Excel file and its content is not shown to you as text, do not guess cell values: ask for a CSV export or for the fields typed in chat.
```
account_id,region,sap_system_name,sap_sid,instance_role,instance_name,instance_nr,host_name,ec2_instance_id,os_user,hana_sid,hana_instance_no,abap_schema,default_client,time_zone,cluster,environment,owner
123456789012,us-east-1,<system name>,ABC,ASCS,ASCS10,10,<host>,i-0123456789abcdef0,abcadm,HDB,00,SAPHANADB,100,UTC,<cluster type>,<prod|test|dev>,<team>
123456789012,us-east-1,<system name>,ABC,ERS,ERS11,11,<host>,i-0fedcba9876543210,abcadm,HDB,00,SAPHANADB,100,UTC,<cluster type>,<prod|test|dev>,<team>
123456789012,us-east-1,<system name>,ABC,PAS,D12,12,<host>,i-0a1b2c3d4e5f67890,abcadm,HDB,00,SAPHANADB,100,UTC,<cluster type>,<prod|test|dev>,<team>
```
Rules for the file: no passwords, no secret values, no private keys. If a cell holds anything that looks like a password, stop, do not store it, and tell the user to remove it.

## 5a. Many systems: load one CSV once
Use this when the customer has several SAP systems. Each system keeps its own SID, HANA SID, key and secret, so each gets its own memory, but the customer fills in one file and approves once.

The customer fills in the template (`assets/sap-connection-map-template.csv`, also in the skill's README) with one row per instance (rows of one system share the same SID), and attaches it to the chat or pastes the rows.

What the agent does, in order:
1. Check memory for `understanding-agent-space-sap-<sid lower-case>-basis-connection-map` for each SID in the file. List which SIDs already have a map and which do not.
2. Validate every row with the checks in section 4. A row that fails is not saved: list it with the reason (for example `SID has 4 characters`, `instance id does not start with i-`, `cell looks like a password`) and carry on with the others.
3. Show one summary table, one line per system: SID, environment, hosts, key, secret (`named` or `NOT confirmed`), and `new`, `update` or `unchanged`. Ask for one go-ahead for the whole table. Do not ask once per system.
4. Save one memory per system (section 6). Update an existing memory instead of creating a second. With more than 20 systems, save in batches of 20 and say which batch is done.
5. Confirm in one short list which systems were saved and which were skipped.

Rules:
- The file carries names and IDs only. No passwords, no secret values and no private keys. If any cell looks like one, stop, save nothing from that row, and ask the customer to remove it.
- A missing secret name or owner does not block the save. Write `NOT confirmed`.
- When the customer later asks about one system, use that system's memory only. If the question does not name the system and there is more than one, ask which one; never default to the first row.
- If an attached file is not shown to you as text (for example an Excel file), ask for a CSV export or for the rows pasted into the chat. Never guess cell values.
- After a failover, instance IDs and roles change: update only the affected system's memory.

First-run wording the agent can use when no map exists: "I have no saved connection map for this SAP system. You can paste or attach a CSV with one row per system (template: assets/sap-connection-map-template.csv), or I can discover what AWS Systems Manager for SAP knows and you confirm it. Which do you prefer?"

## 6. Memory to save (format)
- **Store:** the store where the HANA map lives. If there is none yet, use `directives`, where Chat creates and updates standing-instruction memories. **If the save is refused or the store is read-only, create a custom store (for example `sap-connection-maps`) and save there, then tell the user which store holds the map.**
- **Name:** `understanding-agent-space-sap-<sid lower-case>-basis-connection-map`. One memory per system; update an existing one rather than creating a second.
- **Description:** one line with account, SID and the words `Read before running any command through aws-support-basis-admin`.
- **Body:** one bullet per fact: account and region; one line per instance (role, name, number, host, instance id); OS user; HANA SID, number and database name; ABAP schema; default client; time zone; cluster type; environment; owner. Names and ids only.
- Never put a password, a secret value, a profile file or a user list in a memory.
- Each customer's real identifiers live in their own memory. Do not copy them into this skill.

## 7. Keeping approvals low
- Every approved SSM command is a separate one-shot call. Do not promise a time-limited or reusable approval.
- Bundle: one script per triage step, several instance ids in one approval, `check_sap_state_preamble` once per host.
- Routine health data can be collected on a schedule by the customer's own SSM State Manager association that writes a read-only report to S3 or CloudWatch Logs, which the agent reads without an SSM call. The customer's SAP team must review the script. It does not replace live checks for ad-hoc questions.
