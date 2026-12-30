# Backup, persistence, capacity and alerts

Use for backup and recovery questions, disk and log volume, I/O, licence and HANA alerts.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_backup_status`

Last successful data backup (with age), backup entries by type and state, and log backups in the last 24 hours.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `limit` (integer, default `10`, range 1..50): entries in a newest-N list, when the user asks for one

```bash
echo "=== last successful data backup ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 1 BACKUP_ID, ENTRY_TYPE_NAME, STATE_NAME, SYS_START_TIME, SYS_END_TIME, DAYS_BETWEEN(SYS_START_TIME, CURRENT_TIMESTAMP) AS AGE_DAYS FROM SYS.M_BACKUP_CATALOG WHERE ENTRY_TYPE_NAME IN ('"'"'complete data backup'"'"', '"'"'differential data backup'"'"', '"'"'incremental data backup'"'"', '"'"'data snapshot'"'"') AND STATE_NAME = '"'"'successful'"'"' ORDER BY SYS_START_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== backup entries by type and state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT ENTRY_TYPE_NAME, STATE_NAME, COUNT(*) AS CNT, MAX(SYS_START_TIME) AS LAST_START FROM SYS.M_BACKUP_CATALOG GROUP BY ENTRY_TYPE_NAME, STATE_NAME ORDER BY LAST_START DESC' || echo "SQL_ERROR rc=$?"
echo "=== log backups in last 24h by state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT STATE_NAME, COUNT(*) AS CNT FROM SYS.M_BACKUP_CATALOG WHERE SYS_START_TIME > ADD_SECONDS(CURRENT_TIMESTAMP, -86400) AND ENTRY_TYPE_NAME = '"'"'log backup'"'"' GROUP BY STATE_NAME' || echo "SQL_ERROR rc=$?"
```

**Read it**
- A list of the newest N entries shows only log backups on a system that backs up every few minutes and hides a stale data backup. Always show the last full data backup first.
- Judge recovery from the last successful data backup plus an unbroken log backup chain. Any `failed` or `canceled` state in the last 24 h is a finding. Compare the data backup age with the customer's RPO (defaults in `triage-playbook.md` section 3). This is the HANA backup catalog, not AWS Backup.

### `check_hana_disk_usage`

Disk volumes by type with used percent, and log segments by state.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Disk Usage by Type ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT USAGE_TYPE, ROUND(TOTAL_SIZE/1024/1024/1024, 2) AS TOTAL_GB, ROUND(USED_SIZE/1024/1024/1024, 2) AS USED_GB, ROUND(100.0*USED_SIZE/NULLIF(TOTAL_SIZE,0), 1) AS USED_PCT FROM SYS.M_DISKS' || echo "SQL_ERROR rc=$?"
echo "=== Log Segments ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT STATE, COUNT(*) as SEGMENT_COUNT, ROUND(SUM(TOTAL_SIZE)/1024/1024, 0) as TOTAL_MB FROM SYS.M_LOG_SEGMENTS GROUP BY STATE ORDER BY TOTAL_MB DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `DATA_BACKUP` and `LOG_BACKUP+CATALOG_BACKUP` may be the same filesystem and show the same numbers. Do not add them together.

### `check_hana_redo_log`

Log segment state, log volume used percent and log buffers. A log volume near 100% freezes HANA.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Log Segment Status ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, STATE, COUNT(*) as SEGMENT_COUNT, ROUND(SUM(TOTAL_SIZE)/1024/1024, 1) as TOTAL_MB, ROUND(SUM(USED_SIZE)/1024/1024, 1) as USED_MB FROM SYS.M_LOG_SEGMENTS GROUP BY HOST, PORT, STATE ORDER BY HOST, PORT, STATE' || echo "SQL_ERROR rc=$?"
echo "=== Log Volume Free Space ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT USAGE_TYPE, ROUND(TOTAL_SIZE/1024/1024/1024, 2) as TOTAL_GB, ROUND(USED_SIZE/1024/1024/1024, 2) as USED_GB, ROUND(100.0 * USED_SIZE / NULLIF(TOTAL_SIZE, 0), 1) as USED_PCT FROM SYS.M_DISKS WHERE USAGE_TYPE = '"'"'LOG'"'"'' || echo "SQL_ERROR rc=$?"
echo "=== Log Buffer Status ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, ROUND(BUFFER_SIZE/1024/1024, 1) as BUFFER_MB, BUFFER_COUNT, LOG_MODE FROM SYS.M_LOG_BUFFERS' || echo "SQL_ERROR rc=$?"
```

### `check_hana_savepoints`

Recent savepoints with duration and critical phase, and last-hour statistics.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== Recent Savepoints ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 START_TIME, ROUND(DURATION/1000000, 2) as DURATION_SEC, ROUND(CRITICAL_PHASE_DURATION/1000000, 2) as CRITICAL_SEC, ROUND(CRITICAL_PHASE_WAIT_TIME/1000000, 2) as WAIT_SEC, PURPOSE, ROUND(TOTAL_SIZE/1024/1024, 1) as SIZE_MB, BLOCKING_PHASE_DURATION FROM SYS.M_SAVEPOINTS ORDER BY START_TIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== Stats (Last Hour) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) as TOTAL_COUNT, ROUND(AVG(DURATION)/1000000, 2) as AVG_SEC, ROUND(MAX(DURATION)/1000000, 2) as MAX_SEC, ROUND(AVG(CRITICAL_PHASE_DURATION)/1000000, 2) as AVG_CRITICAL_SEC FROM SYS.M_SAVEPOINTS WHERE START_TIME > ADD_SECONDS(CURRENT_TIMESTAMP, -3600)' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `SNAPSHOT_FOR_REPLICATION` savepoints about every minute show that system replication is configured and active. That is not a replication status check: use `check_hana_replication_status`.

### `check_hana_persistence_history`

The 20 longest savepoints in a window.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours` (integer, default `24`) (range 1..168): Look back N hours

```bash
echo "=== check_hana_persistence_history ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 START_TIME, DURATION/1000000 as DURATION_SEC, ROUND(FLUSHED_SIZE/1024/1024,1) as FLUSHED_MB, CRITICAL_PHASE_DURATION/1000000 as CRITICAL_SEC, PURPOSE FROM SYS.M_SAVEPOINTS WHERE START_TIME > ADD_SECONDS(CURRENT_TIMESTAMP, -<hours>*3600) ORDER BY DURATION DESC' || echo "SQL_ERROR rc=$?"
```

**Read it**
- Savepoint history may only reach back to the current day.

### `check_hana_io_statistics`

Volume I/O totals with average read and write time in microseconds.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_io_statistics ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, TYPE, TOTAL_READS, TOTAL_WRITES, ROUND(TOTAL_READ_SIZE/1024/1024, 0) AS READ_MB, ROUND(TOTAL_WRITE_SIZE/1024/1024, 0) AS WRITE_MB, CASE WHEN TOTAL_READS >= 100 THEN ROUND(TOTAL_READ_TIME/TOTAL_READS, 0) END AS AVG_READ_US, CASE WHEN TOTAL_WRITES >= 100 THEN ROUND(TOTAL_WRITE_TIME/TOTAL_WRITES, 0) END AS AVG_WRITE_US FROM SYS.M_VOLUME_IO_TOTAL_STATISTICS ORDER BY TYPE, PORT' || echo "SQL_ERROR rc=$?"
```

**Read it**
- An average is printed only when there are at least 100 operations; a `?` (null) means "not enough samples". After a restart one read makes an average equal the total and means nothing. Counters are cumulative since the last start: read them with the uptime.

### `check_hana_license_status`

Licence type, expiry, days left, enforcement and validity.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_license_status ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SYSTEM_ID, CASE WHEN PERMANENT = '"'"'TRUE'"'"' THEN '"'"'Permanent'"'"' ELSE '"'"'Temporary'"'"' END AS LICENSE_TYPE, EXPIRATION_DATE, DAYS_BETWEEN(CURRENT_DATE, EXPIRATION_DATE) AS DAYS_LEFT, ENFORCED, VALID FROM SYS.M_LICENSE' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `LICENSE_TYPE` does not exist on some releases (SQL error 260); the type is derived from `PERMANENT`.
- A temporary licence that expires locks the system for everything except installing a new licence. Flag it by days left.

### `check_hana_alerts`

Current alerts from the statistics server (rating 1 information to 4 high).

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_alerts ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 100 ALERT_ID, ALERT_RATING, ALERT_NAME, ALERT_DESCRIPTION, ALERT_TIMESTAMP FROM _SYS_STATISTICS.STATISTICS_CURRENT_ALERTS ORDER BY ALERT_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
```

### `check_hana_alert_history`

Alerts that fired in a window, including auto-cleared ones.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

**Parameters**
- `hours_back` (integer, default `24`, range 1..168): hours to look back

```bash
echo "=== Current alerts (rating >= 2) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT ALERT_TIMESTAMP, ALERT_ID, ALERT_RATING, SUBSTR(ALERT_NAME, 1, 40) AS ALERT_NAME, SUBSTR(ALERT_DETAILS, 1, 120) AS DETAILS FROM _SYS_STATISTICS.STATISTICS_CURRENT_ALERTS WHERE ALERT_RATING >= 2 ORDER BY ALERT_RATING DESC, ALERT_TIMESTAMP DESC' || echo "SQL_ERROR rc=$?"
echo "=== Alert history (including auto-cleared) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT b.ALERT_TIMESTAMP, b.ALERT_ID, SUBSTR(i.ALERT_NAME, 1, 40) AS ALERT_NAME, b.ALERT_RATING, SUBSTR(b.ALERT_DETAILS, 1, 120) AS DETAILS FROM _SYS_STATISTICS.STATISTICS_ALERTS_BASE b LEFT JOIN _SYS_STATISTICS.STATISTICS_ALERT_INFORMATION i ON i.ALERT_ID = b.ALERT_ID WHERE b.ALERT_TIMESTAMP >= ADD_SECONDS(CURRENT_TIMESTAMP, -<hours_back>*3600) AND b.ALERT_RATING >= 2 ORDER BY b.ALERT_TIMESTAMP DESC LIMIT 50' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The alert catalog is deliberately not printed: with 7 days of history it was 80,548 bytes and cut the history. Print `ALERT_ID` and `SUBSTR(ALERT_NAME, 1, 60)` only if the user asks for the list of alert definitions.
- `LIMIT 50` caps the history: if 50 rows come back, say "at least 50". The statistics server writes history for slow-changing alerts about once a day, so a missing daily entry can corroborate that the instance was down (evidence, not proof).
