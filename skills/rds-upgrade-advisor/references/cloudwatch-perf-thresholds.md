# CloudWatch Performance-Risk Thresholds (MySQL / Aurora MySQL upgrade)

Read 7-day `AWS/RDS` metrics for each `available` database (1-hour period) and flag
a risk ONLY where a threshold below is exceeded. Never make a performance claim
without metric evidence. Include the measured value and the threshold in the
output so it can be compared post-upgrade.

| Metric | Stat | Threshold | Risk | Why it matters for the upgrade |
|---|---|---|---|---|
| `CPUUtilization` | avg | > 70% | HIGH | Limited headroom — the upgrade process + new 8.4 defaults add load. Schedule off-peak. |
| `ReadIOPS` | avg | > 10,000 | MEDIUM | `innodb_io_capacity` default changes 200 -> 10000 in 8.4; may cause an I/O burst. Pin the old value in the target parameter group. |
| `FreeableMemory` | avg | < 10% of the instance class's memory | HIGH | Little memory headroom for the upgrade's data-dictionary migration and for the new 8.4 defaults. Consider a temporary instance-class scale-up for the window; review `temptable_use_mmap` / `temptable_max_mmap` if temp tables are heavy. |
| `DatabaseConnections` | max | > 80% of max_connections | MEDIUM | Many connections + `mysql_native_password` disabled in 8.4 = risk of mass auth failures. Verify drivers support `caching_sha2_password` first. |
| `DiskQueueDepth` | avg | > 5 | MEDIUM | Already I/O-saturated; the upgrade adds data-dictionary migration overhead. Ensure free storage / consider provisioned IOPS for the window. |
| `BufferCacheHitRatio` (Aurora MySQL ONLY) | avg | < 95% | MEDIUM | Buffer cache under pressure — plan buffer-pool warming post-upgrade. |

## FreeableMemory is relative to the instance class
Do not use a fixed GB value. Find the class's memory with
`aws ec2 describe-instance-types --instance-types <class without the "db." prefix>`
(for example `db.t3.micro` -> `t3.micro`, read `MemoryInfo.SizeInMiB`), then flag only
when the 7-day average FreeableMemory is below 10% of that. Report the measured value,
the class memory and the percentage. If the class has no EC2 equivalent (for example
`db.serverless`) or the lookup is denied, say the class memory is unknown and report
the value as an observation without a risk flag. These flags describe upgrade headroom
only; do not diagnose performance.

## Engine note — BufferCacheHitRatio
`BufferCacheHitRatio` is published for **Aurora MySQL only**. It is NOT a CloudWatch
metric for RDS (non-Aurora) MySQL. For RDS MySQL, assess buffer-pool efficiency via
Performance Insights counters (`Innodb_buffer_pool_read_requests` vs
`Innodb_buffer_pool_reads`) or Enhanced Monitoring — do not query `BufferCacheHitRatio`.

## Per-flag upgrade guidance (put in the readiness output)
- High CPU -> schedule the upgrade in the lowest-traffic window; consider a temporary instance-class scale-up.
- High ReadIOPS -> pin `innodb_io_capacity` (and `innodb_io_capacity_max`) in the target `mysql8.4` parameter group rather than accepting the new default.
- Low FreeableMemory -> consider a temporary instance-class scale-up for the upgrade window and review the temp-table defaults (`temptable_use_mmap`, `temptable_max_mmap`) in the target parameter group.
- High DatabaseConnections -> confirm all application drivers support `caching_sha2_password` BEFORE the upgrade.
- High DiskQueueDepth -> ensure sufficient free storage; consider provisioned IOPS during the upgrade window.
- Low BufferCacheHitRatio (Aurora MySQL) -> plan buffer-pool warming after the upgrade.

## Monitoring posture (surface as recommendations, read from describe output)
- Performance Insights off (`performanceInsightsEnabled` = false) -> recommend enabling BEFORE the upgrade to establish a baseline.
- Enhanced Monitoring off (`monitoringInterval` = 0) -> recommend enabling for OS-level metrics during the window.

## Constraints
- Only query metrics for instances with status `available`; stopped / failed / incompatible instances have no representative recent data.
- Use a 7-day lookback for representative workload patterns.
- Report a risk only where a threshold is exceeded; otherwise state "no performance-risk threshold exceeded (7-day)".
