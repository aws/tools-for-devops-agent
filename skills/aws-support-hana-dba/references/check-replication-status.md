# System replication state

Use to read whether replication is in sync. Failover readiness belongs to the failover and cluster owner.

Every check is defined once, here. Wrap the statements of one or more checks in the wrapper from `run-protocol.md` section 2 and send them as one script (one approval). Replace `<hana_sid>`, `<USERSTORE_KEY>` and every other `<placeholder>` from the connection map first. Validate user-supplied values with `safety-and-validation.md` before they enter a statement.

### `check_hana_replication_status`

Is system replication in sync right now? Live state per service, log-shipping delay, the replication script exit code and the cluster view. It gives no failover go/no-go: that belongs to the failover and cluster owner.

**Runs on:** both HANA hosts for the SQL block (the SQL guard stops the one that refuses SQL); the shell block on the primary

```bash
echo "=== replication per service (M_SERVICE_REPLICATION) ==="
hdbsql -U <USERSTORE_KEY> -j -A 'SELECT HOST, PORT, SUBSTR(SECONDARY_HOST, 1, 30) AS SECONDARY_HOST, SUBSTR(SECONDARY_ACTIVE_STATUS, 1, 8) AS SEC_ACTIVE, SUBSTR(REPLICATION_MODE, 1, 12) AS MODE, SUBSTR(REPLICATION_STATUS, 1, 14) AS STATUS, SUBSTR(REPLICATION_STATUS_DETAILS, 1, 80) AS DETAILS, SUBSTR(SECONDARY_FULLY_RECOVERABLE, 1, 8) AS FULLY_RECOVERABLE, SECONDS_BETWEEN(SHIPPED_LOG_POSITION_TIME, LAST_LOG_POSITION_TIME) AS SHIP_DELAY_SEC, ROUND(BACKLOG_TIME / 1000000, 3) AS BACKLOG_SEC, BACKLOG_SIZE AS BACKLOG_BYTES, ROUND(REPLAY_BACKLOG_TIME / 1000000, 3) AS REPLAY_BACKLOG_SEC, LAST_LOG_POSITION_TIME, SHIPPED_LOG_POSITION_TIME FROM SYS.M_SERVICE_REPLICATION ORDER BY HOST, PORT' || echo "SQL_ERROR rc=$?"
```

Shell block: replication script exit code (run as root on the primary; the exit code carries the state)
```bash
su - <hana_sid>adm -c "python /usr/sap/<HANA_SID>/HDB<HANA_NR>/exe/python_support/systemReplicationStatus.py --sapcontrol=1 > /dev/null 2>&1; echo ___SR_RC=\$?___"
```

**Read it**
- Send the SQL block to both HANA hosts: the SQL guard in the wrapper stops on the host that does not accept SQL. The script runs only where the host is the primary; on a secondary it returns 12 and its output is not the replication state. Read the code from the primary only.
- Exit codes of `systemReplicationStatus.py`: 15 ACTIVE, 14 SYNCING, 13 INITIALIZING, 12 UNKNOWN, 11 ERROR, 10 no system replication on this host. Output containing `command not found`, `no such file` or `traceback` means the script did not run: an execution error, not a state.
- Cluster view (any HANA node, root): `SAPHanaSR-showAttr` from `cluster-read-only.md` section 2. In the `Hosts` table `sync_state` is `SOK` (in sync), `SFAIL` (not in sync) or `PRIM` (primary); in the `Sites` table `srHook` has the same values; `roles` `4:P:...` is primary and `4:S:...` secondary. Some versions have no `srr` column: do not report one that is not there.
- **In sync** only when every service row shows `REPLICATION_STATUS` = `ACTIVE`, the script exit code is 15 and `SAPHanaSR-showAttr` shows `SOK` for the secondary. Say which of the three you read. `SYNCING` or `INITIALIZING` means the secondary is catching up; `ERROR` or `UNKNOWN` means it is not replicating: quote `REPLICATION_STATUS_DETAILS`.
- `SECONDARY_ACTIVE_STATUS` must be `YES` and `SECONDARY_FULLY_RECOVERABLE` `TRUE`; anything else means the secondary could not take over without data loss right now. Report it as a fact, not as a go/no-go.
- `BACKLOG_SEC` and `BACKLOG_BYTES` are log written on the primary but not yet on the secondary; `REPLAY_BACKLOG_SEC` is log received but not yet replayed (`logreplay` mode). Both near 0 is normal for `SYNC`. `SHIP_DELAY_SEC` above 60 s sustained is a warning (a common monitoring default, state it as one).
- The SQL runs on the tenant and lists only tenant services; the SYSTEMDB nameserver (port `3<nr>01`) appears only in the script output. Count services from the script. Time columns are HANA server time.
- If both hosts print `SQL_REFUSED`, or both run the script, stop and hand over to the failover and cluster owner (possible split brain, or both down). Report "replication: in sync / catching up / not in sync" with the evidence, then "failover go/no-go: not assessed by this skill". On SQL error 260 on another release run `check_hana_column_units` for `M_SERVICE_REPLICATION` and drop the missing column.
