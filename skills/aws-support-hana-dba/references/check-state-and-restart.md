# State, process status and restart

Start here. These checks say whether HANA is up, when it started and whether there is a gap in its history.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_state_preamble`

Instance start time, uptime, statistics-history gaps and the server time zone. Run it before any health claim.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== instance start and uptime ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SYSTEM_ID, VERSION, START_TIME, SECONDS_BETWEEN(START_TIME, CURRENT_TIMESTAMP) AS UPTIME_SEC FROM SYS.M_DATABASE' || echo "SQL_ERROR rc=$?"
echo "=== statistics samples in 24h ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) AS SAMPLES_24H, MIN(SERVER_TIMESTAMP) AS FIRST_TS, MAX(SERVER_TIMESTAMP) AS LAST_TS FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -86400)' || echo "SQL_ERROR rc=$?"
echo "=== largest gaps between samples in 24h ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 3 PREV_TS, SERVER_TIMESTAMP, SECONDS_BETWEEN(PREV_TS, SERVER_TIMESTAMP) AS GAP_SEC FROM (SELECT SERVER_TIMESTAMP, LAG(SERVER_TIMESTAMP) OVER (ORDER BY SERVER_TIMESTAMP) AS PREV_TS FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS WHERE SERVER_TIMESTAMP > ADD_SECONDS(CURRENT_TIMESTAMP, -86400)) WHERE PREV_TS IS NOT NULL ORDER BY GAP_SEC DESC' || echo "SQL_ERROR rc=$?"
echo "=== local and UTC time ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT CURRENT_TIMESTAMP AS LOCAL_TS, CURRENT_UTCTIMESTAMP AS UTC_TS FROM DUMMY' || echo "SQL_ERROR rc=$?"
```

**Read it**
- The normal sample interval of the statistics history is about 60 s (a gap of about 77 s is normal). A gap of many minutes means the statistics server was not writing, usually because HANA was down. A gap shows the window of an outage, not its cause.
- Uptime under a few hours means counters, plan cache and memory are not at steady state. Say so in the answer.
- Quote times in UTC. The last section prints local and UTC time so you can confirm the server time zone.

### `check_hana_status`

Are the HANA processes running? `sapcontrol GetProcessList` exit code is the verdict, plus `HDB info`.

**Runs on:** HANA host, shell as root (send on its own, not inside the `<hana_sid>adm` wrapper)

Shell block: check_hana_status
```bash
su - <hana_sid>adm -c "sapcontrol -nr <HANA_NR> -function GetProcessList"; echo "___RC=$?___"
echo "---HDB_INFO---"
su - <hana_sid>adm -c "HDB info" 2>/dev/null || echo "(HDB info unavailable)"
```

**Read it**
- Exit code 3 = GREEN (all running), 2 = YELLOW (some down), 1 or 4 = GRAY or RED (see `triage-playbook.md` section 4). Do not read 4 as an error without reading the process rows.
- A secondary host in log replay can show every process GREEN and still refuse SQL (`-10709`). That is expected, not a defect.

### `check_hana_service_restart`

Current service status and the last instance start. It is not a restart history.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_service_restart ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT S.SERVICE_NAME, S.PORT, S.ACTIVE_STATUS, D.START_TIME AS INSTANCE_START FROM SYS.M_SERVICES S, SYS.M_DATABASE D ORDER BY S.PORT' || echo "SQL_ERROR rc=$?"
```

**Read it**
- `M_SERVICES` has no start-time column on some releases (SQL error 260); the instance start comes from `M_DATABASE.START_TIME`.
- For restart history use the statistics gap in `check_hana_state_preamble`, `check_hana_trace_files`, the OS log and `restart-investigation.md`. Never claim a restart from `M_SERVICES`.

### `check_hana_system_info`

System overview (`M_SYSTEM_OVERVIEW`, section System).

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_system_info ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT NAME, STATUS, VALUE FROM SYS.M_SYSTEM_OVERVIEW WHERE SECTION='"'"'System'"'"'' || echo "SQL_ERROR rc=$?"
```

### `check_hana_tenants`

Tenant databases and their active status. System database only.

**Runs on:** HANA primary, statements as `<hana_sid>adm` (wrap per `run-protocol.md` section 2)

```bash
echo "=== check_hana_tenants ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT DATABASE_NAME, ACTIVE_STATUS FROM SYS.M_DATABASES' || echo "SQL_ERROR rc=$?"
```
