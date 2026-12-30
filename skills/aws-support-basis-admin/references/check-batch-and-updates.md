# Background jobs, spool, update records, batch input and workflow

Use for "jobs are not running", "documents are not being saved" and stuck work items. The routing and guard rules are in `check-database-checks.md`.

### `check_background_jobs`
Parameters: `job_status` (one letter or empty), `job_name` (a prefix, optional), `days_back`, `limit`. Run all five sections when `job_status` is empty. With a `job_name`, add `AND JOBNAME LIKE '<job_name>%'` to sections 3 to 5.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== status meanings from the dictionary (domain BTCSTATUS) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT DOMVALUE_L AS CODE, SUBSTR(DDTEXT, 1, 30) AS MEANING FROM <ABAP_SCHEMA>.DD07T WHERE DOMNAME = '"'"'BTCSTATUS'"'"' AND DDLANGUAGE = '"'"'E'"'"' AND AS4LOCAL = '"'"'A'"'"' ORDER BY VALPOS' || echo "SQL_ERROR rc=$?"
echo "=== job count by status, started in the last <days_back> day(s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(STATUS, 12) AS JOB_STATUS, COUNT(*) AS CNT FROM <ABAP_SCHEMA>.TBTCO WHERE STRTDATE >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') GROUP BY STATUS ORDER BY STATUS' || echo "SQL_ERROR rc=$?"
echo "=== canceled (A) jobs in the window, newest first ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(JOBNAME, 1, 32) AS JOBNAME, JOBCOUNT, SUBSTR(SDLUNAME, 1, 12) AS SCHEDULED_BY, STRTDATE, STRTTIME, ENDDATE, ENDTIME FROM <ABAP_SCHEMA>.TBTCO WHERE STATUS = '"'"'A'"'"' AND ENDDATE >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') ORDER BY ENDDATE DESC, ENDTIME DESC' || echo "SQL_ERROR rc=$?"
echo "=== active (R) jobs, longest first ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(JOBNAME, 1, 32) AS JOBNAME, JOBCOUNT, STRTDATE, STRTTIME, ROUND(SECONDS_BETWEEN(TO_TIMESTAMP(STRTDATE || STRTTIME, '"'"'YYYYMMDDHH24MISS'"'"'), CURRENT_TIMESTAMP)/60, 0) AS RUN_MIN FROM <ABAP_SCHEMA>.TBTCO WHERE STATUS = '"'"'R'"'"' AND STRTDATE <> '"'"'00000000'"'"' ORDER BY STRTDATE, STRTTIME' || echo "SQL_ERROR rc=$?"
echo "=== ready (Y) jobs waiting for a batch work process ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(JOBNAME, 1, 32) AS JOBNAME, JOBCOUNT, SDLSTRTDT, SDLSTRTTM FROM <ABAP_SCHEMA>.TBTCO WHERE STATUS = '"'"'Y'"'"' ORDER BY SDLSTRTDT, SDLSTRTTM' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Variant, the job list for one status letter and an optional name prefix (`job_status` A, F, R, S, P or Y; with no prefix use an empty string, which matches every name).
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== jobs with status <job_status>, name starting with <job_name>, newest first ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(JOBNAME, 1, 32) AS JOBNAME, JOBCOUNT, LPAD(STATUS, 12) AS JOB_STATUS, SUBSTR(SDLUNAME, 1, 12) AS SCHEDULED_BY, STRTDATE, STRTTIME, ENDDATE, ENDTIME FROM <ABAP_SCHEMA>.TBTCO WHERE STATUS = '"'"'<job_status>'"'"' AND JOBNAME LIKE '"'"'<job_name>%'"'"' ORDER BY STRTDATE DESC, STRTTIME DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it:
- The first section prints what each status letter means on this system. It failed with SQL 258 on some systems (`DD07T` not granted). The letters used in the other sections (`A` canceled, `R` active, `Y` ready) are the ones SAP documents for domain `BTCSTATUS` (`P` scheduled, `S` released, `Y` ready, `R` active, `F` finished, `A` canceled, `Z` put active). Confirm them against section 1 when it prints; when it does not, say they are unconfirmed on the system.
- A canceled job at an instance start is worth reading; name the job and its time, and do not guess the reason.
- `RUN_MIN` mixes the SAP system time with the database time, so treat it as approximate (a zone difference shifts it by whole hours). Compare it with the job's usual runtime if the user knows it.
- Ready jobs older than a few minutes mean no free batch work process or a stopped batch server. Cross-check `check_sap_work_processes` for the `BTC` count.
- With no status given the statement does not filter on status.
- Job names and scheduling users can be customer data; summarise them.

### `check_spool_requests`
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== spool requests by final flag ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(RQFINAL, 12) AS FINAL_FLAG, COUNT(*) AS REQUESTS, MIN(RQIDENT) AS LOWEST_ID, MAX(RQIDENT) AS HIGHEST_ID FROM <ABAP_SCHEMA>.TSP01 GROUP BY RQFINAL' || echo "SQL_ERROR rc=$?"
echo "=== oldest <limit> spool requests ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> RQIDENT, SUBSTR(RQOWNER, 1, 12) AS OWNER, SUBSTR(RQTITLE, 1, 40) AS TITLE, RQCRETIME, LPAD(RQFINAL, 12) AS FINAL_FLAG FROM <ABAP_SCHEMA>.TSP01 ORDER BY RQIDENT ASC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Variant, one value of the final flag (filtering `RQFINAL = '<status>'`; `<status>` is one character; read the values present in section 1 first).
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== spool requests with RQFINAL = <status> ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> RQIDENT, SUBSTR(RQOWNER, 1, 12) AS OWNER, SUBSTR(RQTITLE, 1, 40) AS TITLE, RQCRETIME, LPAD(RQFINAL, 12) AS FINAL_FLAG FROM <ABAP_SCHEMA>.TSP01 WHERE RQFINAL = '"'"'<status>'"'"' ORDER BY RQCRETIME DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: a large and growing count with old ids points to missing spool cleanup (the standard housekeeping job) or a stuck output device. Spool requests also consume database and file space. Output requests (`TSP02`) and their error state are not read here; say so. Titles and owners are customer data; summarise.

### `check_sap_update_records` and `check_sap_update_failures` (one script)
The update header table holds only update requests that have not been processed to completion. In a healthy system it is empty or holds a handful of very recent rows. The `VBSTATE` column is read in the third section; it is a small integer (see the probe) and the meaning of its values is not confirmed, so print the numbers and do not decode them.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== pending update requests ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT COUNT(*) AS PENDING_UPDATES, MIN(VBDATE) AS OLDEST_DATE, MAX(VBDATE) AS NEWEST_DATE FROM <ABAP_SCHEMA>.VBHDR' || echo "SQL_ERROR rc=$?"
echo "=== oldest <limit> pending update requests ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> VBKEY, SUBSTR(VBUSR, 1, 12) AS UPDATE_USER, VBTCODE, SUBSTR(VBREPORT, 1, 30) AS REPORT, VBDATE FROM <ABAP_SCHEMA>.VBHDR ORDER BY VBDATE ASC' || echo "SQL_ERROR rc=$?"
echo "=== update requests with the VBSTATE column (newest <limit>) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> VBKEY, SUBSTR(VBUSR, 1, 12) AS UPDATE_USER, VBTCODE, VBSTATE, VBDATE FROM <ABAP_SCHEMA>.VBHDR ORDER BY VBDATE DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: zero rows is the healthy answer ("none pending now"; the minimum and maximum date print as `?` when there are no rows, which is normal). Rows with a date before today, or many rows from the same few minutes, are the finding. `VBDATE` holds date and time (14 characters). Failed updates mean business documents were not saved. Look in the system log for `R0R` (update deactivated after a system error) and `R0Z` (update dispatch info reset); `interpretation.md` explains both. Report the oldest date, the count, the transaction codes involved and the owner (SAP Basis for the update system, the functional team for the documents). Reactivating the update is a change: describe it, do not do it. If the `VBSTATE` statement fails with SQL error 260 on another release, run `abap_probe` with `<probe_table>` = `VBHDR`, say the column does not exist there, and rely on the statements above.

### `check_sap_batch_input_status`
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== batch input sessions by state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(QSTATE, 12) AS BATCH_STATE, COUNT(*) AS SESSIONS, MIN(CREDATE) AS OLDEST FROM <ABAP_SCHEMA>.APQI GROUP BY QSTATE ORDER BY SESSIONS DESC' || echo "SQL_ERROR rc=$?"
echo "=== newest <limit> sessions ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(GROUPID, 1, 20) AS GROUPID, SUBSTR(CREATOR, 1, 12) AS CREATOR, CREDATE, CRETIME, LPAD(QSTATE, 12) AS BATCH_STATE, SUBSTR(PROGID, 1, 30) AS PROGID FROM <ABAP_SCHEMA>.APQI ORDER BY CREDATE DESC, CRETIME DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: report the state codes as they appear and ask the user what they mean on their system if the dictionary does not say; do not guess them. Old sessions in an error state point to a failed data load.

### `check_sap_workflow_errors`
`<days_back>` defaults to 7.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== work items by status, created in the last <days_back> day(s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT WI_STAT, COUNT(*) AS ITEMS, MIN(WI_CD) AS OLDEST FROM <ABAP_SCHEMA>.SWWWIHEAD WHERE WI_CD >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') GROUP BY WI_STAT ORDER BY ITEMS DESC' || echo "SQL_ERROR rc=$?"
echo "=== oldest work items in status ERROR ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> WI_ID, WI_TYPE, WI_STAT, WI_CD, WI_CT FROM <ABAP_SCHEMA>.SWWWIHEAD WHERE WI_STAT = '"'"'ERROR'"'"' AND WI_CD >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') ORDER BY WI_CD ASC, WI_CT ASC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: `ERROR` is the failed state. `STARTED` and `WAITING` are normal for long-running processes and approvals; report their counts and age only.
