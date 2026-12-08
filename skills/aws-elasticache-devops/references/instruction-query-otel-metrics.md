# ElastiCache for Valkey: OpenTelemetry metrics through PromQL

Node-based ElastiCache for Valkey replication groups emit OpenTelemetry metrics to
CloudWatch, queryable with PromQL. Vended metrics are emitted automatically every
60 seconds at no additional cost; queries through the CloudWatch API are charged by
samples scanned, so keep them filtered and aggregated. Compared with classic metrics,
they add aggregation by shard or AZ in one query, calls and execution time per individual
command (classic metrics only have command families), and error replies by type
(classic `ErrorCount` has no type).

Not emitted for serverless caches, Redis OSS, Memcached or replication groups on
Outposts.

## Tier tags

Metrics are tagged with their tier:

- **[vended]**: emitted for every node-based Valkey replication group, every 60 seconds,
  at no additional cost.
- **[detailed]**: emitted only while the customer has selected the metric in a resource
  metrics configuration; charged by CloudWatch. If a [detailed] metric returns no series,
  record a gap and use the fallback named next to it; never create a metrics
  configuration.
- **[classic]**: the `AWS/ElastiCache` namespace, available for every engine. Redis OSS
  and serverless caches have no OTel metrics: use the [classic] metric.

Every OpenTelemetry metric in this file is [vended], except the three named as detailed-only in the query rules.

## Getting the PromQL tools

Run the OpenTelemetry queries yourself, whatever your role:

1. Load the `exploring-metrics` skill and its `cloudwatch-promql` reference. Loading
   them makes the PromQL tools (`list_prometheus_metadata`, `get_prometheus_metrics`)
   available to you, including when you are a context-gathering or research sub-agent.
2. Run the workflow below (metadata check, triage batch over the incident and baseline
   windows).
3. Only if the PromQL tools are still missing after step 1 and you can start a
   sub-agent, delegate a metrics task with the text "Load the exploring-metrics skill
   and its cloudwatch-promql reference, then query the ElastiCache for Valkey
   OpenTelemetry metrics with PromQL", the *Query rules*, *Triage batch* and
   *Interpretation* sections of this file, the replication group ID, account, Region and
   both windows.

Report OpenTelemetry metrics as unavailable only if `list_prometheus_metadata` returned
no series or an error, or the PromQL tools were missing and you could not delegate.
Quote which one as a gap.

The PromQL queries need `cloudwatch:GetMetricData` and `cloudwatch:ListMetrics`
([IAM permissions for PromQL](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PromQL.html#CloudWatch-PromQL-IAM)).

## Workflow

1. Confirm the group is emitting, in one call:
   ```
   list_prometheus_metadata(
       aws_account_id="<account>", aws_region="<region>",
       kind="label_values", label_name="@resource.aws.elasticache.replication_group.id",
       match=['{"valkey.memory.used"}'], start="<window start>", end="<window end>",
   )
   ```
   If the ID is absent, use [instruction-query-classic-metrics.md](instruction-query-classic-metrics.md). Do not enumerate metric names; they
   are listed below.
2. Run the **triage batch** in parallel as range queries over the incident window,
   `step` 60s, then over a baseline window of the same length before the onset.
3. Follow up only in the areas the triage batch flags (see Interpretation).

## Query rules

- **Counters are cumulative**, not histograms (for example `valkey.commands.processed`,
  `valkey.command.calls`, `valkey.command.duration`, `valkey.errors`,
  `valkey.keys.evicted`, `process.cpu.time`): a sum accumulated over the lifetime of the
  node. Wrap them in `rate(...[5m])` for a per-second value (the "Type" column of the
  [OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html) gives each metric's type, and its "Metric types"
  section says to use `rate` for counters); use a range of at least `[5m]` for 60-second
  metrics. Never use `histogram_avg`/`histogram_sum` on
  `valkey.*` metrics. Only `system.network.io.rate` and `system.network.packet.rate` are
  histograms; read them with `histogram_quantile(0.99, ...)`.
- Gauges and up-down counters (`valkey.memory.used`, `valkey.memory.max`,
  `valkey.clients.connected`, `valkey.clients.max`, `valkey.replication.link_healthy`)
  are queried directly, without `rate`. Do not `sum` gauges across nodes; use `max` or
  `avg`.
- **Quote every dotted name**, inside braces and inside `by(...)`/`without(...)`/`on(...)`:
  `sum by ("valkey.command") (rate({"valkey.command.calls", ...}[5m]))`. Unquoted
  dotted names are not valid PromQL.
- **Always filter** on `"@resource.aws.elasticache.replication_group.id"="<id>"` and
  **always aggregate**. Raw per-command series are huge, and a response is capped at
  500 series.
- **Ratios between two metrics:** PromQL pairs series only when their labels are
  identical, and returns no result otherwise. Aggregate both sides by node and match on
  node:
  `max by (N) ({"A", RG}) / on (N) max by (N) ({"B", RG})`.
- **`valkey.role` (`primary`|`replica`) is a datapoint label on every metric.** A node
  whose role changed has one series per role value. Aggregate it away (`max without ("valkey.role")`) unless you
  need it. A role change during the window is itself a failover signal.
- Guard divisions with `> 0` so idle commands don't produce NaN series.
- `valkey.command.duration` is in seconds. Multiply by `1e6` for microseconds. It comes
  from `cmdstat_<command>: usec`, the total execution time of the command
  ([OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html)): the time the main thread spent running it. It
  does not include waiting in the queue or network I/O, so T5 is execution time, not
  latency. Latency is `SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency`
  (classic).
- **Detailed-only metrics** (e.g. `valkey.memory.used.overhead`, `valkey.eventloop.*`,
  `valkey.command.failed_calls`) are empty unless detailed monitoring is configured.
  Empty means *not configured*, not a wrong name. Do not retry; note it as a gap.

## Triage batch

`RG` = `"@resource.aws.elasticache.replication_group.id"="<id>"`,
`SHARD` = `"@resource.aws.elasticache.shard.id"`,
`NODE` = `"@resource.aws.elasticache.node.id"`.

Both `aws.elasticache.shard.id` and `aws.elasticache.node.id` are resource attributes, so
both take the `@resource.` prefix. The ElastiCache documentation's own example groups
`valkey.commands.processed` by `"@resource.aws.elasticache.shard.id"` and says it
"returns one TPS figure for each shard, combining every node in that shard" (the
"Aggregate into buckets" example in
[Monitoring ElastiCache with OpenTelemetry metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics.html)).

T1, load per shard, primaries only:
```
sum by (SHARD) (rate({"valkey.commands.processed", "valkey.role"="primary", RG}[5m]))
```
The documentation's example above combines every node in the shard. T1 counts only the
primary: a replica receives a stream of commands from its primary that replicates the
writes ([Valkey replication](https://valkey.io/topics/replication/)), so adding the
replicas overstates the write load, and by an amount that depends on the replica count.
To compare nodes instead, group by `NODE` and compare the primaries.
T2, memory % of maxmemory per node:
```
100 * max by (NODE) ({"valkey.memory.used", RG}) / on (NODE) max by (NODE) ({"valkey.memory.max", RG})
```
T3, engine main-thread CPU % per node:
```
100 * sum by (NODE, "valkey.role") (rate({"process.cpu.time", "thread.type"="main", RG}[5m]))
```
T3 sums the user and system CPU time (`cpu.mode`) of the engine's main thread, so the
value is the share of one vCPU that the main thread uses. The metric reports only the
main thread, so I/O threads are not included.
T4, error replies by type:
```
sum by ("valkey.error.type") (rate({"valkey.errors", RG}[5m]))
```
T5, average execution time per call for each data command, in µs:
```
1e6 * sum by ("valkey.command") (rate({"valkey.command.duration", RG, CMDS}[5m]))
    / (sum by ("valkey.command") (rate({"valkey.command.calls", RG, CMDS}[5m])) > 0)
```
T6, calls/s per data command:
```
topk(10, sum by ("valkey.command") (rate({"valkey.command.calls", RG, CMDS}[5m])))
```
T7, evictions, expirations, new and rejected connections per node:
```
sum by (NODE) (rate({"valkey.keys.evicted", RG}[5m]))
sum by (NODE) (rate({"valkey.keys.expired", RG}[5m]))
sum by (NODE) (rate({"valkey.connections.received", RG}[5m]))
sum by (NODE) (rate({"valkey.connections.rejected", RG}[5m]))
```
`CMDS` excludes ElastiCache's own monitoring and client housekeeping:
```
"valkey.command"!~"INFO|PING|AUTH|HELLO|SELECT|CLIENT .*|CLUSTER .*|CONFIG .*|ACL .*|COMMAND.*"
```
Without it, `INFO`, which the metrics collection itself uses, can top the
execution-time ranking.

## Interpretation

How to read and follow up on the triage batch. The syntax follows the examples in
[Monitoring ElastiCache with OpenTelemetry metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics.html)
and [Example queries for common monitoring tasks](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-queries.html).

**Per shard (T1-T3):** compare TPS, memory % and main-thread CPU across the shards,
quoting each shard's value. Follow up with T6 filtered to a shard's primary
(`NODE="<node>"`) to name its commands, and with the memory growth on the shard:
`deriv({"valkey.memory.used", RG, SHARD="<shard>"}[30m])` (bytes per second).

**CPU (T3):**
- Main-thread CPU (T3) is a percentage of one vCPU. Approaching 100%, the engine is
  saturated regardless of how many vCPUs the node has (AWS query examples). T3 excludes
  I/O threads.
- `valkey.throttling.active == 1`: traffic management is active. ElastiCache adjusts the
  traffic allocated to incoming commands, monitoring or replication, when more commands
  arrive than the engine can process, and to keep replication between the primary and
  its replicas alive. Datapoints of 1 can indicate that the node is underscaled; with
  `valkey.replication.link_healthy` = 0 on a replica, look at the replication links.

**Errors (T4):** map `valkey.error.type` with [instruction-error-replies.md](instruction-error-replies.md).

**Memory:**
- Projection: `100 * predict_linear({"valkey.memory.used", RG}[1h], 3600) / on (NODE) group_left max by (NODE) ({"valkey.memory.max", RG})`.
  Above 100 means the node reaches maxmemory within an hour.
- `valkey.memory.allocator_frag_ratio` is the true external fragmentation metric, rather
  than `valkey.memory.fragmentation_ratio` (the ratio of resident set size to used
  memory). In classic terms, `AllocatorFragmentationBytes` isolates the fragmentation
  that the `activedefrag` parameter can address, unlike `MemoryFragmentationRatio`,
  which includes non-actionable OS-level factors.
- Evictions while memory % looks below 100: compare `valkey.memory.used` minus
  `valkey.memory.not_counted_for_evict` with `valkey.memory.max`.
- Swap: `deriv({"system.paging.usage", "system.paging.state"="used", RG}[30m])` above 0,
  or a rising `rate({"process.paging.faults", RG}[5m])`.

**Connections:** `valkey.clients.connected / valkey.clients.max` (match on node) shows how
close the connections are to the limit, and rejected connections above 0 mean the limit
was hit. The `maxclients` limit also counts replica and cluster bus connections.

**Cache effectiveness:**
`100 * sum(rate({"valkey.keyspace.hits", RG}[5m])) / (sum(rate({"valkey.keyspace.hits", RG}[5m])) + sum(rate({"valkey.keyspace.misses", RG}[5m])))`.
Quote the lookup rate with it; a ratio over very few lookups is not meaningful.

**Network:** `sum by (NODE, "network.allowance_exceeded.reason") (rate({"system.network.allowance_exceeded", RG}[5m]))`
above 0 means packets were queued or dropped (`bandwidth_in`, `bandwidth_out`, `pps`,
`conntrack`). For bursts, compare `histogram_quantile(0.99, {"system.network.io.rate", RG})`
with `{"system.network.bandwidth.limit", RG}` per node.

**Replication and failover:** `{"valkey.replication.link_healthy", "valkey.role"="replica", RG} == 0`
means a replica's link is down. `valkey.persistence.rdb.save_in_progress == 1` means an
RDB save is running, including an RDB save for diskless replication. A change in
`valkey.replication.is_primary` is a failover.

**Durability** (replication groups with a durability configuration only):
`valkey.durability.lag` (gauge, seconds) is the age of the oldest write not yet persisted
to the Multi-AZ transactional log; writes are rejected as it approaches 10 seconds.
`valkey.durability.buffer_exceeded_errors` (counter; use `rate`) counts the rejected
writes. Both are vended.

## Investigation priority

Start with the area that matches the reported symptom (connections, errors, memory,
latency). Then:

1. One shard or the whole group (T1-T3).
2. Slow command or throughput (T5, T6).
3. Errors by type (T4).
4. Memory: pressure, trend, evictions vs expirations, fragmentation.
5. Connections, network allowance, replication.
