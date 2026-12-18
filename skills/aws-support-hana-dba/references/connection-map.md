# Connection map (Step 0)

Before the first HANA command the agent must know which AWS account, SAP system, HANA database and instance, hosts, OS user and hdbuserstore key it is working with. The map is one agent memory per SAP system. It holds **names only, never passwords and never secret values**. Customer identifiers belong in that memory, not in this skill.

## 1. Fields

| Field | Example (placeholder) | How to get it |
|---|---|---|
| `account_id` | `123456789012` | Agent Space association |
| `region` | `us-east-1` | Instance location |
| `sap_system_name` | free text | Ask the user |
| `sap_sid` | application SID, may equal the HANA SID | Ask, or `/usr/sap/<SID>` on the application hosts |
| `hana_sid` | `ABC` | `/usr/sap/<SID>/HDB<nn>` on the database host |
| `hana_instance_no` | `00` | the `HDB<nn>` directory |
| `hana_db_name` | `ABC` (single container) or the tenant name | userstore `DATABASE` field |
| host roles and instance ids | primary `i-0123456789abcdef0`, standby `i-0fedcba9876543210`. **Roles swap on failover: re-check with `hdbnsutil -sr_state`** | EC2 describe, then confirm roles with the user |
| `os_user` | `abcadm` | `<sid lower-case>adm` |
| `hdbuserstore_key` | `MONITOR_KEY` | filtered key listing (section 3) |
| `hdb_user`, `hdb_connect` | `MONITOR_USER`, `localhost:3<nn>15` | filtered key listing |
| `secret_name` | only the user can confirm | section 2 |
| `environment`, `owner` | prod, test, dev; team name | Ask |

The secret name is the source of truth for the monitoring user's password. `hdbsql -U <key>` needs only the key; the secret matters when the key fails (expired or rotated password) and a person must re-create the key. Record it now. The agent never reads the secret value.

## 2. What can be discovered, read-only
- `ssm-sap list_applications`: registered SAP applications and status (a `REGISTRATION_FAILED` entry is a finding, not a mapping). Read SSM for SAP before asking questions: it already holds SIDs, instance numbers, hosts and replication status when the customer registered the system.
- `secretsmanager list_secrets` with a filter that returns only `Name`, `Description` and tags. Never call `get_secret_value`. Use `describe_secret` only to confirm that a named secret exists.
- Host side (section 3): SIDs, instance numbers, key names.

A secret name usually cannot be inferred: an account can hold many secrets, mostly unrelated, and none tagged with the SID. Do not pick one by guesswork. List candidates whose name contains the SID, the stack name or `hana`, and ask the user to choose or type it. Record `secret_name: unconfirmed` until they do. Recommend tagging the secret `sap:sid=<SID>` and `sap:hana-instance=<nn>`.

## 3. Host-side discovery (one approval, with the user's agreement)
Run on each HANA host (both instance ids in one call). The output shows key names, host:port, database user and database only; the listing never contains a password. **The `grep` filter is part of the command. If it is removed, do not run it.**

```bash
echo "=== OS host: $(hostname) ==="
ls -d /usr/sap/[A-Z][A-Z0-9][A-Z0-9] 2>/dev/null
ls -d /usr/sap/*/HDB[0-9][0-9] 2>/dev/null | head -10
su - <sid>adm -c "hdbuserstore LIST" 2>&1 | grep -E '^KEY |ENV|USER|DATABASE' | cut -c1-120 | head -24
```

Use a short Comment such as `hana map 1`. A host that is the replication secondary refuses SQL: run SQL on the primary only.

## 4. Step 0 procedure
1. Look in memory for `understanding-agent-space-sap-<sid>-hana-connection-map` (or any memory that names the system). Match on account id and SID. Do not rely on memory text already in your prompt: list the memories and open the map.
2. If found and complete: use it, say in one line which system, key and host you use, and continue. **This overrides every line elsewhere that says to ask the user for a value.**
3. If found but a field is `unconfirmed`: continue with the key if present and ask once for the missing field. A missing secret name does not block read-only checks.
4. If not found, say so and offer three ways, discovery first: run the discovery above and confirm with the user; the user attaches the filled-in template (section 5); the user types the fields.
5. Check the answers: the key exists in the host listing; the secret exists (`describe_secret`); the SID is three characters, upper-case letters and digits; the instance is two digits. Reject values with quotes, semicolons or spaces.
6. Show the proposed memory, get the go-ahead, then save it (section 6).
7. If the user declines to share, proceed only where the key can be found by the filtered listing, and say the map was not saved.
8. **The map can be stale after a failover.** If `hdbsql` on the mapped host returns the replication-secondary error, do not retry. Find the current primary (`hdbnsutil -sr_state` on each host, `safety-and-validation.md` section 2), run the check there, and tell the user the map is out of date.

Several systems in one account: one memory per SAP system. If the user does not say which system, ask; never default to the first.

## 5. Template (CSV)
Excel import is not supported: if an attached Excel file is not shown to you as text, ask for a CSV export or typed fields. Never guess cell values.

```
account_id,region,sap_system_name,sap_sid,hana_sid,hana_instance_no,hana_db_name,primary_instance_id,standby_instance_id,os_user,hdbuserstore_key,hdb_user,hdb_connect,secret_name,environment,owner
123456789012,us-east-1,<system name>,ABC,ABC,00,ABC,i-0123456789abcdef0,i-0fedcba9876543210,abcadm,MONITOR_KEY,MONITOR_USER,localhost:3<nn>15,<secret name, to be confirmed>,<prod|test|dev>,<team>
```

No passwords, no secret values, no private keys in the file. If a cell holds anything that looks like a password, stop, do not store it, and tell the user to remove it.

## 5a. Many systems: load one CSV once
Use this when the customer has several SAP systems. Each system keeps its own SID, HANA SID, key and secret, so each gets its own memory, but the customer fills in one file and approves once.

The customer fills in the template (`assets/sap-connection-map-template.csv`, also in the skill's README) with one row per SAP system, and attaches it to the chat or pastes the rows.

What the agent does, in order:
1. Check memory for `understanding-agent-space-sap-<sid lower-case>-hana-connection-map` for each SID in the file. List which SIDs already have a map and which do not.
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

## 6. Memory to save
- **Store:** `directives` (Chat creates standing-instruction memories there). If the save is refused or the store is read-only, create a custom store such as `sap-connection-maps`, save there, and tell the user which store holds the map.
- **Name:** `understanding-agent-space-sap-<sid lower-case>-hana-connection-map`. One memory per system; update an existing one rather than creating a second.
- **Description:** one line with account, SID and the words `Read before running any HANA command through aws-support-hana-dba`.
- **Body:** one bullet per fact (account and region; hosts and roles; OS user and key; secret name or `NOT confirmed`). Names and ids only. Never a password, a secret value or the full `hdbuserstore` output.
