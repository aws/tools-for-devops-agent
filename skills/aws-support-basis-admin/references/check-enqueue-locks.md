# Enqueue locks

Use for "a user cannot change a document" and stuck locks. Read the node where the enqueue server runs. Never remove a lock: name the owner and age.

### `check_sap_enqueue_server`, `check_sap_locks`
In a cluster the enqueue server runs on one node at a time. Both nodes have an instance directory for the central-services instance, so read the process list first and run the lock table only where `enq_server` is GREEN (`check_sap_first_look_all_hosts` does this for every node). Run on the host of the ASCS instance (`<ASCS_NR>`). If it prints `FAIL:` there, run the same script on the other central-services host, then on an application server.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <ASCS_NR> EnqGetLockTable); RC=$?
printf '%s\n' "$OUT" | cut -c1-220 | head -n 100
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
printf '%s\n' "$OUT" | awk -F', *' '/^lock_name,/ {for (i=1;i<=NF;i++) {if ($i=="user") u=i}; h=1; next} h && u && NF>=u {n++; c[$u]++} END {print "SUMMARY locks=" n+0; for (k in c) print "  by user", k, c[k]}' | sort | head -n 25
```
Read it:
- A node whose enqueue server runs and holds no locks answers `OK` with only the header (columns `lock_name, lock_arg, lock_mode, owner, owner_vb, use_count_owner, use_count_owner_vb, client, user, transaction, object, backup`) and `SUMMARY locks=0`. That is a valid "none now", but only because the enqueue server answered. The other node answered `FAIL: IAdministration.getLocks failed: Error` (exit 1) because its enqueue server was stopped; that is expected, not an outage (`interpretation.md` section 2).
- A `FAIL:` on **every** node means the enqueue server is not reachable, which is the finding.
- Report lock count, oldest owner and the objects involved. The `lock_arg` column holds table names and key values; summarise it. The lock summary was run only on an empty table.
- In a standard ENSA2 setup the active node holds the lock table and the other node holds a replica process (the enqueue replicator). Read the active node. Which host that is can change: the host tagged ERS can hold the running enqueue server.
- Never remove a lock (`EnqRemoveLocks`). Name the owner and let Basis decide.

### `check_sap_table_locks_detail`
`<table_name>` is one table name in capitals (validated in `edge-cases.md`). Step 1 runs on the node where the enqueue server runs, steps 2 and 3 on the HANA host that accepts SQL (`check-database-checks.md`, the SQL guard).
Step 1, enqueue entries that mention the table:
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <ASCS_NR> EnqGetLockTable); RC=$?
printf '%s\n' "$OUT" | awk '/^(OK|FAIL)/ || /^lock_name,/' | cut -c1-200
printf '%s\n' "$OUT" | grep -i -F -- '<table_name>' | cut -c1-220 | head -n 40
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Steps 2 and 3, database locks on that table, as one script on the HANA host that accepts SQL (name both HANA instance ids; the SQL guard stops the one that refuses SQL). `SYS.M_OBJECT_LOCKS` has `OBJECT_NAME` (not `TABLE_NAME`) on some releases, so step 3 matches the exact name:
```bash
su - <hana_sid>adm << 'HDBEOF' 2>&1 | head -c 22000
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT 1 FROM DUMMY' >/dev/null 2>&1 || { echo "SQL_REFUSED on $(hostname): not accepting SQL (replication secondary, SQL port closed or key not valid for this host); use the other HANA host"; exit 0; }
echo "=== record locks on <table_name> ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 HOST, PORT, LOCK_OWNER_TRANSACTION_ID, SCHEMA_NAME, TABLE_NAME, LOCK_MODE, ACQUIRED_TIME FROM SYS.M_RECORD_LOCKS WHERE TABLE_NAME = '"'"'<table_name>'"'"' ORDER BY ACQUIRED_TIME' || echo "SQL_ERROR rc=$?"
echo "=== object locks on <table_name> ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT TOP 20 LOCK_OWNER_TRANSACTION_ID, SCHEMA_NAME, OBJECT_NAME, OBJECT_TYPE, LOCK_MODE FROM SYS.M_OBJECT_LOCKS WHERE OBJECT_NAME = '"'"'<table_name>'"'"'' || echo "SQL_ERROR rc=$?"
HDBEOF
```
`ACQUIRED_TIME` is not confirmed for the object-lock view: add it only after the column probe shows it. `release-facts.md` lists the `OBJECT_NAME` and `TABLE_NAME` alternatives for this view.
Read it: an enqueue lock is an application-level lock held by SAP; a record or object lock is held by the database for a transaction. A table can show one without the other. An empty result for both is "no locks on that table now".
