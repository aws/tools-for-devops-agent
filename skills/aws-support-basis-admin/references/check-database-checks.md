# Database-side checks: routing, the SQL guard, the schema probe and the first look

The ABAP tables live in HANA. These scripts read them with `SELECT` statements as `<hana_sid>adm`, so no RFC connection and no RFC user are needed. This chapter holds the rules that apply to every ABAP-table script, then the schema probe, the database first look and the size by schema.

One definition per check. These read the ABAP schema in HANA with `SELECT` statements, so no RFC connection and no RFC user is needed. Run each block as one SSM script as described in `run-protocol.md` (Pattern A) on the **HANA host that accepts SQL**. Replace every `<placeholder>` first (`routing.md`). Use a short `Comment` such as `basis 7`.

Statements that returned rows or an empty result: the schema, client and column probe, job counts by status, canceled, active and ready jobs, spool, pending update requests (including `VBSTATE`), batch input, workflow, RFC destinations by type, tRFC and qRFC states and error lists, IDoc counts by direction and status, IDoc backlog, ALE, schema sizes and the transport statements (see `check-database-checks.md`). Each statement was checked for quoting, balanced parentheses and `SELECT` only. If a statement fails with SQL error 259 or 260, run the probe, say what you substituted and re-run.

The three decode sections (`DD07T` for job and transport status, `TEDS2` for IDoc status) fail with **SQL error 258** when the monitoring user lacks the grants. The other sections of the same script still run. The other sections of the same script still ran. Report the status letters as documented (`interpretation.md` section 9), say they are unconfirmed on the system, and give the DBA the three grants in the README (read-only database user).

### Routing and the SQL guard (every script starts with it)
The HANA primary can change (takeover, or a restart of the old primary), and the connection map can name the wrong host. The mapped primary can refuse every statement with `-10709 Connection refused` while its HANA processes are GREEN: it is then a secondary, and the other host is the primary and accepts SQL. So:
- **Name both HANA instance ids in `InstanceIds`** in one approval. The host that does not accept SQL prints one `SQL_REFUSED` line and stops; the other host runs the script. Use the output of the host that did not print `SQL_REFUSED`, and say which host answered.
- Or read the replication role first (`routing.md`, "Find the current HSR primary") and name only the primary.
If both hosts print `SQL_REFUSED`, or both run the script, stop and hand over to the failover and cluster owner (possible split brain or both down). A key that is not valid on a host also prints `SQL_REFUSED`; the text says so.

The guard is the first two lines inside every here-document below, written out in each script so a script can be sent on its own:
```
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
```

Rules that apply to every block:
- Dates in ABAP columns are `YYYYMMDD` and times `HHMMSS` in the SAP system time zone. `CURRENT_DATE` is the database server's date. Windows are whole days, so a few hours of zone difference does not change the result; say so when it could.
- `<days_back>` is a whole number from 1 to 30 (default 1; 7 for workflow). `<limit>` is 1 to 50 (default 30). A request outside the range is clamped and you say so.
- Wide text columns are cut with `SUBSTR` because `hdbsql -A` pads every column to its declared width. Keep them.
- `hdbsql -A` prints a header no wider than the longest value, so a one-letter status column prints as `S`. The short code columns are therefore left-padded (`LPAD(STATUS, 12) AS JOB_STATUS`). Keep the `LPAD`. If a header is still cut, read the column from the `SELECT` text.
- Never select `RFCDES-RFCOPTIONS`, user master tables (`USR02`, `USH02`) or any column that holds a password or logon data.
- A table that exists but has no rows is a finding about the system ("no update requests pending"), not a failed check. A statement that prints neither rows nor a `rows selected` line failed.
- Status letters and codes are decoded from the system's own dictionary tables in the same script wherever possible. If a decode result contradicts a letter used in a statement below, trust the decode, stop, and say so. If the decode failed with 258, use the documented letters and say they are unconfirmed.

### `abap_probe` (run once per system, before the first check)
Confirms the schema, lists clients and shows the columns of one table. Replace `<probe_table>` with the table you are about to use (capitals, validated as a table name). Send it to both HANA hosts.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== ABAP schema candidates ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SCHEMA_NAME FROM SYS.SCHEMAS WHERE SCHEMA_NAME LIKE '"'"'SAP%'"'"' ORDER BY SCHEMA_NAME' || echo "SQL_ERROR rc=$?"
echo "=== clients in the ABAP schema (T000) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(MANDT, 8) AS CLIENT, SUBSTR(MTEXT, 1, 30) AS CLIENT_TEXT, LPAD(CCCATEGORY, 16) AS CLIENT_CATEGORY FROM <ABAP_SCHEMA>.T000 ORDER BY MANDT' || echo "SQL_ERROR rc=$?"
echo "=== columns of <probe_table> ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(COLUMN_NAME, 1, 30) AS COLUMN_NAME, DATA_TYPE_NAME, LENGTH FROM SYS.TABLE_COLUMNS WHERE SCHEMA_NAME = '"'"'<ABAP_SCHEMA>'"'"' AND TABLE_NAME = '"'"'<probe_table>'"'"' ORDER BY POSITION' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: `SAPHANADB` is the usual ABAP schema on current releases; older systems often use `SAP<SID>`. The `SAP%` list can also hold HANA runtime and tool schemas (`SAPDBCTRL`, `SAPESH_RT_...`, `SAPS4H_RT_...`, `SAP_XS_...` and others): a list with several schemas is normal, so pick the one the map records, not the first. `T000` lists the clients; a system can have only client `000`. A user without `CATALOG READ` cannot read `SYS.TABLE_COLUMNS` (error 258); then use the README (read-only database user).

### `check_sap_database_consistency`
This is not a consistency check. It reports disk size per schema. A real consistency check is a DBA task (`aws-support-hana-dba`). It needs the `MONITORING` privilege.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== disk size by schema ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 15 SCHEMA_NAME, ROUND(SUM(DISK_SIZE)/1024/1024/1024, 2) AS DISK_GB, COUNT(*) AS TABLES FROM SYS.M_TABLE_PERSISTENCE_STATISTICS GROUP BY SCHEMA_NAME ORDER BY DISK_GB DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: the ABAP schema is normally the largest. Growth is judged by two readings at different times; one reading is a size, not a trend. The statement took about 2.6 seconds.

### `abap_first_look` (one approval for a Basis first look at the database side)
Counts only, no row details. Name both HANA instance ids; the guard makes the secondary print `SQL_REFUSED`.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== pending update requests ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) AS PENDING_UPDATES, MIN(VBDATE) AS OLDEST_DATE FROM <ABAP_SCHEMA>.VBHDR' || echo "SQL_ERROR rc=$?"
echo "=== jobs by status started in the last <days_back> day(s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(STATUS, 12) AS JOB_STATUS, COUNT(*) AS CNT FROM <ABAP_SCHEMA>.TBTCO WHERE STRTDATE >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') GROUP BY STATUS ORDER BY STATUS' || echo "SQL_ERROR rc=$?"
echo "=== tRFC calls by state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT ARFCSTATE, COUNT(*) AS LUWS, MIN(ARFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.ARFCSSTATE GROUP BY ARFCSTATE ORDER BY LUWS DESC' || echo "SQL_ERROR rc=$?"
echo "=== IDoc errors and backlog ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(STATUS, 12) AS IDOC_STATUS, COUNT(*) AS IDOCS, MIN(CREDAT) AS OLDEST FROM <ABAP_SCHEMA>.EDIDC WHERE STATUS IN ('"'"'02'"'"','"'"'04'"'"','"'"'05'"'"','"'"'07'"'"','"'"'09'"'"','"'"'11'"'"','"'"'20'"'"','"'"'23'"'"','"'"'26'"'"','"'"'29'"'"','"'"'31'"'"','"'"'34'"'"','"'"'37'"'"','"'"'40'"'"', '"'"'51'"'"','"'"'54'"'"','"'"'56'"'"','"'"'60'"'"','"'"'61'"'"','"'"'63'"'"','"'"'65'"'"','"'"'68'"'"', '"'"'30'"'"','"'"'64'"'"','"'"'66'"'"') GROUP BY STATUS ORDER BY STATUS' || echo "SQL_ERROR rc=$?"
echo "=== work items in error, last 7 days ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) AS ERROR_ITEMS FROM <ABAP_SCHEMA>.SWWWIHEAD WHERE WI_STAT = '"'"'ERROR'"'"' AND WI_CD >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -7), '"'"'YYYYMMDD'"'"')' || echo "SQL_ERROR rc=$?"
echo "=== spool requests ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) AS SPOOL_REQUESTS FROM <ABAP_SCHEMA>.TSP01' || echo "SQL_ERROR rc=$?"
HDBEOF
```
