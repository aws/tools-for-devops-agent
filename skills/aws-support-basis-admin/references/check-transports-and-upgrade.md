# Transports, SUM and DMO

Use for "the transport is not in production", open customer transports and upgrade or migration progress. The routing and guard rules are in `check-database-checks.md`.

### `check_sum_status`
Reads the Software Update Manager (SUM) directory on the host where SUM runs, normally the primary application server. Run as root. SUM keeps its logs under `/usr/sap/<SAP_SID>/SUM`.
Each file is checked explicitly, so a missing log prints a message instead of looking like a quiet log.
```bash
D=/usr/sap/<SAP_SID>/SUM
if [ ! -d "$D" ]; then echo "SUM_NOT_PRESENT on $(hostname)"; exit 0; fi
echo "=== SUM directory on $(hostname) ==="; ls -ld "$D" "$D/abap" "$D/abap/log" 2>&1 | cut -c1-160
echo "=== newest files in the SUM log directory ==="; ls -lt "$D/abap/log" 2>/dev/null | head -n 12 | cut -c1-160
for f in "$D/abap/log/SAPup.ECO" "$D/abap/log/SAPup_add.log" "$D/abap/log/SUMSTATE.LOG"; do
  echo "=== tail of $f ==="
  if [ -f "$f" ]; then tail -n 50 "$f" | cut -c1-220; else echo "file not found: $f"; fi
done
```
Read it: `SUM_NOT_PRESENT` means SUM is not running on that host. Say that, and do not report "no errors". When SUM is present, report the phase and the last error lines. Paths can differ by SUM version; the directory listing shows the real log names, and you may read the newest one you see. SUM runs only in a planned downtime. Stopping or resuming it is a change; describe it, do not do it. The present-SUM branch (the log tails) has never been run.

### `check_dmo_progress`
Reads the Database Migration Option state files inside the SUM directory. Run as root on the host where SUM runs.
```bash
D=/usr/sap/<SAP_SID>/SUM
if [ ! -d "$D/abap/htdoc" ]; then echo "DMO_NOT_PRESENT on $(hostname)"; exit 0; fi
echo "=== migration status (first 8000 bytes) ==="
if [ -f "$D/abap/htdoc/MIGRATE_DT_STATUS.XML" ]; then head -c 8000 "$D/abap/htdoc/MIGRATE_DT_STATUS.XML"; echo; else echo "file not found: MIGRATE_DT_STATUS.XML"; fi
echo "=== newest migration log (last 50 lines) ==="
L=$(ls -t "$D"/abap/log/MIGRATE_*_LOG.TXT 2>/dev/null | head -n 1)
if [ -n "$L" ]; then tail -n 50 "$L" | cut -c1-220; else echo "no MIGRATE_*_LOG.TXT found"; fi
```
Read it: `DMO_NOT_PRESENT` means DMO is not running on that host. When DMO runs, report the phase, tables migrated, volume transferred and any errors. When DMO runs, report the phase, tables migrated, volume transferred and any error line, with the times from the files.

### `check_transport_status`
Three parts. Part 1 runs on the HANA host that accepts SQL and reads the transport tables. Part 2 runs on the host that mounts the transport directory (often an application or central-services host, not the HANA host). Part 3 is optional and reads one named request.
Parameters: `days_old` (default 30, range 1 to 365), `days_back` (default 7, range 1 to 30), `limit` (default 30, range 1 to 50), `transport_request` (format `<SID>K<digits>`, for example three letters, `K`, six digits).

#### Part 1: transport tables (HANA host that accepts SQL)
The script starts with the SQL guard (`check-database-checks.md`): send it to both HANA hosts in one approval, and use the output of the host that does not print `SQL_REFUSED`.
Modifiable requests are split by owner. The requests delivered with the system are owned by the user `SAP` on some systems; they are shipped content, not customer changes. The hygiene finding is the count of modifiable requests **owned by anyone else** that are older than `<days_old>` days. Check the owner-class section first: if every modifiable request is `SAP_OWNED`, say that there are no customer modifiable requests. Confirm on a customer system that the delivered requests are owned by `SAP` before you rely on the split; if the owner-class section shows a different pattern, report the counts as printed.
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== status meanings from the dictionary (domain TRSTATUS) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT DOMVALUE_L AS CODE, SUBSTR(DDTEXT, 1, 40) AS MEANING FROM <ABAP_SCHEMA>.DD07T WHERE DOMNAME = '"'"'TRSTATUS'"'"' AND DDLANGUAGE = '"'"'E'"'"' AND AS4LOCAL = '"'"'A'"'"' ORDER BY VALPOS' || echo "SQL_ERROR rc=$?"
echo "=== request headers by status ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT LPAD(TRSTATUS, 12) AS TR_STATUS, COUNT(*) AS REQUESTS FROM <ABAP_SCHEMA>.E070 WHERE STRKORR = '"'"''"'"' GROUP BY TRSTATUS ORDER BY TRSTATUS' || echo "SQL_ERROR rc=$?"
echo "=== modifiable requests by owner class ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT CASE WHEN AS4USER = '"'"'SAP'"'"' THEN '"'"'SAP_OWNED'"'"' ELSE '"'"'OTHER_OWNER'"'"' END AS OWNER_CLASS, LPAD(TRSTATUS, 12) AS TR_STATUS, COUNT(*) AS REQUESTS, MIN(AS4DATE) AS OLDEST, MAX(AS4DATE) AS NEWEST FROM <ABAP_SCHEMA>.E070 WHERE STRKORR = '"'"''"'"' AND TRSTATUS IN ('"'"'D'"'"','"'"'L'"'"') GROUP BY CASE WHEN AS4USER = '"'"'SAP'"'"' THEN '"'"'SAP_OWNED'"'"' ELSE '"'"'OTHER_OWNER'"'"' END, TRSTATUS ORDER BY OWNER_CLASS, TR_STATUS' || echo "SQL_ERROR rc=$?"
echo "=== modifiable requests older than <days_old> days, not owned by SAP (oldest first) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> TRKORR, LPAD(TRFUNCTION, 12) AS TR_FUNCTION, LPAD(TRSTATUS, 12) AS TR_STATUS, SUBSTR(AS4USER, 1, 12) AS OWNER, AS4DATE FROM <ABAP_SCHEMA>.E070 WHERE STRKORR = '"'"''"'"' AND TRSTATUS IN ('"'"'D'"'"','"'"'L'"'"') AND AS4USER <> '"'"'SAP'"'"' AND AS4DATE < TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_old>), '"'"'YYYYMMDD'"'"') ORDER BY AS4DATE ASC' || echo "SQL_ERROR rc=$?"
echo "=== released in the last <days_back> day(s), newest first ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP <limit> TRKORR, LPAD(TRFUNCTION, 12) AS TR_FUNCTION, LPAD(TRSTATUS, 12) AS TR_STATUS, SUBSTR(AS4USER, 1, 12) AS OWNER, AS4DATE, AS4TIME FROM <ABAP_SCHEMA>.E070 WHERE STRKORR = '"'"''"'"' AND TRSTATUS IN ('"'"'R'"'"','"'"'N'"'"') AND AS4DATE >= TO_VARCHAR(ADD_DAYS(CURRENT_DATE, -<days_back>), '"'"'YYYYMMDD'"'"') ORDER BY AS4DATE DESC, AS4TIME DESC' || echo "SQL_ERROR rc=$?"
HDBEOF
```
The status letters are `D` modifiable, `L` modifiable and protected, `R` released, `N` released with import protection. Section 1 prints the system's own meanings; if it fails with SQL 258 (`DD07T` not granted), these letters are the documented ones and are **unconfirmed on the system** (`interpretation.md` section 9). `STRKORR = ''` selects request headers (tasks have a parent request).
The not-owned-by-SAP list returned no rows, and nothing was released in the last seven days. Report that as "no modifiable requests owned by anyone else", with the SAP-owned count shown separately.

#### Part 1b: one named request (HANA host that accepts SQL)
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== request and its tasks ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TRKORR, STRKORR, LPAD(TRFUNCTION, 12) AS TR_FUNCTION, LPAD(TRSTATUS, 12) AS TR_STATUS, SUBSTR(AS4USER, 1, 12) AS OWNER, AS4DATE, AS4TIME FROM <ABAP_SCHEMA>.E070 WHERE TRKORR = '"'"'<transport_request>'"'"' OR STRKORR = '"'"'<transport_request>'"'"' ORDER BY TRKORR' || echo "SQL_ERROR rc=$?"
echo "=== description ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TRKORR, SUBSTR(AS4TEXT, 1, 60) AS DESCRIPTION FROM <ABAP_SCHEMA>.E07T WHERE TRKORR = '"'"'<transport_request>'"'"' AND LANGU = '"'"'E'"'"'' || echo "SQL_ERROR rc=$?"
HDBEOF
```
The transport tables hold the request and its release state. **They do not hold the import state in a target system**; that is in the import queue and the transport logs (part 2). Say that a `Released` request is not necessarily imported anywhere.

#### Part 2: transport directory, import queue and logs (host that mounts the transport directory)
The transport directory is found from the profile parameter `DIR_TRANS` and falls back to `/usr/sap/trans`. `ParameterValue DIR_TRANS` returns the path on a line starting with `/`, so the filter below finds it.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
TD=$(sc <SAP_NR> "ParameterValue DIR_TRANS" | grep -E '^/' | head -n 1)
[ -n "$TD" ] || { TD=/usr/sap/trans; echo "DIR_TRANS not read; using $TD"; }
echo "transport directory on $(hostname): $TD"
if [ ! -d "$TD" ]; then echo "TRANSDIR_NOT_FOUND: $TD (the directory may be mounted on another host)"; exit 0; fi
echo "=== directories ==="; ls -ld "$TD" "$TD/log" "$TD/buffer" 2>&1 | cut -c1-160
echo "=== newest transport logs for <SAP_SID> ==="; ls -lt "$TD"/log/*.<SAP_SID> 2>/dev/null | head -n 10 | cut -c1-160
F=$(ls -t "$TD"/log/ALOG*.<SAP_SID> 2>/dev/null | head -n 1)
if [ -n "$F" ]; then echo "=== tail of $F ==="; tail -n 40 "$F" | cut -c1-200; else echo "no ALOG file for <SAP_SID> found"; fi
echo "=== import buffer for <SAP_SID> ==="
if [ -f "$TD/buffer/<SAP_SID>" ]; then echo "entries: $(wc -l < "$TD/buffer/<SAP_SID>")"; head -n 30 "$TD/buffer/<SAP_SID>" | cut -c1-160; else echo "no import buffer file for <SAP_SID>"; fi
echo "=== local import activity log (if the customer's tooling writes one) ==="
if [ -f /tmp/sap_transport_import.log ]; then tail -n 30 /tmp/sap_transport_import.log | cut -c1-200; else echo "No local import log found"; fi
```
Read it:
- No `ALOG` file and no import buffer means no transport was imported through the transport tool: say "none found", not "healthy". Say "none found", not "healthy".
- `ALOG` is the action log and `SLOG` the system log of the transport tool, one file per week, named with the year, week and system. `ALOG` lines show which request was imported or failed and the return code. Read the lines and quote them rather than interpret codes you do not know.
- The import buffer file lists requests waiting for import into `<SAP_SID>`. A long queue with old entries is a finding. An empty or missing file means nothing queued here, or that the queue is on another host.
- `TRANSDIR_NOT_FOUND` means the directory is not on this host. Run the script on the host that mounts it; do not search other hosts blindly.
- `/tmp/sap_transport_import.log` is not an SAP file. Some customer tooling writes import activity there; "No local import log found" is the normal answer.
- Never run `tp`, `R3trans` or an import. Those are changes.
- For request texts, routes and import history over time, use a change-history review.
