# Configuration drift, change history and audit

Use for "who changed what", parameter drift, DDL changes and audit state. Also holds the unit-lookup helper.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_parameters`

Non-default parameters matching a filter and the key parameters (allocation limit, statement memory, concurrency, log mode).

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `parameter_filter` (string, optional): part of a parameter name, for example `memory`

```bash
echo "=== Online Parameters ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(FILE_NAME, 1, 24) AS FILE_NAME, SUBSTR(SECTION, 1, 30) AS SECTION, SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE, LAYER_NAME FROM M_INIFILE_CONTENTS WHERE LAYER_NAME != '"'"'DEFAULT'"'"' AND LOWER(KEY) LIKE '"'"'%zzparameterfilterzz%'"'"' ORDER BY FILE_NAME, SECTION, KEY' || echo "SQL_ERROR rc=$?"
echo "=== Key Parameters ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE, LAYER_NAME FROM M_INIFILE_CONTENTS WHERE KEY IN ('"'"'global_allocation_limit'"'"','"'"'statement_memory_limit'"'"','"'"'max_concurrency'"'"','"'"'log_mode'"'"','"'"'enable_auto_log_backup'"'"') ORDER BY KEY' || echo "SQL_ERROR rc=$?"
```

**Read it**
- In the SQL, the token `zzparameterfilterzz` is where `parameter_filter` goes. Replace the whole token; with no filter use an empty string so the pattern becomes `%%`. The filter follows the identifier rule and may not contain `%`.
- Effective configuration: DATABASE layer over SYSTEM over DEFAULT. Look SAP Note references up outside this skill, and say the note lookup was not done.

### `check_hana_parameter_history`

Parameter changes from `M_INIFILE_CONTENT_HISTORY` in a window.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`, range 1..168)

```bash
echo "=== check_hana_parameter_history ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(FILE_NAME, 1, 24) AS FILE_NAME, LAYER_NAME, SUBSTR(SECTION, 1, 30) AS SECTION, SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE, USER_NAME, TIME FROM SYS.M_INIFILE_CONTENT_HISTORY WHERE TIME >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY TIME DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_config_change_history`

Who changed what: ALTER SYSTEM events in the audit log, user and role changes, parameter history and non-default parameters.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`, range 1..168)

```bash
echo "=== HANA AUDIT: ALTER SYSTEM EVENTS ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 TIMESTAMP, USER_NAME, CLIENT_HOST, EVENT_ACTION, SUBSTR(STATEMENT_STRING, 1, 300) as STATEMENT FROM SYS.AUDIT_LOG WHERE (STATEMENT_STRING LIKE '"'"'%ALTER SYSTEM ALTER CONFIGURATION%'"'"' OR EVENT_ACTION LIKE '"'"'%ALTER SYSTEM%'"'"') AND TIMESTAMP >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== HANA AUDIT: USER/ROLE CHANGES ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 TIMESTAMP, USER_NAME, EVENT_ACTION, OBJECT_NAME FROM SYS.AUDIT_LOG WHERE EVENT_ACTION IN ('"'"'CREATE USER'"'"', '"'"'ALTER USER'"'"', '"'"'DROP USER'"'"', '"'"'GRANT'"'"', '"'"'REVOKE'"'"') AND TIMESTAMP >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== PARAMETER CHANGE HISTORY ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 SUBSTR(FILE_NAME, 1, 24) AS FILE_NAME, LAYER_NAME, SUBSTR(SECTION, 1, 30) AS SECTION, SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE, USER_NAME, TIME FROM SYS.M_INIFILE_CONTENT_HISTORY WHERE TIME >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== NON-DEFAULT PARAMETERS ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(FILE_NAME, 1, 24) AS FILE_NAME, LAYER_NAME, SUBSTR(SECTION, 1, 30) AS SECTION, SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE FROM M_INIFILE_CONTENTS WHERE LAYER_NAME NOT IN ('"'"'DEFAULT'"'"', '"'"'SYSTEM'"'"') ORDER BY FILE_NAME, SECTION, KEY' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Empty audit sections can mean auditing is off or the policy does not cover the event: check `check_hana_audit_trail` before you say "no changes".

### `check_hana_ini_files`

Checksums, permissions and modification times of the `.ini` files. It catches edits that bypass HANA's own change tracking. Runs as root.

**Runs on:** HANA host, shell as root (send on its own, not inside the `<hana_sid>adm` wrapper)

Shell block: check_hana_ini_files
```bash
echo "===== HANA INI FILE CHECKSUMS ====="
for INI in global.ini indexserver.ini nameserver.ini daemon.ini; do
  for BASE in "/hana/shared/<HANA_SID>/global/hdb/custom/config" "/usr/sap/<HANA_SID>/SYS/global/hdb/custom/config"; do
    FPATH="${BASE}/${INI}"
    if [ -f "$FPATH" ]; then
      echo "CHECKSUM ${INI}: $(sha256sum "$FPATH" 2>/dev/null)"
      stat --format="  PERMS=%a OWNER=%U:%G SIZE=%s MTIME=%y" "$FPATH" 2>/dev/null || true
    fi
  done
done
```

**Read it**
- Report checksums and modification times, never the file content (a `.ini` file can hold credentials). Compare with an earlier run; a checksum alone is evidence only if you have the earlier one.

### `check_hana_ddl_changes`

DDL events in the audit log and objects created in a window outside system schemas.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`, range 1..168)

```bash
echo "=== DDL AUDIT EVENTS ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TIMESTAMP, EVENT_ACTION, USER_NAME, SCHEMA_NAME, OBJECT_NAME, STATEMENT_STRING FROM SYS.AUDIT_LOG WHERE TIMESTAMP >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND EVENT_ACTION IN ('"'"'CREATE TABLE'"'"', '"'"'ALTER TABLE'"'"', '"'"'DROP TABLE'"'"', '"'"'RENAME TABLE'"'"', '"'"'CREATE VIEW'"'"', '"'"'ALTER VIEW'"'"', '"'"'DROP VIEW'"'"', '"'"'CREATE PROCEDURE'"'"', '"'"'ALTER PROCEDURE'"'"', '"'"'DROP PROCEDURE'"'"', '"'"'CREATE FUNCTION'"'"', '"'"'DROP FUNCTION'"'"', '"'"'CREATE INDEX'"'"', '"'"'DROP INDEX'"'"', '"'"'CREATE TRIGGER'"'"', '"'"'DROP TRIGGER'"'"', '"'"'CREATE SEQUENCE'"'"', '"'"'ALTER SEQUENCE'"'"', '"'"'DROP SEQUENCE'"'"', '"'"'CREATE SCHEMA'"'"', '"'"'DROP SCHEMA'"'"') ORDER BY TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== RECENTLY CREATED OBJECTS ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SCHEMA_NAME, TABLE_NAME as OBJECT_NAME, '"'"'TABLE'"'"' as OBJECT_TYPE, CREATE_TIME FROM SYS.TABLES WHERE CREATE_TIME >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND SCHEMA_NAME NOT IN ('"'"'SYS'"'"', '"'"'_SYS_BIC'"'"', '"'"'_SYS_BI'"'"', '"'"'_SYS_REPO'"'"', '"'"'_SYS_STATISTICS'"'"') UNION ALL SELECT SCHEMA_NAME, VIEW_NAME as OBJECT_NAME, '"'"'VIEW'"'"' as OBJECT_TYPE, CREATE_TIME FROM SYS.VIEWS WHERE CREATE_TIME >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND SCHEMA_NAME NOT IN ('"'"'SYS'"'"', '"'"'_SYS_BIC'"'"', '"'"'_SYS_BI'"'"', '"'"'_SYS_REPO'"'"', '"'"'_SYS_STATISTICS'"'"') UNION ALL SELECT SCHEMA_NAME, PROCEDURE_NAME as OBJECT_NAME, '"'"'PROCEDURE'"'"' as OBJECT_TYPE, CREATE_TIME FROM SYS.PROCEDURES WHERE CREATE_TIME >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND SCHEMA_NAME NOT IN ('"'"'SYS'"'"', '"'"'_SYS_BIC'"'"', '"'"'_SYS_BI'"'"', '"'"'_SYS_REPO'"'"', '"'"'_SYS_STATISTICS'"'"') ORDER BY CREATE_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Direct DDL in production is an audit finding: schema changes should come through transports or controlled migration. Empty means none recorded, or auditing does not cover DDL.

### `check_hana_audit_trail`

Audit policies, the effective global auditing state per configuration layer and recent audit events.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Audit Policies ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT AUDIT_POLICY_NAME, IS_AUDIT_POLICY_ACTIVE, EVENT_STATUS, EVENT_ACTION FROM SYS.AUDIT_POLICIES ORDER BY AUDIT_POLICY_NAME' || echo "SQL_ERROR rc=$?"
echo "=== Global Auditing State ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(FILE_NAME, 1, 24) AS FILE_NAME, LAYER_NAME, SUBSTR(SECTION, 1, 30) AS SECTION, SUBSTR(KEY, 1, 40) AS KEY, SUBSTR(VALUE, 1, 80) AS VALUE FROM SYS.M_INIFILE_CONTENTS WHERE KEY = '"'"'global_auditing_state'"'"'' || echo "SQL_ERROR rc=$?"
echo "=== Recent Events ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 10 TIMESTAMP, EVENT_ACTION, EVENT_STATUS, CLIENT_IP, USER_NAME FROM SYS.AUDIT_LOG ORDER BY TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Layers apply DATABASE over SYSTEM over DEFAULT, so the effective value is the highest layer that sets it. A `FALSE` in the DEFAULT layer is the product default, not a finding. Report the effective value.

### `check_hana_column_units`

Read the unit of any monitoring-view column from the system's own column descriptions (`M_MONITOR_COLUMNS`). Use it whenever a number's unit is unclear.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `view_name` (validated identifier starting with `M_`)

```bash
echo "=== column descriptions of <view_name> ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(VIEW_COLUMN_NAME, 1, 40) AS COLUMN_NAME, SUBSTR(DESCRIPTION, 1, 160) AS DESCRIPTION FROM SYS.M_MONITOR_COLUMNS WHERE VIEW_NAME = '"'"'<view_name>'"'"' ORDER BY POSITION' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `<view_name>` is one `M_*` view in capitals (rule in `safety-and-validation.md`), for example `M_LOCK_WAITS_STATISTICS`, `M_BLOCKED_TRANSACTIONS`, `M_SERVICE_REPLICATION`, `M_SAVEPOINTS`.
- Quote the description of the column you need and take the unit from it. If the view returns no rows, or the description names no unit, say so and keep the number raw. For example `TOTAL_LOCK_WAIT_TIME` is described as "unit: micro second", and in `M_SERVICE_REPLICATION` the `BACKLOG_TIME`, `REPLAY_BACKLOG_TIME` and `*_DURATION` columns are microseconds and the `*_SIZE` columns bytes.
