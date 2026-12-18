# Read-only database user: grants and roles (copy-paste)

The exact statements a DBA runs to give the database user the Basis checks need, and how the agent uses this file when a check fails. The agent never runs these statements. Why each permission is needed is in `permissions.md`.

The `sapcontrol` checks need none of this. Only the ABAP-table checks (jobs, spool, updates, batch input, workflow, RFC, IDoc, ALE, transports, schema sizes) use the database.

## 1. Where and who
- Run on the **tenant database that holds the ABAP schema**, as a user that may create users and grant system and object privileges. Object grants on the ABAP tables run as the ABAP schema owner.
- Find the schema name with the schema probe in `check-database-checks.md` (`SAPHANADB` is usual on current releases; older systems use `SAP<SID>`).

## 2. The script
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

## 3. The destination list (`RFCDES`) uses a view
The README advises never granting the `RFCDES` table, because its options column can hold host names and logon users. The DBA creates a view with only the destination name and type, and grants the view. Run as the ABAP schema owner:

```sql
CREATE VIEW <ABAP_SCHEMA>.OPSAGENT_RFCDEST AS SELECT RFCDEST, RFCTYPE FROM <ABAP_SCHEMA>.RFCDES;
GRANT SELECT ON <ABAP_SCHEMA>.OPSAGENT_RFCDEST TO <MONITOR_USER>;
```

Record the view name as `rfc_view` in the connection map. `check_rfc_connections` then selects from it. Without a grant on either, the check reports "not available: no grant".

## 4. Register the key on both HANA hosts
As `<hana_sid>adm`, in interactive mode, so the password is typed at a prompt and never reaches a command line or shell history. The key must exist on **both** hosts, because the primary can change. For a multi-tenant system add `@<TENANT>`:

```
hdbuserstore -i SET <USERSTORE_KEY> <hana_host>:3<HANA_NR>15 <MONITOR_USER>
```

## 5. Never grant
`USR02`, `USH02` or any user master, secure store or credential table, the `RFCDES` table itself, and any privilege that writes (`INSERT`, `UPDATE`, `DELETE`, DDL). The skill sends none of them.

## 6. Index: the statement for each object
| Object | Statement |
|---|---|
| `<ABAP_SCHEMA>.APQI` | `GRANT SELECT ON <ABAP_SCHEMA>.APQI TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.ARFCSSTATE` | `GRANT SELECT ON <ABAP_SCHEMA>.ARFCSSTATE TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.DD07T` | `GRANT SELECT ON <ABAP_SCHEMA>.DD07T TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.E070` | `GRANT SELECT ON <ABAP_SCHEMA>.E070 TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.E07T` | `GRANT SELECT ON <ABAP_SCHEMA>.E07T TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.EDIDC` | `GRANT SELECT ON <ABAP_SCHEMA>.EDIDC TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.SWWWIHEAD` | `GRANT SELECT ON <ABAP_SCHEMA>.SWWWIHEAD TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.T000` | `GRANT SELECT ON <ABAP_SCHEMA>.T000 TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.TBTCO` | `GRANT SELECT ON <ABAP_SCHEMA>.TBTCO TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.TEDS2` | `GRANT SELECT ON <ABAP_SCHEMA>.TEDS2 TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.TRFCQIN` | `GRANT SELECT ON <ABAP_SCHEMA>.TRFCQIN TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.TRFCQOUT` | `GRANT SELECT ON <ABAP_SCHEMA>.TRFCQOUT TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.TSP01` | `GRANT SELECT ON <ABAP_SCHEMA>.TSP01 TO <MONITOR_USER>;` |
| `<ABAP_SCHEMA>.VBHDR` | `GRANT SELECT ON <ABAP_SCHEMA>.VBHDR TO <MONITOR_USER>;` |
| `CATALOG READ` | `GRANT CATALOG READ TO <MONITOR_USER>;` |
| Role `MONITORING` | `GRANT MONITORING TO <MONITOR_USER>;` |

`DD07T`, `TEDS2` and `E07T` are the grants most often missing. Without them the status-code decode sections fail with SQL 258 while every other section runs, and the skill reports the status letters as documented, not as confirmed on the system.

## When a check returns SQL 258 (insufficient privilege)
The error text often does not name the object, so work from the check that failed.
1. Name the failing check and look up its views or tables in `permissions.md` (section "Views each check reads" or "Tables each check reads").
2. Run the privilege self-check below once. It is read-only and uses the monitoring user's own key.
3. Compare with the grant script above. Name the missing role, privilege or object, and the database it belongs to (the tenant that holds the ABAP schema).
4. Give the DBA one block to run: the exact statement or statements from the index above, who must run them (a user that may grant), and the database. Do not paste the whole script unless nothing is granted.
5. Do not work around the error: no other view, no other user and no retry loop.
6. When the DBA says it is done, re-run **only the failed check** and report whether it passed. Say "not yet fixed" if 258 returns.

Self-check, run with the monitoring user's key (it reads that user's own rights):

```sql
SELECT ROLE_NAME FROM SYS.EFFECTIVE_ROLES WHERE USER_NAME = CURRENT_USER
SELECT PRIVILEGE FROM SYS.EFFECTIVE_PRIVILEGES WHERE USER_NAME = CURRENT_USER AND PRIVILEGE IN ('CATALOG READ', 'MONITORING') GROUP BY PRIVILEGE
```

If the self-check itself returns 258, say so: the user cannot read its own rights, so the DBA must run the DBA review below.

DBA review (the DBA runs these, not the agent):

```sql
SELECT USER_NAME, USER_DEACTIVATED, PASSWORD_CHANGE_NEEDED, VALID_UNTIL FROM SYS.USERS WHERE USER_NAME = '<MONITOR_USER>'
SELECT PRIVILEGE, OBJECT_TYPE, SCHEMA_NAME, OBJECT_NAME FROM SYS.GRANTED_PRIVILEGES WHERE GRANTEE = '<MONITOR_USER>' ORDER BY SCHEMA_NAME, OBJECT_NAME
```

Column names of `SYS.USERS` can differ by release. A deactivated user, a pending password change or a passed `VALID_UNTIL` shows as an authentication error, not 258.

## Message to hand the DBA
Fill in the angle brackets:

> The Ops Agent skill `aws-support-basis-admin` needs one more read-only grant for the check `<check name>`. Please run this on <system database | tenant `<TENANT>`> as a user that can grant:
> `<exact statement from the index>`
> Then tell me, and I will re-run only that check. The skill will not create users or change anything.
