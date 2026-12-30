# Identify the deployment

Run this first. It tells you which kind of cache it is, which metrics path applies, and
which features its engine version supports.

## Calls

Run whichever applies (the operator may not say which kind of cache it is):

```
use_aws(service_name="elasticache", operation_name="describe_replication_groups",
        parameters={"ReplicationGroupId": "<id>"})
use_aws(service_name="elasticache", operation_name="describe_serverless_caches",
        parameters={"ServerlessCacheName": "<name>"})
use_aws(service_name="elasticache", operation_name="describe_cache_clusters",
        parameters={"CacheClusterId": "<id>", "ShowCacheNodeInfo": True})
```

Record: engine and version, serverless or node-based, `ClusterEnabled`, shards and
node roles per AZ, node type, `MultiAZ`/`AutomaticFailover`, parameter group name,
`LogDeliveryConfigurations`, and for serverless `CacheUsageLimits`.

## Metrics path

- **Node-based Valkey:** use the OpenTelemetry metrics and the classic metrics. OTel
  gives per-shard, per-command and error-type breakdowns:
  [instruction-query-otel-metrics.md](instruction-query-otel-metrics.md). Classic metrics cover what OTel has no
  equivalent for (`CurrItems`, `CurrVolatileItems`, latency p99, `ReplicationLag`,
  `CPUUtilization`, CPU credits, IAM expirations, `NetworkBaselineUsage*`) and the
  metric the customer's alarm fired on: [instruction-query-classic-metrics.md](instruction-query-classic-metrics.md).
- **Serverless (any engine), Redis OSS, Memcached:** OpenTelemetry metrics are not
  emitted. Use [instruction-query-classic-metrics.md](instruction-query-classic-metrics.md).
- **A gap in the OpenTelemetry path:** use the classic metric.

## Features by engine version

Check the engine version before recommending a feature.

| Feature | Available from |
|---|---|
| Slow log delivery | Valkey 7.x; Redis OSS 6.0 |
| Engine log delivery | Valkey 7.x; Redis OSS 6.2 |
| IAM authentication | Valkey 7.2; Redis OSS 7.0 |
| `CLUSTER SLOT-STATS` | Valkey 8.0, cluster mode enabled |
| `COMMANDLOG` | Valkey 8.1 |
| `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency` | Valkey 7.2, node-based ([AWS blog](https://aws.amazon.com/blogs/database/monitor-server-side-latency-for-amazon-elasticache-for-valkey/)); also listed for serverless caches. No Redis OSS version is documented: if they return no data on Redis OSS, record the gap |
| `HOTKEYS` ([command](https://valkey.io/commands/hotkeys/)) | Valkey 9.2, and only when `hotkeys-top-k` is above 0 in the cache's parameter group (`describe_cache_parameters` without a `Source` filter, see [instruction-read-parameters.md](instruction-read-parameters.md)). Tracking is disabled by default (`hotkeys-top-k 0`) |
| OpenTelemetry metrics | Node-based Valkey, any version, except replication groups on Outposts. Not Redis OSS, Memcached or serverless |
