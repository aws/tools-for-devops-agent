# SQL performance and workload

Use for slow statements, regressions after a change, and workload trends.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_sql_plan_cache`

Top 20 statements by total execution time from the plan cache.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_sql_plan_cache ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 STATEMENT_HASH, EXECUTION_COUNT, TOTAL_EXECUTION_TIME/1000000 as TOTAL_SEC, AVG_EXECUTION_TIME/1000 as AVG_MS, TOTAL_LOCK_WAIT_DURATION/1000000 as LOCK_WAIT_SEC, SUBSTR(STATEMENT_STRING, 1, 200) as SQL_TEXT FROM SYS.M_SQL_PLAN_CACHE ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The plan cache is emptied by a restart, so after one it only holds statements since then. Never conclude "no slow statements" from a short cache.
- On an idle system the slowest entries belong to `_SYS_STATISTICS` jobs (for example `Collector_Global_Table_Consistency`, `Alert_Delta_Mem_Merge_Dog`). Do not report them as a regression or as user workload.

### `check_hana_statement_history`

Statements executed in a window from the live plan cache. It is not a time series; trends need two runs at different times.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`) (range 1..168): Hours to analyze

```bash
echo "=== check_hana_statement_history ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 30 STATEMENT_HASH, SUBSTR(STATEMENT_STRING, 1, 120) as SQL_TEXT, EXECUTION_COUNT, TOTAL_EXECUTION_TIME / 1000 as TOTAL_MS, AVG_EXECUTION_TIME / 1000 as AVG_MS, MAX_EXECUTION_TIME / 1000 as MAX_MS, LAST_EXECUTION_TIMESTAMP, USER_NAME FROM SYS.M_SQL_PLAN_CACHE WHERE LAST_EXECUTION_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND AVG_EXECUTION_TIME > 1000000 ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_plan_stability`

Recently executed statements with a high average execution time, excluding the monitoring user.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours` (integer, default `24`) (range 1..168): Look back N hours

```bash
echo "=== check_hana_plan_stability ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 STATEMENT_HASH, PLAN_ID, LAST_EXECUTION_TIMESTAMP, EXECUTION_COUNT, TOTAL_EXECUTION_TIME/1000000 as TOTAL_SEC, AVG_EXECUTION_TIME/1000 as AVG_MS, TOTAL_LOCK_WAIT_DURATION/1000000 as LOCK_WAIT_SEC FROM SYS.M_SQL_PLAN_CACHE WHERE USER_NAME <> CURRENT_USER AND LAST_EXECUTION_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours>*3600) AND AVG_EXECUTION_TIME > 1000000 ORDER BY AVG_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The monitoring user's own statements are excluded (they dominate the plan cache otherwise). Say so.

### `detect_new_sql_statements`

Statements first seen or changed in a window, and the top expensive statements in it.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `2`, range 1..24): hours to look back

```bash
echo "=== Recently First-Seen Statements ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 STATEMENT_HASH, EXECUTION_COUNT, ROUND(AVG_EXECUTION_TIME/1000, 1) AS AVG_MS, LAST_EXECUTION_TIMESTAMP, SUBSTR(USER_NAME, 1, 20) AS USER_NAME, SUBSTR(STATEMENT_STRING, 1, 80) AS SQL_TEXT FROM SYS.M_SQL_PLAN_CACHE WHERE LAST_PREPARATION_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND EXECUTION_COUNT <= 100 AND USER_NAME <> CURRENT_USER ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Top Expensive in Window ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 15 STATEMENT_HASH, COUNT(*) as EXEC_COUNT, ROUND(AVG(DURATION_MICROSEC)/1000, 1) as AVG_MS, ROUND(MAX(DURATION_MICROSEC)/1000, 1) as MAX_MS, ROUND(SUM(DURATION_MICROSEC)/1000000, 1) as TOTAL_SEC FROM M_EXPENSIVE_STATEMENTS WHERE START_TIME > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) GROUP BY STATEMENT_HASH ORDER BY SUM(DURATION_MICROSEC) DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The first query excludes the monitoring user (`USER_NAME <> CURRENT_USER`): in a 6-hour window all of the top 20 "new" statements were the monitoring user's own. Say it was excluded.
- After a restart "new" means "since the restart".

### `deep_sql_analysis`

One statement in depth: plan cache entry, expensive executions and active runs.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `statement_hash` (32 hex characters): from the plan cache

```bash
echo "=== Plan Cache Entry ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 5 STATEMENT_HASH, EXECUTION_COUNT, TOTAL_EXECUTION_TIME/1000000 as TOTAL_SEC, AVG_EXECUTION_TIME/1000 as AVG_MS, MAX_EXECUTION_TIME/1000 as MAX_MS, TOTAL_LOCK_WAIT_DURATION/1000 as LOCK_WAIT_MS, USER_NAME, SCHEMA_NAME, APPLICATION_SOURCE, LAST_EXECUTION_TIMESTAMP, STATEMENT_STRING FROM M_SQL_PLAN_CACHE WHERE STATEMENT_HASH = '"'"'<statement_hash>'"'"' ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Recent Expensive Executions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 10 START_TIME AS START_TIME, DURATION_MICROSEC/1000000 as DURATION_SEC, CPU_TIME/1000000 as CPU_SEC, RECORDS, APP_USER, CONNECTION_ID, STATEMENT_HASH, SUBSTR(STATEMENT_STRING, 1, 300) as SQL_TEXT FROM M_EXPENSIVE_STATEMENTS WHERE STATEMENT_HASH = '"'"'<statement_hash>'"'"' ORDER BY START_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Currently Active ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT CONNECTION_ID, ROUND(TOTAL_EXECUTION_TIME/1000000, 1) as SEC, SUBSTR(STATEMENT_STRING, 1, 300) as STMT_TEXT FROM M_ACTIVE_STATEMENTS WHERE STATEMENT_HASH = '"'"'<statement_hash>'"'"' ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `statement_hash` must be exactly 32 hexadecimal characters; `sql_pattern` follows the identifier rule. If neither is given, ask.

### `check_hana_expensive_statements`

Top expensive statements and active statements over 5 s.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `limit` (integer, default `10`) (range 1..50): Number of statements to return

```bash
echo "=== Top <limit> Expensive Statements ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> ROUND(DURATION_MICROSEC/1000000, 1) as DURATION_SEC, ROUND(CPU_TIME/1000000, 1) as CPU_SEC, ROUND(MEMORY_SIZE/1024/1024, 0) as MEM_MB, APP_USER, OPERATION, SUBSTR(STATEMENT_STRING, 1, 200) as SQL_TEXT, START_TIME FROM SYS.M_EXPENSIVE_STATEMENTS ORDER BY START_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Active Long-Running (>5s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> CONNECTION_ID, STATEMENT_ID, ROUND(TOTAL_EXECUTION_TIME/1000000, 1) as DURATION_SEC, SUBSTR(STATEMENT_STRING, 1, 200) as SQL_TEXT FROM SYS.M_ACTIVE_STATEMENTS WHERE TOTAL_EXECUTION_TIME > 5000000 ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Needs the expensive statement trace (`enable = true`). When `M_EXPENSIVE_STATEMENTS` is empty the trace is probably off: say that, not "nothing was slow". Enabling it is a configuration change: describe it, do not do it.
- Wide text columns pad to their declared width in `hdbsql -A` output; keep the `SUBSTR`.

### `trace_transport_impact`

Database-side evidence after a transport import: the transport, its objects, stored short dumps and blocked transactions.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `transport_id` (string, optional): transport request, for example `<SID>K900001`; empty lists the newest

```bash
echo "=== Transport details ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 10 TRKORR, TRFUNCTION, TRSTATUS, AS4USER, AS4DATE, AS4TIME FROM <ABAP_SCHEMA>.E070 WHERE TRKORR = '"'"'<transport_id>'"'"' ORDER BY AS4DATE DESC, AS4TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Newest transports (use when no transport id is given) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 10 TRKORR, TRFUNCTION, TRSTATUS, AS4USER, AS4DATE, AS4TIME FROM <ABAP_SCHEMA>.E070 ORDER BY AS4DATE DESC, AS4TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Transport objects ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 TRKORR, PGMID, OBJECT, OBJ_NAME FROM <ABAP_SCHEMA>.E071 WHERE TRKORR = '"'"'<transport_id>'"'"' ORDER BY TRKORR, PGMID, OBJECT' || echo "SQL_ERROR rc=$?"
echo "=== Short dumps stored in the database (last day) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 DATUM, UZEIT, AHOST, UNAME, MANDT FROM <ABAP_SCHEMA>.SNAP WHERE DATUM >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -1), '"'"'YYYYMMDD'"'"') ORDER BY DATUM DESC, UZEIT DESC' || echo "SQL_ERROR rc=$?"
echo "=== Blocked transactions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 BLOCKED_CONNECTION_ID, LOCK_OWNER_CONNECTION_ID, LOCK_TYPE, ROUND(SECONDS_BETWEEN(BLOCKED_TIME, CURRENT_TIMESTAMP), 1) AS WAIT_SEC FROM SYS.M_BLOCKED_TRANSACTIONS ORDER BY BLOCKED_TIME ASC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Needs the ABAP schema (`<ABAP_SCHEMA>`) and read grants on `E070`, `E071` and `SNAP`. With no transport id, list the newest `E070` rows first. If no transport is recent, say so.
- System log errors and the transport import log belong to the application host: hand them to `aws-support-basis-admin` (`check_sap_system_log`, `check_transport_status`). `SNAP` rows are dumps stored in the database; zero rows means none stored there, not that none happened.

### `check_hana_workload_classes`

Workload classes with priority, statement limits and timeout.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_workload_management ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT WORKLOAD_CLASS_NAME, PRIORITY, STATEMENT_MEMORY_LIMIT, STATEMENT_THREAD_LIMIT, TOTAL_STATEMENT_MEMORY_LIMIT, TOTAL_STATEMENT_THREAD_LIMIT, STATEMENT_TIMEOUT, IS_ENABLED FROM SYS.WORKLOAD_CLASSES' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `check_hana_workload_management` is an alias of this check: it reads the same view. Run one.

### `check_hana_workload_management`

Alias of `check_hana_workload_classes`. Run that check instead.

**Runs on:** alias, see `check_hana_workload_classes`.

### `check_hana_workload_class_config`

Workload classes and their mappings.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Workload Classes ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT WORKLOAD_CLASS_NAME, TOTAL_STATEMENT_MEMORY_LIMIT, TOTAL_STATEMENT_THREAD_LIMIT, PRIORITY, ADMISSION_CONTROL_QUEUE_CPU_THRESHOLD FROM SYS.WORKLOAD_CLASSES' || echo "SQL_ERROR rc=$?"
echo "=== Mappings ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT WORKLOAD_CLASS_NAME, WORKLOAD_MAPPING_NAME, USER_NAME, APPLICATION_NAME FROM SYS.WORKLOAD_MAPPINGS' || echo "SQL_ERROR rc=$?"
```

### `check_hana_workload_history`

CPU, memory and connection trends from the statistics history.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`, range 1..168): hours of history

```bash
echo "=== Resource Utilization History ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 SERVER_TIMESTAMP, HOST, TOTAL_CPU_USER_TIME_DELTA, TOTAL_CPU_SYSTEM_TIME_DELTA, TOTAL_CPU_IDLE_TIME_DELTA, INSTANCE_TOTAL_MEMORY_USED_SIZE, FREE_PHYSICAL_MEMORY FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY SERVER_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== Connection History ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 SERVER_TIMESTAMP, HOST, COMMIT_COUNT, SELECT_EXECUTION_COUNT, UPDATE_COUNT, OTHERS_COUNT FROM _SYS_STATISTICS.HOST_CONNECTION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY SERVER_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== CPU busy and memory in 10-minute buckets (use for windows up to one day) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TO_VARCHAR(SERVER_TIMESTAMP, '"'"'YYYY-MM-DD HH24'"'"') || '"'"':'"'"' || SUBSTR(TO_VARCHAR(SERVER_TIMESTAMP, '"'"'MI'"'"'), 1, 1) || '"'"'0'"'"' AS BUCKET, COUNT(*) AS SAMPLES, ROUND(100*SUM(TOTAL_CPU_USER_TIME_DELTA+TOTAL_CPU_SYSTEM_TIME_DELTA)/NULLIF(SUM(TOTAL_CPU_USER_TIME_DELTA+TOTAL_CPU_SYSTEM_TIME_DELTA+TOTAL_CPU_IDLE_TIME_DELTA),0), 1) AS CPU_BUSY_PCT, ROUND(MAX(INSTANCE_TOTAL_MEMORY_USED_SIZE)/1024/1024/1024, 1) AS MAX_MEM_GB FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) GROUP BY TO_VARCHAR(SERVER_TIMESTAMP, '"'"'YYYY-MM-DD HH24'"'"') || '"'"':'"'"' || SUBSTR(TO_VARCHAR(SERVER_TIMESTAMP, '"'"'MI'"'"'), 1, 1) || '"'"'0'"'"' ORDER BY BUCKET DESC' || echo "SQL_ERROR rc=$?"
echo "=== CPU busy and memory per day (use beyond a day) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TO_VARCHAR(SERVER_TIMESTAMP, '"'"'YYYY-MM-DD'"'"') AS DAY, COUNT(*) AS SAMPLES, ROUND(100*SUM(TOTAL_CPU_USER_TIME_DELTA+TOTAL_CPU_SYSTEM_TIME_DELTA)/NULLIF(SUM(TOTAL_CPU_USER_TIME_DELTA+TOTAL_CPU_SYSTEM_TIME_DELTA+TOTAL_CPU_IDLE_TIME_DELTA),0), 1) AS CPU_BUSY_PCT, ROUND(MAX(INSTANCE_TOTAL_MEMORY_USED_SIZE)/1024/1024/1024, 1) AS MAX_MEM_GB, ROUND(MIN(FREE_PHYSICAL_MEMORY)/1024/1024/1024, 1) AS MIN_FREE_GB FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) GROUP BY TO_VARCHAR(SERVER_TIMESTAMP, '"'"'YYYY-MM-DD'"'"') ORDER BY DAY DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `CPU_USER`, `CPU_SYSTEM`, `CPU_IDLE`, `USED_MEMORY_SIZE` and `FREE_MEMORY_SIZE` fail with SQL error 260 on some releases. Use the `TOTAL_CPU_*_TIME_DELTA` columns. CPU busy percent per row is (user + system) / (user + system + idle) x 100. Memory values are bytes; say GiB or GB consistently.
- The raw query returns the newest 50 rows (about 50 minutes). Use the 10-minute bucket query for up to a day and the daily query beyond that. `SAMPLES` below 1,440 in a full day means gaps (HANA down or statistics not written).
- For a "slow every day at 2 pm" claim, test it against history, not against the present: convert the time to UTC, group by hour of day over the retained history and compare days. State that the expensive statement trace may be off.

### `check_hana_delta_merge`

Recent delta merges with duration, motivation, record count and success.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_delta_merge ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 SCHEMA_NAME, TABLE_NAME, TYPE, MOTIVATION, START_TIME, EXECUTION_TIME/1000000 as DURATION_SEC, MERGED_DELTA_RECORDS, SUCCESS FROM SYS.M_DELTA_MERGE_STATISTICS ORDER BY START_TIME DESC' || echo "SQL_ERROR rc=$?"
```
