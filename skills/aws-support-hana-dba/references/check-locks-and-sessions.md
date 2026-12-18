# Locks, sessions, threads and connections

Use for hangs, blocked sessions, lock contention and thread or connection questions.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_blocked_transactions`

Who is blocked, who holds the lock, lock type and wait time, plus exclusive object locks.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Blocked Transactions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 100 BLOCKED_CONNECTION_ID, BLOCKED_TRANSACTION_ID, LOCK_OWNER_CONNECTION_ID, LOCK_OWNER_TRANSACTION_ID, LOCK_TYPE, BLOCKED_TIME, ROUND(SECONDS_BETWEEN(BLOCKED_TIME, CURRENT_TIMESTAMP), 1) AS WAIT_SEC FROM SYS.M_BLOCKED_TRANSACTIONS' || echo "SQL_ERROR rc=$?"
echo "=== Exclusive Locks ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 100 LOCK_OWNER_TRANSACTION_ID, LOCK_MODE, OBJECT_NAME, SCHEMA_NAME FROM SYS.M_OBJECT_LOCKS WHERE LOCK_MODE = '"'"'EXCLUSIVE'"'"'' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The column is `BLOCKED_TIME`. `BLOCKING_TIME` returns SQL error 260. If a statement fails with 260, never report "no blocked transactions": fix the column and run it again.
- Zero rows means none right now; say so with the time. Report holder connection id, user, program and age. Never recommend cancelling a session.

### `check_hana_record_locks`

Record-level locks held now.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_record_locks ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 200 HOST, PORT, LOCK_OWNER_TRANSACTION_ID, SCHEMA_NAME, TABLE_NAME, LOCK_MODE, ACQUIRED_TIME, RECORD_ID FROM SYS.M_RECORD_LOCKS ORDER BY ACQUIRED_TIME' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Record locks are in `M_RECORD_LOCKS` (it has `TABLE_NAME`). `M_OBJECT_LOCKS` has `OBJECT_NAME`, not `TABLE_NAME`.

### `check_hana_lock_wait_chain`

Blocked session, lock holder, holder SQL and locked objects in one script.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Blocked Sessions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT BT.BLOCKED_CONNECTION_ID as BLOCKED_CONN, BT.LOCK_OWNER_CONNECTION_ID as HOLDER_CONN, BT.LOCK_TYPE, ROUND(SECONDS_BETWEEN(BT.BLOCKED_TIME, CURRENT_TIMESTAMP), 1) as WAIT_SEC FROM M_BLOCKED_TRANSACTIONS BT ORDER BY BT.BLOCKED_TIME ASC' || echo "SQL_ERROR rc=$?"
echo "=== Lock Holders ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT DISTINCT C.CONNECTION_ID, C.CLIENT_HOST, C.CLIENT_APPLICATION AS CLIENT_APPLICATION, C.USER_NAME FROM M_CONNECTIONS C WHERE C.CONNECTION_ID IN (SELECT LOCK_OWNER_CONNECTION_ID FROM M_BLOCKED_TRANSACTIONS)' || echo "SQL_ERROR rc=$?"
echo "=== Holder Active SQL ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT S.CONNECTION_ID, ROUND(S.TOTAL_EXECUTION_TIME/1000000, 1) as DURATION_SEC, SUBSTR(S.STATEMENT_STRING, 1, 300) as SQL_TEXT FROM M_ACTIVE_STATEMENTS S WHERE S.CONNECTION_ID IN (SELECT LOCK_OWNER_CONNECTION_ID FROM M_BLOCKED_TRANSACTIONS) ORDER BY S.TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Locked Objects ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT OBJECT_NAME AS OBJECT_NAME, SCHEMA_NAME, LOCK_MODE, COUNT(*) as LOCK_COUNT, MIN(ACQUIRED_TIME) as FIRST_ACQUIRED FROM M_OBJECT_LOCKS GROUP BY OBJECT_NAME, SCHEMA_NAME, LOCK_MODE ORDER BY FIRST_ACQUIRED ASC' || echo "SQL_ERROR rc=$?"
echo "=== Blocked Session SQL ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT S.CONNECTION_ID, ROUND(S.TOTAL_EXECUTION_TIME/1000000, 1) as DURATION_SEC, SUBSTR(S.STATEMENT_STRING, 1, 300) as SQL_TEXT FROM M_ACTIVE_STATEMENTS S WHERE S.CONNECTION_ID IN (SELECT BLOCKED_CONNECTION_ID FROM M_BLOCKED_TRANSACTIONS) ORDER BY S.TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Use after `check_hana_blocked_transactions` shows a blocker. With no blocker say "none found now" and stop.
- SQL text can hold customer data: summarise it and ask before pasting full statements into a shared report.

### `link_session_to_program`

Trace a HANA connection to its client host, client process id, application and active SQL.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `connection_id` (digits only, required): HANA connection id from a lock holder or an expensive statement

```bash
echo "=== HANA Connection Details ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT CONNECTION_ID, CLIENT_HOST, CLIENT_PID, CLIENT_IP, CLIENT_APPLICATION, USER_NAME, CURRENT_SCHEMA_NAME, CONNECTION_STATUS, START_TIME FROM SYS.M_CONNECTIONS WHERE CONNECTION_ID = <connection_id>' || echo "SQL_ERROR rc=$?"
echo "=== Active SQL ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT CONNECTION_ID, ROUND(TOTAL_EXECUTION_TIME/1000000, 1) AS DURATION_SEC, SUBSTR(STATEMENT_STRING, 1, 500) AS SQL_TEXT FROM SYS.M_ACTIVE_STATEMENTS WHERE CONNECTION_ID = <connection_id>' || echo "SQL_ERROR rc=$?"
echo "=== Locks Held ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT OBJECT_NAME, SCHEMA_NAME, LOCK_MODE, ACQUIRED_TIME FROM SYS.M_OBJECT_LOCKS WHERE LOCK_OWNER_TRANSACTION_ID IN (SELECT TRANSACTION_ID FROM SYS.M_TRANSACTIONS WHERE CONNECTION_ID = <connection_id>) ORDER BY ACQUIRED_TIME' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `connection_id` is required and digits only. Do not guess it and do not pick the busiest session.
- `CLIENT_PID` belongs to the client host (the SAP application server), not to the HANA host. Name `CLIENT_HOST` and `CLIENT_PID` in the answer and hand the process lookup to `aws-support-basis-admin` (work-process snapshot on that host). Looking the PID up on the HANA host is meaningless unless the client runs there.

### `check_hana_enqueue_statistics`

Current lock waits, cumulative lock-wait statistics, record locks, object locks and lock timeout configuration.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== CURRENT LOCK WAITS ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, LOCK_TYPE, COUNT(*) AS WAIT_COUNT, ROUND(SUM(SECONDS_BETWEEN(BLOCKED_TIME, CURRENT_TIMESTAMP)), 1) AS TOTAL_WAIT_SEC FROM SYS.M_BLOCKED_TRANSACTIONS GROUP BY HOST, PORT, LOCK_TYPE ORDER BY TOTAL_WAIT_SEC DESC' || echo "SQL_ERROR rc=$?"
echo "=== LOCK WAIT STATISTICS (cumulative since start) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, LOCK_TYPE, TOTAL_LOCK_WAITS, TOTAL_LOCK_WAIT_TIME FROM SYS.M_LOCK_WAITS_STATISTICS ORDER BY TOTAL_LOCK_WAIT_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== RECORD LOCKS HELD NOW ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 HOST, PORT, LOCK_OWNER_TRANSACTION_ID, SCHEMA_NAME, TABLE_NAME, LOCK_MODE, ACQUIRED_TIME FROM SYS.M_RECORD_LOCKS ORDER BY ACQUIRED_TIME' || echo "SQL_ERROR rc=$?"
echo "=== OBJECT LOCKS HELD NOW ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 LOCK_OWNER_TRANSACTION_ID, SCHEMA_NAME, OBJECT_NAME, OBJECT_TYPE, LOCK_MODE FROM SYS.M_OBJECT_LOCKS' || echo "SQL_ERROR rc=$?"
echo "=== LOCK TIMEOUT CONFIG ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT DISTINCT FILE_NAME, SECTION, KEY, VALUE, LAYER_NAME FROM SYS.M_INIFILE_CONTENTS WHERE KEY IN ('"'"'lock_escalation_threshold'"'"', '"'"'record_lock_timeout'"'"', '"'"'lock_wait_timeout'"'"')' || echo "SQL_ERROR rc=$?"
```

**Read it**
- "0 rows selected" under lock waits and locks means no contention now. Cumulative lock waits are since the last restart: say which of the two you mean.
- `TOTAL_LOCK_WAIT_TIME` is in microseconds (the system describes it as "unit: micro second"; read it with `check_hana_column_units`). Divide by 1,000,000 for seconds. Divide by 1,000,000 for seconds. On another release run `check_hana_column_units` for `M_LOCK_WAITS_STATISTICS` first; if the system states no unit, report the raw number and say "unit not stated by the system".
- `M_TABLE_LOCK_STATISTICS` does not exist on some releases.

### `check_hana_threads`

Active threads by type and state, and the active/inactive totals.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Active threads by type and state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SERVICE_NAME, THREAD_TYPE, THREAD_STATE, COUNT(*) AS CNT FROM SYS.M_SERVICE_THREADS WHERE IS_ACTIVE = '"'"'TRUE'"'"' GROUP BY SERVICE_NAME, THREAD_TYPE, THREAD_STATE ORDER BY CNT DESC' || echo "SQL_ERROR rc=$?"
echo "=== Active versus inactive thread totals ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT IS_ACTIVE, COUNT(*) AS CNT FROM SYS.M_SERVICE_THREADS GROUP BY IS_ACTIVE' || echo "SQL_ERROR rc=$?"
```

**Read it**
- List active threads only. Idle background threads have run since the start, so a list sorted by duration shows only inactive system threads.
- For detail on a busy system add `SELECT TOP 20 ... WHERE IS_ACTIVE = 'TRUE' ORDER BY DURATION DESC`.

### `check_hana_thread_activity`

Thread summary, active threads and job-worker utilisation.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Thread Summary ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 30 THREAD_TYPE, THREAD_STATE, IS_ACTIVE, COUNT(*) as CNT FROM SYS.M_SERVICE_THREADS GROUP BY THREAD_TYPE, THREAD_STATE, IS_ACTIVE ORDER BY CNT DESC' || echo "SQL_ERROR rc=$?"
echo "=== Active Threads ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 THREAD_ID, THREAD_TYPE, THREAD_STATE, DURATION, CONNECTION_ID, STATEMENT_HASH, LOCK_WAIT_NAME FROM SYS.M_SERVICE_THREADS WHERE IS_ACTIVE = '"'"'TRUE'"'"' ORDER BY DURATION DESC' || echo "SQL_ERROR rc=$?"
echo "=== Job Workers ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, TOTAL_WORKER_COUNT, TOTAL_WORKER_COUNT - FREE_WORKER_COUNT - PARKED_WORKER_COUNT AS ACTIVE_WORKERS, MAX_CONCURRENCY FROM SYS.M_JOBEXECUTORS' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `ACTIVE_WORKER_COUNT` does not exist on some releases (SQL error 260): active workers are `TOTAL_WORKER_COUNT - FREE_WORKER_COUNT - PARKED_WORKER_COUNT`.

### `check_hana_connections`

Real connections with status, type, client host and current statement.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_connections ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 200 CONNECTION_ID, CONNECTION_STATUS, CONNECTION_TYPE, CLIENT_HOST, CLIENT_PID, CREATED_BY, CURRENT_SCHEMA_NAME, CURRENT_STATEMENT_ID FROM SYS.M_CONNECTIONS WHERE CONNECTION_TYPE NOT LIKE '"'"'History%'"'"' ORDER BY CONNECTION_ID' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `M_CONNECTIONS` also holds history rows (`History (local)`, `History (remote)`) with empty status: one system showed 490 history rows next to 19 real connections. The filter `CONNECTION_TYPE NOT LIKE 'History%'` removes them.

### `check_hana_connection_history`

Connection trend from the statistics history and connections by client application.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `4`) (range 1..72): Hours of history

```bash
echo "=== Connection Trend ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 SERVER_TIMESTAMP, HOST, COMMIT_COUNT, SELECT_EXECUTION_COUNT, UPDATE_COUNT, OTHERS_COUNT FROM _SYS_STATISTICS.HOST_CONNECTION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) ORDER BY SERVER_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== By Application ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 CLIENT_APPLICATION, CONNECTION_STATUS, COUNT(*) AS CNT FROM SYS.M_CONNECTIONS WHERE CONNECTION_TYPE NOT LIKE '"'"'History%'"'"' GROUP BY CLIENT_APPLICATION, CONNECTION_STATUS ORDER BY CNT DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- A statistics table such as `HOST_CONNECTION_STATISTICS` can hold no rows. Count the rows overall before you call a statistics table empty for a window, and report "this statistics table has no rows (collection is not producing data)", not "no connections".
- `APPLICATION_NAME` is not a column of `M_CONNECTIONS` on some releases; use `CLIENT_APPLICATION`.

### `check_hana_long_running_statements`

Active statements running longer than a threshold.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `threshold_seconds` (integer, default `5`) (range 1..): Min duration in seconds

```bash
echo "=== check_hana_long_running_statements ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 50 CONNECTION_ID, STATEMENT_ID, STATEMENT_HASH, ROUND(TOTAL_EXECUTION_TIME/1000000, 1) as DURATION_SEC, SUBSTR(STATEMENT_STRING, 1, 300) as SQL_TEXT FROM SYS.M_ACTIVE_STATEMENTS WHERE TOTAL_EXECUTION_TIME > <threshold_seconds>*1000000 ORDER BY TOTAL_EXECUTION_TIME DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `threshold_seconds` is a whole number of 1 or more. "Longer than 30 seconds" becomes `> 30*1000000`.
