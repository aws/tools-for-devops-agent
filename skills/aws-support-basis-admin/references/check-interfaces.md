# Interfaces: RFC, qRFC, IDoc and ALE

Use for stuck messages and missing documents. These tables show what is stuck, not whether a partner is reachable: a connection test (SM59) is not possible read-only. The routing and guard rules are in `check-database-checks.md`.

### `check_rfc_connections`
Lists destination names and types. It does **not** test a connection: availability needs a connection test (SM59), which is not possible read-only. Never select `RFCOPTIONS`; it can hold host names and logon user names. If the database user has no grant on `RFCDES` (see the README (read-only database user)), report "not available: no grant". If the connection map records an `rfc_view` (a view with only `RFCDEST` and `RFCTYPE`), select from it instead of `<ABAP_SCHEMA>.RFCDES`.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== destinations by type ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(RFCTYPE, 12) AS RFC_TYPE, COUNT(*) AS DESTINATIONS FROM <ABAP_SCHEMA>.RFCDES GROUP BY RFCTYPE ORDER BY DESTINATIONS DESC' || echo "SQL_ERROR rc=$?"
echo "=== destination names ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 200 SUBSTR(RFCDEST, 1, 40) AS RFCDEST, LPAD(RFCTYPE, 12) AS RFC_TYPE FROM <ABAP_SCHEMA>.RFCDES ORDER BY RFCDEST' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: type `3` is an ABAP connection, `T` a TCP/IP connection, `G` an HTTP connection to an external server, `H` an HTTP connection to an ABAP system, `I` internal, `L` logical, `X` ABAP driver (SM59 types). When a type is not in the list above (for example `W`), say that it was not decoded. Say that a count of destinations is configuration, not health. Destination names can reveal partner systems; summarise them. The type counts ran; the names list did not.

### `check_sap_rfc_errors` and `check_sap_qrfc_luw_errors` (one script)
`check_sap_qrfc_luw_errors` is sections 1 and 2 (tRFC). `check_sap_rfc_errors` is all five sections.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== 1. tRFC calls by state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT ARFCSTATE, COUNT(*) AS LUWS, MIN(ARFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.ARFCSSTATE GROUP BY ARFCSTATE ORDER BY LUWS DESC' || echo "SQL_ERROR rc=$?"
echo "=== 2. tRFC calls in an error state, by destination ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(ARFCDEST, 1, 30) AS DESTINATION, ARFCSTATE, COUNT(*) AS LUWS, MIN(ARFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.ARFCSSTATE WHERE ARFCSTATE IN ('"'"'SYSFAIL'"'"','"'"'CPICERR'"'"','"'"'RETRY'"'"') GROUP BY ARFCDEST, ARFCSTATE ORDER BY LUWS DESC' || echo "SQL_ERROR rc=$?"
echo "=== 3. outbound qRFC entries by state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT QSTATE, COUNT(*) AS ENTRIES, MIN(QRFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.TRFCQOUT GROUP BY QSTATE ORDER BY ENTRIES DESC' || echo "SQL_ERROR rc=$?"
echo "=== 4. outbound qRFC queues in an error or stopped state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(QNAME, 1, 30) AS QUEUE, QSTATE, COUNT(*) AS ENTRIES, MIN(QRFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.TRFCQOUT WHERE QSTATE IN ('"'"'SYSFAIL'"'"','"'"'CPICERR'"'"','"'"'STOP'"'"','"'"'NOSEND'"'"','"'"'NOSENDS'"'"','"'"'WAITSTOP'"'"','"'"'ARETRY'"'"') GROUP BY QNAME, QSTATE ORDER BY ENTRIES DESC' || echo "SQL_ERROR rc=$?"
echo "=== 5. inbound qRFC queues in an error or stopped state ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> SUBSTR(QNAME, 1, 30) AS QUEUE, QSTATE, COUNT(*) AS ENTRIES, MIN(QRFCDATUM) AS OLDEST FROM <ABAP_SCHEMA>.TRFCQIN WHERE QSTATE IN ('"'"'SYSFAIL'"'"','"'"'CPICERR'"'"','"'"'STOP'"'"','"'"'NOSEND'"'"','"'"'NOSENDS'"'"','"'"'WAITSTOP'"'"','"'"'ARETRY'"'"') GROUP BY QNAME, QSTATE ORDER BY ENTRIES DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: stuck entries mean documents are not reaching the partner. Report count, oldest date and destination or queue. Entries in `SYSFAIL` or `CPICERR` need a person to look at the destination; do not retry or delete them. The `ARFCSTATE` letters are the ones the statements use; section 1 shows every state present, so read them there.

### `check_sap_idoc_errors`
`<days_back>` is a whole number of days. Convert hours to whole days, rounding up.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== IDoc status texts for the codes used below ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(STATUS, 12) AS IDOC_STATUS, SUBSTR(DESCRP, 1, 50) AS MEANING FROM <ABAP_SCHEMA>.TEDS2 WHERE LANGUA = '"'"'E'"'"' AND STATUS IN ('"'"'02'"'"','"'"'04'"'"','"'"'05'"'"','"'"'07'"'"','"'"'09'"'"','"'"'11'"'"','"'"'20'"'"','"'"'23'"'"','"'"'26'"'"','"'"'29'"'"','"'"'31'"'"','"'"'34'"'"','"'"'37'"'"','"'"'40'"'"', '"'"'51'"'"','"'"'54'"'"','"'"'56'"'"','"'"'60'"'"','"'"'61'"'"','"'"'63'"'"','"'"'65'"'"','"'"'68'"'"', '"'"'30'"'"','"'"'64'"'"','"'"'66'"'"') ORDER BY STATUS' || echo "SQL_ERROR rc=$?"
echo "=== IDocs by direction and status, created in the last <days_back> day(s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(DIRECT, 12) AS DIRECTION, LPAD(STATUS, 12) AS IDOC_STATUS, COUNT(*) AS IDOCS, MIN(CREDAT) AS OLDEST FROM <ABAP_SCHEMA>.EDIDC WHERE CREDAT >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') GROUP BY DIRECT, STATUS ORDER BY DIRECT, STATUS' || echo "SQL_ERROR rc=$?"
echo "=== newest IDocs in an error status ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> DOCNUM, LPAD(DIRECT, 12) AS DIRECTION, LPAD(STATUS, 12) AS IDOC_STATUS, SUBSTR(MESTYP, 1, 20) AS MESTYP, SUBSTR(IDOCTP, 1, 20) AS IDOCTP, SUBSTR(SNDPRN, 1, 12) AS SENDER, SUBSTR(RCVPRN, 1, 12) AS RECEIVER, CREDAT, CRETIM FROM <ABAP_SCHEMA>.EDIDC WHERE STATUS IN ('"'"'02'"'"','"'"'04'"'"','"'"'05'"'"','"'"'07'"'"','"'"'09'"'"','"'"'11'"'"','"'"'20'"'"','"'"'23'"'"','"'"'26'"'"','"'"'29'"'"','"'"'31'"'"','"'"'34'"'"','"'"'37'"'"','"'"'40'"'"', '"'"'51'"'"','"'"'54'"'"','"'"'56'"'"','"'"'60'"'"','"'"'61'"'"','"'"'63'"'"','"'"'65'"'"','"'"'68'"'"') AND CREDAT >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') ORDER BY CREDAT DESC, CRETIM DESC' || echo "SQL_ERROR rc=$?"
echo "=== backlog: ready for dispatch or for the application, or waiting for a predecessor ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(STATUS, 12) AS IDOC_STATUS, COUNT(*) AS IDOCS, MIN(CREDAT) AS OLDEST FROM <ABAP_SCHEMA>.EDIDC WHERE STATUS IN ('"'"'30'"'"','"'"'64'"'"','"'"'66'"'"') GROUP BY STATUS ORDER BY STATUS' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it:
- Error statuses used: outbound `02 04 05 07 09 11 20 23 26 29 31 34 37 40`, inbound `51 54 56 60 61 63 65 68`. `61` is a warning (processing despite syntax error); report it separately from the errors. Backlog statuses: `30` ready for dispatch, `64` ready to be passed to the application, `66` waiting for a predecessor. These come from the SAP IDoc status list (WE47); section 1 prints the system's own texts so you can check them. If it fails with SQL 258 (`TEDS2` not granted), the texts are unconfirmed. `63` is "error passing IDoc to application" and `61` is "processing despite syntax error", which is a warning.
- `DIRECT` is `1` for outbound and `2` for inbound IDocs.
- Report counts by status with the oldest date, the message types affected and the partner numbers. A backlog that is old is worse than a few fresh errors.

### `check_sap_ale_distribution`
The statuses `51 56 61 63 65 29 40` are counted over the window, plus the two backlog statuses `30` (ready for dispatch) and `66` (waiting for a predecessor). `29` and `65` are errors in the ALE service, `40` means the application document was not created in the receiving system, `51`, `56`, `63` are inbound errors and `61` is a warning.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== ALE distribution problems by message type, created in the last <days_back> day(s) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT SUBSTR(MESTYP, 1, 20) AS MESTYP, LPAD(DIRECT, 12) AS DIRECTION, LPAD(STATUS, 12) AS IDOC_STATUS, COUNT(*) AS IDOCS, MIN(CREDAT) AS OLDEST FROM <ABAP_SCHEMA>.EDIDC WHERE STATUS IN ('"'"'51'"'"','"'"'56'"'"','"'"'61'"'"','"'"'63'"'"','"'"'65'"'"','"'"'29'"'"','"'"'40'"'"','"'"'30'"'"','"'"'66'"'"') AND CREDAT >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') GROUP BY MESTYP, DIRECT, STATUS ORDER BY IDOCS DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
Read it: failed ALE distribution means master or transactional data is out of step between systems. Say which message types, in which direction, since when.
