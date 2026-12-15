# Recommended Alarms — Databases and Storage

AWS published best-practice alarm recommendations for data and storage services. Every
threshold, period, statistic, and evaluation setting in this file is taken from
[Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html).

See [recommended-alarms-compute.md](recommended-alarms-compute.md) for how to read the tables.
`Workload-specific` means AWS publishes no fixed value and states the threshold depends on the
workload — derive one per [threshold-tuning.md](threshold-tuning.md) and label it as derived.

---

## Amazon DynamoDB — `AWS/DynamoDB`

### Per-table alarms

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `ReadThrottleEvents` | TableName | Sum | Workload-specific | 60 | 5/5 | GT | Sustained read throttling against the table |
| `WriteThrottleEvents` | TableName | Sum | Workload-specific | 60 | 5/5 | GT | Sustained write throttling against the table |
| `SystemErrors` | TableName | Sum | Workload-specific | 60 | 15/15 | GT | Sustained internal DynamoDB service errors (5xx) |
| `SuccessfulRequestLatency` | TableName, Operation | Average | Workload-specific | 60 | 10/10 | GT | High latency for a specific table operation |

### Per-index alarms — do not skip these

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `ReadThrottleEvents` | TableName, GlobalSecondaryIndexName | Sum | Workload-specific | 60 | 5/5 | GT | Sustained read throttling against a GSI |
| `WriteThrottleEvents` | TableName, GlobalSecondaryIndexName | Sum | Workload-specific | 60 | 5/5 | GT | Sustained write throttling against a GSI |

**Why the GSI variants matter.** A global secondary index has its own capacity, separate from
the base table. Throttling on a GSI does not appear in the table-dimensioned metric, so a
table-only alarm leaves the index unmonitored and the base table looks healthy while requests
fail. Enumerate every GSI via `dynamodb:DescribeTable` → `GlobalSecondaryIndexes` and
recommend a throttle alarm per index in addition to the table-level pair.

### Check the billing mode before recommending capacity alarms

`dynamodb:DescribeTable` → `BillingModeSummary.BillingMode` returns `PROVISIONED` or
`PAY_PER_REQUEST`. This changes which recommendations apply.

| Billing mode | Capacity utilisation alarms | Throttle alarms |
|---|---|---|
| `PROVISIONED` | Applicable — capacity is a fixed ceiling you can exhaust | Applicable |
| `PAY_PER_REQUEST` (on-demand) | **Not meaningful** — there is no provisioned capacity to utilise | Still applicable |

For an account whose tables are all on-demand, the two account-level *provisioned* capacity
utilisation metrics still exist in CloudWatch but sit near zero permanently. Recommending an alarm at
80% on them produces a metric that will never breach — coverage in appearance only. Suppress them and
say why.

Throttling alarms remain valid on on-demand tables: on-demand has its own request-rate limits and
per-partition limits, so throttling is still possible and still worth detecting.

### Account-level alarms — one per account per Region, not per table

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Recommend when |
|---|---|---|---|---|---|---|---|
| `AccountProvisionedReadCapacityUtilization` | None | Maximum | 80.0 | 300 | 2/2 | GT | At least one table uses `PROVISIONED` |
| `AccountProvisionedWriteCapacityUtilization` | None | Maximum | 80.0 | 300 | 2/2 | GT | At least one table uses `PROVISIONED` |
| `UserErrors` | None | Sum | Workload-specific | 60 | 10/10 | GT | Always — independent of billing mode |

AWS's justification for the 80% capacity thresholds is to leave room to raise account quotas
before hitting full capacity and being throttled. For `UserErrors`, set zero to catch any
client-side error, or higher to avoid firing on a trickle. `UserErrors` counts invalid client
requests and is unrelated to capacity, so it applies regardless of billing mode.

### Conditional alarms

Only recommend these when the corresponding feature is in use.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Applies when |
|---|---|---|---|---|---|---|---|
| `ReplicationLatency` | TableName, ReceivingRegion | Average | Workload-specific | 60 | 15/15 | GT | Global tables only |
| `AgeOfOldestUnreplicatedRecord` | TableName, DelegatedOperation | Maximum | Workload-specific | 300 | 3/3 | GT | Kinesis Data Streams CDC enabled |
| `ThrottledPutRecordCount` | TableName, DelegatedOperation | Maximum | Workload-specific | 60 | 10/10 | GT | Kinesis Data Streams CDC enabled |
| `FailedToReplicateRecordCount` | TableName, DelegatedOperation | Sum | 0.0 | 60 | 1/1 | GT | Kinesis Data Streams CDC enabled |

**Threshold notes.**

- `ReplicationLatency` — AWS states replication latency beyond 3 minutes is generally cause for
  investigation. Use that as an upper bound when deriving a value.
- `AgeOfOldestUnreplicatedRecord` — normally milliseconds. Growth indicates unsuccessful
  replication attempts, usually from under-provisioned Kinesis capacity or a stream access
  policy change that blocks DynamoDB.
- `FailedToReplicateRecordCount` — the only DynamoDB alarm with a fixed zero threshold and a
  1/1 evaluation. Any failure is actionable.

**Throttle threshold guidance.** AWS is explicit that throttled requests are transient and
should be retried by the application, so a very low threshold makes the alarm too sensitive and
causes unwanted state transitions. Set the threshold above the workload's normal throttling
level rather than at zero. Same reasoning applies to `SystemErrors`.

---

## Amazon RDS and Aurora — `AWS/RDS`

RDS has the largest set of published recommendations, and the most conditional ones. Several
alarms are engine-specific or are explicitly **not** recommended in certain configurations.
Read the applicability rules before recommending anything here — a recommendation that AWS
itself advises against is worse than no recommendation.

### Applies to RDS and Aurora instances

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `CPUUtilization` | DBInstanceIdentifier | Average | 90.0 | 60 | 5/5 | GT | Sustained high CPU causing high response times and timeouts |
| `DatabaseConnections` | DBInstanceIdentifier | Average | Workload-specific | 60 | 5/5 | GT | Connection count approaching `max_connections`, risking rejected connections |
| `FreeableMemory` | DBInstanceIdentifier | Average | Workload-specific | 60 | 15/15 | LT | Memory pressure that can lead to rejected connections |
| `ReadLatency` | DBInstanceIdentifier | p90 | Workload-specific | 60 | 5/5 | GT | Storage read latency from workload exceeding resource limits |
| `WriteLatency` | DBInstanceIdentifier | p90 | Workload-specific | 60 | 5/5 | GT | Storage write latency from workload exceeding resource limits |
| `ReplicaLag` | DBInstanceIdentifier | Maximum | 60.0 | 60 | 10/10 | GT | Replica falling behind the primary, representing potential data loss on failover |

**Threshold notes.**

- `DatabaseConnections` — calculate 90–95% of the maximum connections for the instance class and
  engine. Read the class from `rds:DescribeDBInstances` and the parameter from the instance's
  parameter group rather than assuming a default.
- `FreeableMemory` — AWS states available memory should ideally not drop below 25% of total for
  prolonged periods. For Aurora, a threshold near 5% is appropriate, because the metric
  approaching zero means the instance has already scaled as far as it can.
- `ReadLatency` and `WriteLatency` — both use `p90`, not Average. AWS notes latencies above
  20 ms are likely worth investigating; use that as an anchor rather than a hard rule.
- `ReplicaLag` — one of the few RDS metrics with a published fixed value (60 seconds). Note that
  a PostgreSQL read replica reports lag of up to five minutes when there are no user transactions
  on the source, and that a value of `-1` means replication is not active at all, which a
  greater-than alarm will not catch.

### Conditional — check configuration before recommending

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Only recommend when |
|---|---|---|---|---|---|---|---|
| `FreeStorageSpace` | DBInstanceIdentifier | Minimum | Workload-specific | 60 | 5/5 | LT | Storage auto scaling is **off** and storage capacity is stable |
| `EBSByteBalance%` | DBInstanceIdentifier | Average | 10.0 | 60 | 3/3 | LT | Not Aurora PostgreSQL |
| `EBSIOBalance%` | DBInstanceIdentifier | Average | 10.0 | 60 | 3/3 | LT | Not Aurora (any engine) |
| `MaximumUsedTransactionIDs` | DBInstanceIdentifier | Average | 1000000000 | 60 | 1/1 | GT | PostgreSQL engines only |
| `DBLoad` | DBInstanceIdentifier | Average | Workload-specific | 60 | 15/15 | GT | Not a serverless instance |
| `FreeLocalStorage` | DBInstanceIdentifier | Average | Workload-specific | 60 | 5/5 | LT | Aurora, and not Aurora Serverless v2 or higher |

**Exclusion rules, stated by AWS:**

- `FreeStorageSpace` is **not recommended** when storage auto scaling is enabled, or when the
  storage capacity of the instance changes frequently. Check
  `rds:DescribeDBInstances` → `MaxAllocatedStorage`; if present, auto scaling is on.
- `DatabaseConnections` is **not recommended** when the DB instance class changes frequently,
  because that changes memory and therefore the default maximum connections.
- `EBSIOBalance%` is **not recommended for Aurora instances**. `EBSByteBalance%` is **not
  recommended for Aurora PostgreSQL**. Both track burst-bucket credits that Aurora does not use
  the same way.
- `DBLoad` is **not applicable to serverless** DB instances.

**Threshold notes.**

- `MaximumUsedTransactionIDs` — 1 billion, with a 1/1 evaluation. The default
  `autovacuum_freeze_max_age` is 200 million, so reaching 1 billion means autovacuum is failing
  to keep up and transaction ID wraparound is a real risk. This is one of the highest-severity
  RDS alarms and should not be softened.
- `DBLoad` — measured in average active sessions. AWS states DB load should ideally not exceed
  the vCPU count for the instance class, so derive the threshold from vCPU rather than history.
- `FreeStorageSpace` and `FreeLocalStorage` — roughly 10% of allocated storage, and 10–20% of
  available local storage respectively, adjusted for the observed growth trend.

### Aurora-specific

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Engine scope |
|---|---|---|---|---|---|---|---|
| `EngineUptime` | DBClusterIdentifier, Role=WRITER | Average | 0.0 | 60 | 2/2 | LTE | Aurora |
| `BufferCacheHitRatio` | DBInstanceIdentifier | Average | 80.0 | 60 | 10/10 | LT | Aurora |
| `BlockedTransactions` | DBInstanceIdentifier | Average | Workload-specific | 60 | 5/5 | GT | Aurora |
| `StorageNetworkThroughput` | DBClusterIdentifier, Role=WRITER | Average | Workload-specific | 60 | 5/5 | GT | Aurora |
| `AuroraVolumeBytesLeftTotal` | DBClusterIdentifier | Average | Workload-specific | 60 | 5/5 | LT | Aurora MySQL only |
| `AuroraBinlogReplicaLag` | DBClusterIdentifier, Role=WRITER | Average | -1.0 | 60 | 2/2 | LTE | Aurora MySQL only |
| `RollbackSegmentHistoryListLength` | DBInstanceIdentifier | Average | 1000000.0 | 60 | 5/5 | GT | Aurora MySQL only |

**Notes on the unusual ones.**

- `EngineUptime` uses a less-than-or-equal-to-zero threshold to detect the writer being down from
  a reboot, maintenance, upgrade, or failover. AWS notes service is typically restored in under
  60 seconds, often under 30, so this is a detection alarm rather than a sustained-outage alarm.
- `AuroraBinlogReplicaLag` uses a threshold of `-1` because Aurora MySQL publishes exactly that
  value when the replica is in an error state. This is a state signal encoded as a negative
  number, not a magnitude — do not attempt to tune it.
- `BlockedTransactions` — AWS suggests 5% of the instance's total transactions, which you derive
  from the `ActiveTransactions` metric on the same instance.
- `StorageNetworkThroughput` — 80–90% of the total network bandwidth of the underlying EC2
  instance type for the DB instance class.
- `RollbackSegmentHistoryListLength` — 1 million. A high InnoDB history list length means many
  old row versions are retained, slowing queries and shutdowns.

**Aurora role dimensions.** Three of these carry `Role=WRITER`. Recommend them against the
writer only. Applying a writer-scoped alarm to a reader produces an alarm that never evaluates
meaningfully.

---

## Amazon ElastiCache — `AWS/ElastiCache`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `EngineCPUUtilization` | CacheClusterId | Average | 90.0 | 60 | 5/5 | GT | High CPU on the Redis engine thread |
| `CPUUtilization` | CacheClusterId, CacheNodeId | Average | Workload-specific | 60 | 5/5 | GT | High CPU across the whole instance, engine and non-engine processes |
| `DatabaseMemoryUsagePercentage` | CacheClusterId | Average | Workload-specific | 60 | 5/5 | GT | Memory pressure that will trigger the maxmemory policy and evictions |
| `CurrConnections` | CacheClusterId, CacheNodeId | Average | Workload-specific | 60 | 10/10 | GT | Connection count trending toward exhaustion |
| `ReplicationLag` | CacheClusterId | Average | Workload-specific | 60 | 15/15 | GT | Replica falling behind the primary |

**`EngineCPUUtilization` versus `CPUUtilization` — recommend both, and explain the difference.**
`CPUUtilization` covers the entire instance including non-engine processes. `EngineCPUUtilization`
covers the Redis engine thread specifically. Because the Redis engine is largely single-threaded,
instance-wide CPU can look acceptable while the engine thread is saturated and commands are
queueing. A workload monitored only on `CPUUtilization` can therefore be CPU-bound with no alarm
firing. `EngineCPUUtilization` is the one with a published threshold (90.0); the instance-wide
metric is workload-specific.

**Threshold notes.**

- `CPUUtilization` — AWS states about 90% of available CPU is a common setting. Because Redis is
  largely single-threaded, the effective value must be calculated as a fraction of the node's
  total capacity rather than taken as a flat 90. Memcached differs: the engine can use up to
  `num_threads` cores.
- `CurrConnections` — each node supports up to 65,000 concurrent connections. Establish a
  baseline from history; a steady climb often means the application is not closing connections
  properly rather than that load has grown.
- `DatabaseMemoryUsagePercentage` — at 100% the Redis maxmemory policy triggers. If no cached
  object matches the eviction policy, write operations fail. Some workloads deliberately rely on
  evictions, so confirm intent before treating evictions as a fault.

---

## Amazon EBS — `AWS/EBS`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `VolumeStalledIOCheck` | VolumeId, InstanceId | Maximum | 1.0 | 60 | 10/10 | GTE | Volume impaired and unable to complete I/O operations |

The metric reports 1 when the status check fails, so the threshold exists purely to put the
alarm in ALARM state on any failure. AWS notes that in most cases EBS diagnoses and recovers the
volume automatically within a few minutes, so treat this as an awareness alarm rather than an
immediate page unless the workload cannot tolerate a brief I/O stall.

**Related.** `StatusCheckFailed_AttachedEBS` on the EC2 instance covers reachability of attached
volumes from the instance side. See [recommended-alarms-compute.md](recommended-alarms-compute.md).
Recommending both is reasonable — they detect different layers — but say so explicitly rather
than presenting them as unrelated findings.

---

## Amazon EFS — `AWS/EFS`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `PercentIOLimit` | FileSystemId | Average | 100.0 | 60 | 15/15 | GTE | File system at the I/O limit of General Purpose performance mode |
| `BurstCreditBalance` | FileSystemId | Average | 0.0 | 60 | 15/15 | LTE | Burst credits exhausted, throughput about to be constrained |

**Applicability.** `PercentIOLimit` applies to General Purpose performance mode. Sustained
saturation is the signal to move to Max I/O mode. `BurstCreditBalance` applies to Bursting
throughput mode; if the file system uses Elastic or Provisioned throughput, the metric is not
meaningful. Check the throughput and performance mode via `elasticfilesystem:DescribeFileSystems`
before recommending either.

Note `BurstCreditBalance` is one of the few alarms with a **less-than** operator. When credits
run out, EFS still provides a metered 1 MiBps to all file systems, so the failure mode is
degradation rather than outage.

---

## Amazon S3 — `AWS/S3`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `4xxErrors` | BucketName, FilterId | Average | 0.05 | 60 | 15/15 | GT | More than 5% of requests returning client errors |
| `5xxErrors` | BucketName, FilterId | Average | 0.05 | 60 | 15/15 | GT | More than 5% of requests returning server errors |
| `OperationsFailedReplication` | SourceBucket, DestinationBucket, RuleId | Maximum | 0.0 | 60 | 5/5 | GT | A replication operation failed |

**Prerequisite for the error alarms.** Both error metrics carry a `FilterId` dimension, which
means they require a CloudWatch request metrics filter configured on the bucket. Without one the
metrics are not published and the alarm cannot evaluate. Check
`s3:GetMetricsConfiguration` first; if no filter exists, report that enabling request
metrics is a prerequisite rather than recommending an alarm that would sit in
`INSUFFICIENT_DATA`.

**Interpreting the errors.** A 403 often points to an incorrect IAM policy and a 404 to a client
requesting an object that does not exist. S3 server access logging, enabled temporarily, narrows
this down via its HTTP status and error code fields.

**Replication.** `OperationsFailedReplication` emits 0 on success and nothing at all when no
replication occurred in the minute, so any value above 0 means a failed operation. Applies to
Cross-Region Replication, Same-Region Replication, and batch replication of existing objects.
Recommend it once per replication rule — enumerate rules via `s3:GetReplicationConfiguration`.

---

## Sources

- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Troubleshooting throttling issues in Amazon DynamoDB](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling.html)
- [Amazon S3 CloudWatch request metrics](https://docs.aws.amazon.com/AmazonS3/latest/userguide/metrics-dimensions.html)
