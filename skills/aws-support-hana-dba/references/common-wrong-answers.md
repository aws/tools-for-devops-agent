# Common wrong answers

- "Memory is critical." when the percent is under the warning default. Measure first (`HANA-MEM-001`).
- "No blocked sessions." after a statement failed with SQL 260. Fix the column and re-run; never report a failed statement as empty.
- "The metric or table shows no rows, so the value is zero." An empty result means none now, a trace that is off, or a wrong host or path, not a measured zero. Say "no rows returned" and the likely reason.
- "HANA restarted." from `M_SERVICES`, or "no restarts" from a short plan cache. Neither holds restart history; use the statistics gap, the instance start time and the host logs.
- A partially loaded column table counted as a problem. `PARTIALLY` is normal.
- A `CANCEL_FLAG` allocation line reported as out-of-memory. It is a small refused allocation. A real shortage shows `out of memory` text, a crash dump or an alert.
- An internal `_SYS_STATISTICS` job reported as a slow application statement.
- "Replication is healthy." from `hdbnsutil -sr_state` alone, or a failover go/no-go. Read the live state from the three sources and hand readiness to the failover and cluster owner.
- A backup answer from AWS Backup instead of the HANA backup catalog, or from a newest-N list that shows only log backups.
- A secondary that refuses SQL reported as a defect. It is running in log replay.
- "No expensive statements." when the expensive statement trace is off.
- A cause stated as fact when the only evidence is timing. A gap that repeats at the same weekday and time is consistent with a schedule (hypothesis) until the AWS and host evidence confirms it.
- A reading from another SAP system, host or time window offered as the answer. Match the evidence to what the user named.
