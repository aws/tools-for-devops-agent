# Classic AWS/ElastiCache CloudWatch metrics

Use for serverless caches, Redis OSS and Memcached. For node-based Valkey, query these
next to OpenTelemetry, not only as a fallback, for: the metrics that OpenTelemetry has no
equivalent for (`CurrItems`, `CurrVolatileItems`, latency percentiles, `ReplicationLag`,
`CPUUtilization`, CPU credits, IAM expirations, `NetworkBaselineUsage*`), the metric the
alarm fired on, and incidents older than the OpenTelemetry retention.

## Querying

Use a `SEARCH` expression on the namespace with the cache ID as a search term, so that
you get one series per node without listing nodes or guessing dimension sets:

```
use_aws(service_name="cloudwatch", operation_name="get_metric_data", parameters={
  "StartTime": "<window start>", "EndTime": "<window end>",
  "MetricDataQueries": [
    {"Id": "cpu", "Expression": "SEARCH('{AWS/ElastiCache} MetricName=\"EngineCPUUtilization\" \"<replication-group-id>\"', 'Maximum', 60)"},
    {"Id": "evict", "Expression": "SEARCH('{AWS/ElastiCache} MetricName=\"Evictions\" \"<replication-group-id>\"', 'Sum', 60)"}
  ]})
```

- Node-based: each node is a cache cluster, published under the `CacheClusterId`
  dimension (for example `my-cluster-0001-001` in cluster mode).
- Serverless: the dimension is `clusterId` (the serverless cache name):
  `SEARCH('{AWS/ElastiCache} MetricName="ThrottledCmds" "<cache-name>"', 'Sum', 60)`.
- If a search returns nothing, call `cloudwatch list_metrics` on `AWS/ElastiCache` to
  see the real dimensions before concluding that the metric is absent. A cache that
  serves no traffic can have no datapoints for traffic metrics.
- Use `Maximum` for CPU, memory and lag per node, and `Sum` with a 60-second period for
  counts. Node metrics are published every 60 seconds; CPU credit metrics every
  5 minutes. Query the incident window and a baseline window of the same length.

## Metrics by question

| Question | Node-based metrics | Serverless metrics |
|---|---|---|
| Engine saturated? | `EngineCPUUtilization` (per node, Max), `CPUUtilization`, `ProcessedCommands` | `ElastiCacheProcessingUnits`, `ThrottledCmds` |
| One shard hot? | Compare `EngineCPUUtilization` and the command-family metrics (for example `GetTypeCmds`, `SetTypeCmds`) across nodes | n/a (managed) |
| Slow commands? | `*BasedCmdsLatency` per family (µs, CPU time to execute the command) vs `*BasedCmds`; `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency` (µs) | `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency`, `*BasedCmdsECPUs` |
| Errors? | `ErrorCount` (failed commands, no type) | n/a |
| Memory full? | `DatabaseMemoryUsagePercentage`, `DatabaseMemoryUsageCountedForEvictPercentage`, `BytesUsedForCache`, `UsedMemoryDataset`, `CurrItems`, `CurrVolatileItems` | `BytesUsedForCache` vs `CacheUsageLimits.DataStorage`, `CurrItems`, `CurrVolatileItems` |
| Evicting or expiring? | `Evictions`, `Reclaimed` (expired keys), `CacheHits`, `CacheMisses`, `CacheHitRate` | `Evictions`, `CacheHits`, `CacheMisses`, `CacheHitRate` |
| Fragmentation or swap? | `AllocatorFragmentationRatio`, `MemoryFragmentationRatio`, `SwapUsage`, `MajorPageFaults`, `FreeableMemory` | n/a |
| Connections? | `CurrConnections`, `NewConnections`, `RejectedConnections`, `BlockedConnections` | `CurrConnections`, `NewConnections` |
| Replication? | `ReplicationLag` (seconds), `ReplicationBytes`, `SaveInProgress`, `IsMaster` | n/a (managed) |
| Durability (clusters with durability only)? | `DurabilityLag` (milliseconds), `DurabilityBufferExceededErrorCount` (writes rejected because the 10-second durability window was exceeded; async writes only) | n/a |
| Network limits? | `NetworkBandwidthInAllowanceExceeded`, `NetworkBandwidthOutAllowanceExceeded`, `NetworkPacketsPerSecondAllowanceExceeded`, `NetworkConntrackAllowanceExceeded`, `NetworkBaselineUsageInPercentage`, `NetworkBaselineUsageOutPercentage`; for bursts, `NetworkBaselineMaxUsageInPercentage`, `NetworkBaselineMaxUsageOutPercentage`, `NetworkMaxBytesIn`, `NetworkMaxBytesOut` | `NetworkBytesIn`, `NetworkBytesOut` |
| Underscaled? | `TrafficManagementActive` = 1 | `ThrottledCmds` > 0 |
| Auth failures? | `AuthenticationFailures`, `CommandAuthorizationFailures`, `KeyAuthorizationFailures`, `ChannelAuthorizationFailures`, `IamAuthenticationExpirations`, `IamAuthenticationThrottling` | same, except `ChannelAuthorizationFailures` |
| Server latency percentiles? | `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency` with `p99` and `Maximum` (µs). Overall server-side latency, including queueing; the client's network round trip is not included | same |
| Burstable nodes? | `CPUCreditBalance`, `CPUCreditUsage` (5-minute datapoints only) | n/a |

`MasterLinkHealthStatus` is about online migration from Valkey or Redis OSS on EC2, not
about replicas. For a replica's link, use OTel `valkey.replication.link_healthy`.

Memcached: `CPUUtilization`, `Evictions`, `CurrConnections`, `GetHits`, `GetMisses`,
`CurrItems`, `BytesUsedForCacheItems`, plus host metrics such as `SwapUsage` and
`FreeableMemory`. No replication.

## Reading the metrics

- `EngineCPUUtilization` is the engine's single main thread. `CPUUtilization` is the
  whole host. On node types that support enhanced I/O, ElastiCache moves network I/O and
  TLS to dedicated threads on the extra cores, so `CPUUtilization` includes that I/O work
  and `EngineCPUUtilization` shows only the main thread ([scaling considerations](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-considerations.html)):
  judge saturation with `EngineCPUUtilization`, which AWS recommends for nodes with 4 or
  more vCPUs. On node types without enhanced I/O, the main thread handles both commands
  and network I/O: the "Enhanced I/O" column of the [supported node types](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheNodes.SupportedTypes.html) page is
  "No" for every T type and for the `.large` sizes of `m4`, `m5`, `m6g`, `r4`, `r5`,
  `r6g`, `c7gn` and `c8gn`. For nodes with 2 or fewer vCPUs, AWS recommends
  `CPUUtilization` against `90 / vCPU count` (45% on 2 vCPUs). After scaling to a node type with
  enhanced I/O, `EngineCPUUtilization` may decrease and `CPUUtilization` may increase; do
  not read that change as a new problem.
- `TrafficManagementActive = 1` means ElastiCache is adjusting the traffic allocated to
  incoming commands, monitoring or replication ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)): when more commands
  are sent to the node than the engine can process, and to keep replication between the
  primary and its replicas alive. It can indicate that the node is underscaled; if it
  stays at 1 for long periods, evaluate whether to scale up or out. With `ReplicationLag`
  rising at the same time, look at the replication links.
- `SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency` support any percentile
  between p0 and p100 (for example `p99`) and have no OpenTelemetry equivalent. They are
  the overall server-side latency: the time to read the request from the socket, queueing
  behind other commands for the main thread, command processing, and the time to write
  the reply back to the socket. The command-family metrics (`GetTypeCmdsLatency`,
  `SetTypeCmdsLatency` and the other `*BasedCmdsLatency`) measure only the CPU time to
  execute the command, so a rise in the server-side latency while the command-family
  latency stays flat points to queueing ([AWS blog](https://aws.amazon.com/blogs/database/monitor-server-side-latency-for-amazon-elasticache-for-valkey/)). The client's network
  round trip is not in them: never compare a client timeout with them alone. Pipelining
  with `CLIENT REPLY` enabled can inflate them; AWS recommends pipelining with
  `CLIENT REPLY OFF`
  ([source](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html#metrics-latency),
  "Latency" section).
- `NetworkBaselineMaxUsageInPercentage` and `NetworkBaselineMaxUsageOutPercentage` are the
  maximum per-second bandwidth utilization as a percentage of the instance type's
  baseline, and `NetworkMaxBytesIn`/`NetworkMaxBytesOut` the maximum per-second burst of
  bytes within each minute. AWS says the per-second maximums capture microbursts that
  averaged metrics can hide. On instance types that support network burst, values above
  100 percent mean the host is consuming burst credits
  ([host-level metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.HostLevel.html)).
- `CurrConnections` includes 4 to 6 connections that ElastiCache uses for monitoring.
- A hit ratio over very few lookups is not meaningful (it jumps to 0% or 100%); quote the
  lookup rate with it.

## Units and retention

- Request latency and slow log durations are in microseconds; `ReplicationLag` is in
  seconds; memory percentages are 0-100.
- CloudWatch keeps 1-minute datapoints for 15 days and 5-minute datapoints for 63 days.
  For older incidents, use a 300-second period.
