# Memory, out-of-memory and storage footprint

Use for memory pressure, suspected OOM, unloads and sizing.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_memory`

Used memory against the allocation limit, in GiB and percent.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_memory ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, ROUND(INSTANCE_TOTAL_MEMORY_USED_SIZE/1024/1024/1024, 2) AS USED_GB, ROUND(ALLOCATION_LIMIT/1024/1024/1024, 2) AS LIMIT_GB, ROUND(INSTANCE_TOTAL_MEMORY_USED_SIZE*100/ALLOCATION_LIMIT, 2) AS USED_PCT FROM SYS.M_HOST_RESOURCE_UTILIZATION' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `USED_MEMORY_SIZE` returns SQL error 260 on some releases; use `INSTANCE_TOTAL_MEMORY_USED_SIZE`.
- `M_HOST_RESOURCE_UTILIZATION` and the statistics history can differ by a few GB at the same moment (different sampling). Quote the source.
- Judge the percent against the thresholds in `triage-playbook.md` section 3. A reading such as 58.7% of the limit is not critical: say so.

### `check_hana_memory_detail`

Memory by service component above 100 MB.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_memory_detail ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COMPONENT, ROUND(USED_MEMORY_SIZE/1024/1024, 0) as USED_MB FROM SYS.M_SERVICE_COMPONENT_MEMORY WHERE USED_MEMORY_SIZE > 104857600 ORDER BY USED_MEMORY_SIZE DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_memory_allocation_detail`

Top heap allocators, statement memory, column store totals and memory growth in the last hour.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Top Heap Allocators ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 HOST, PORT, CATEGORY, COMPONENT, INCLUSIVE_SIZE_IN_USE, EXCLUSIVE_SIZE_IN_USE FROM SYS.M_HEAP_MEMORY WHERE INCLUSIVE_SIZE_IN_USE > 1048576 ORDER BY INCLUSIVE_SIZE_IN_USE DESC' || echo "SQL_ERROR rc=$?"
echo "=== Statement Memory ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 15 CONNECTION_ID, STATEMENT_ID, STATEMENT_HASH, ALLOCATED_MEMORY_SIZE, USED_MEMORY_SIZE FROM SYS.M_ACTIVE_STATEMENTS WHERE ALLOCATED_MEMORY_SIZE > 1048576 ORDER BY ALLOCATED_MEMORY_SIZE DESC' || echo "SQL_ERROR rc=$?"
echo "=== Column Store Total ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, SUM(MEMORY_SIZE_IN_TOTAL) as TOTAL_CS_MEMORY, SUM(MEMORY_SIZE_IN_MAIN) as MAIN_MEMORY, SUM(MEMORY_SIZE_IN_DELTA) as DELTA_MEMORY, COUNT(*) as TABLE_COUNT FROM SYS.M_CS_TABLES GROUP BY HOST, PORT' || echo "SQL_ERROR rc=$?"
echo "=== Memory Growth (Last Hour) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 12 SERVER_TIMESTAMP, HOST, INSTANCE_TOTAL_MEMORY_USED_SIZE, ALLOCATION_LIMIT FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -3600) ORDER BY SERVER_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_garbage_collection`

MVCC version count and the oldest transactions. A long transaction that blocks version cleanup is the usual hidden cause of unbounded memory growth.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== MVCC Overview ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, VERSION_COUNT, MIN_MVCC_SNAPSHOT_TIMESTAMP FROM SYS.M_MVCC_OVERVIEW' || echo "SQL_ERROR rc=$?"
echo "=== Oldest Active Transactions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 5 TRANSACTION_ID, START_TIME, TRANSACTION_TYPE FROM SYS.M_TRANSACTIONS ORDER BY START_TIME ASC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Run it before blaming the workload for memory growth. The oldest transaction age thresholds are in `triage-playbook.md` section 3.

### `check_hana_column_store_unloads`

Column-store load state counts and recent unloads with their reason.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== load state counts ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LOADED, COUNT(*) AS TABLES_CNT FROM SYS.M_CS_TABLES GROUP BY LOADED' || echo "SQL_ERROR rc=$?"
echo "=== recent unloads ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 10 UNLOAD_TIME, SCHEMA_NAME, TABLE_NAME, REASON FROM SYS.M_CS_UNLOADS ORDER BY UNLOAD_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `PARTIALLY` loaded is normal (columns load on demand): a large count of partially loaded tables is not a problem. Do not report that count as a problem.
- Judge unloads by reason. `MERGE` follows a delta merge and is expected; a reason that points to memory shortage (for example low memory) is the real finding. `CHECK` unloads right after a restart fit the consistency check window (an inference from timing).
- Both queries took about 6 s on a large catalogue: run them once, not in a loop.

### `check_hana_row_store_size`

Row store total and the largest row-store tables.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Row Store Total ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT ROUND(SUM(USED_FIXED_PART_SIZE + USED_VARIABLE_PART_SIZE)/1024/1024/1024,2) as ROW_STORE_GB, COUNT(*) as TABLE_COUNT FROM SYS.M_RS_TABLES' || echo "SQL_ERROR rc=$?"
echo "=== Top Row Store Tables ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 SCHEMA_NAME, TABLE_NAME, ROUND((USED_FIXED_PART_SIZE + USED_VARIABLE_PART_SIZE)/1024/1024,1) as SIZE_MB, RECORD_COUNT FROM SYS.M_RS_TABLES ORDER BY (USED_FIXED_PART_SIZE + USED_VARIABLE_PART_SIZE) DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_internal_events`

Current statistics-server alerts in a time window. It reads `STATISTICS_CURRENT_ALERTS`, not HANA's internal event log.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours` (integer, default `24`) (range 1..168): Look back N hours

```bash
echo "=== check_hana_internal_events ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 30 ALERT_TIMESTAMP, ALERT_ID, ALERT_NAME, ALERT_RATING, ALERT_DETAILS FROM _SYS_STATISTICS.STATISTICS_CURRENT_ALERTS WHERE ALERT_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours>*3600) ORDER BY ALERT_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_trace_files`

Crash dumps, trace files changed in the window and traces with out-of-memory text. Runs as root on the HANA host.

**Runs on:** HANA host, shell as root (send on its own, not inside the `<hana_sid>adm` wrapper)

**Parameters**
- `hours` (integer, default `24`, range 1..168): look back N hours (in the script, `-mmin` takes minutes: write `-1440` for 24 hours)

Shell block: check_hana_trace_files
```bash
TD=$(ls -d /usr/sap/<HANA_SID>/HDB*/*/trace 2>/dev/null | head -1)
echo "TRACE_DIR=$TD"
[ -d "$TD" ] || echo "TRACE DIRECTORY NOT FOUND: check not valid"
echo "--- crash dumps last 24h ---"; find "$TD" -name '*.crashdump.*' -mmin -1440 2>/dev/null | head -5
echo "--- trace files modified last 24h (count) ---"; find "$TD" -type f -mmin -1440 2>/dev/null | wc -l
echo "--- indexserver traces with memory exhaustion text last 24h ---"; find "$TD" -name 'indexserver_*.trc' -mmin -1440 -exec grep -il 'out of memory\|crash dump' {} \; 2>/dev/null | head -5
```

**Read it**
- HANA uses its own (virtual) host name in the trace path, not the OS `hostname`. A wrong path prints nothing, which looks like an all-clear; the script finds the directory first and says if it is missing.
- Allocation lines such as `Allocation failed ; $failure_type$=CANCEL_FLAG ... $size$=521` are a small allocation refused because a cancel flag was set. They are not memory exhaustion. A real shortage shows `out of memory` text, a crash dump file or an alert.
- When you grep traces, print only matching lines cut to 200 characters. Rotated traces can be compressed: look in `.xz` files with `xzcat` before you report "nothing found".

### `check_hana_table_statistics`

Table size, rows and delta for a schema. Use the exact-name statement when the user names one full table.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `schema_name` (string, default ``): Schema name (defaults to configured SAP schema)
- `table_filter` (string, default ``): Table name pattern

```bash
echo "=== Top 30 Tables by Memory ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 30 TABLE_NAME, ROUND(MEMORY_SIZE_IN_TOTAL/1024/1024, 1) as TOTAL_MB, ROUND(MEMORY_SIZE_IN_MAIN/1024/1024, 1) as MAIN_MB, ROUND(MEMORY_SIZE_IN_DELTA/1024/1024, 1) as DELTA_MB, RECORD_COUNT, RAW_RECORD_COUNT_IN_DELTA as DELTA_ROWS FROM SYS.M_CS_TABLES WHERE SCHEMA_NAME = '"'"'<schema_name>'"'"' AND UPPER(TABLE_NAME) LIKE '"'"'%<table_filter>%'"'"' ORDER BY MEMORY_SIZE_IN_TOTAL DESC' || echo "SQL_ERROR rc=$?"
echo "=== Tables with Large Delta ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 TABLE_NAME, RAW_RECORD_COUNT_IN_DELTA as DELTA_ROWS, RECORD_COUNT as TOTAL_ROWS, ROUND(MEMORY_SIZE_IN_DELTA/1024/1024, 1) as DELTA_MB, ROUND(100.0 * RAW_RECORD_COUNT_IN_DELTA / NULLIF(RECORD_COUNT, 0), 1) as DELTA_PCT FROM SYS.M_CS_TABLES WHERE SCHEMA_NAME = '"'"'<schema_name>'"'"' AND RAW_RECORD_COUNT_IN_DELTA > 10000 AND UPPER(TABLE_NAME) LIKE '"'"'%<table_filter>%'"'"' ORDER BY RAW_RECORD_COUNT_IN_DELTA DESC' || echo "SQL_ERROR rc=$?"
echo "=== Exact table (use when one full table name is known) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TABLE_NAME, RECORD_COUNT, ROUND(MEMORY_SIZE_IN_TOTAL/1024/1024, 1) AS TOTAL_MB FROM SYS.M_CS_TABLES WHERE SCHEMA_NAME = '"'"'<schema_name>'"'"' AND TABLE_NAME = '"'"'<table_name>'"'"'' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `LIKE` or schema scans of `M_CS_TABLES` took 17 to 20 s on a large catalogue; the exact-name form took 42 ms. Warn before a scan and run one at a time.
- An empty application table (0 records) is a finding about the system, not a failed check.

### `check_hana_table_partitions`

Column-store partitions larger than 1 GB with load state and record count.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_table_partitions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 SCHEMA_NAME, TABLE_NAME, PART_ID, LOADED, RECORD_COUNT, ROUND(MEMORY_SIZE_IN_TOTAL/1024/1024, 2) as SIZE_MB FROM SYS.M_CS_TABLES WHERE MEMORY_SIZE_IN_TOTAL > 1073741824 ORDER BY MEMORY_SIZE_IN_TOTAL DESC' || echo "SQL_ERROR rc=$?"
```

### `get_hana_sizing_info`

Size in GB and table count by schema (capacity planning).

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== get_hana_sizing_info ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SCHEMA_NAME, ROUND(SUM(MEMORY_SIZE_IN_TOTAL)/1024/1024/1024, 2) as SIZE_GB, COUNT(*) as TABLE_COUNT FROM SYS.M_CS_TABLES GROUP BY SCHEMA_NAME ORDER BY SIZE_GB DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The unfiltered group-by took about 4 s on a large catalogue.
