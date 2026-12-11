# Latency increase or command timeouts

Load this file when the application reports slower responses or command timeouts from
the cache, or an alarm fires on cache latency or engine CPU.

Metric tags **[vended]**, **[detailed]** and **[classic]** are explained in
[instruction-query-otel-metrics.md](instruction-query-otel-metrics.md#tier-tags).

This runbook has two parts. Use the one for the cache's deployment type (from
[instruction-discover-deployment.md](instruction-discover-deployment.md)):
- [Node-based caches](#node-based-caches): Step 1 (collect once) and Step 2 (decision flow
  and causes).
- [Serverless caches](#serverless-caches): its own collect table, decision flow and
  causes, because most node-based signals are not published for serverless caches.

## Node-based caches

### Step 1: Collect once

Every cause below is judged from this one batch. Query the incident window and a
baseline window of the same length before the onset. Break every metric down by node:
group-level aggregates hide skew.

| Signal | Source |
|---|---|
| Engine main-thread CPU per node | `process.cpu.time` thread.type=main [vended] (T3); `EngineCPUUtilization` [classic] |
| Host CPU per node | `CPUUtilization` [classic]; `CPUCreditBalance`, `CPUCreditUsage` [classic] on burstable nodes |
| Commands per second per shard and node | `valkey.commands.processed` [vended] (T1); `GetTypeCmds`, `SetTypeCmds` [classic] |
| Calls and average execution time per command | `valkey.command.calls`, `valkey.command.duration` [vended] (T5, T6); `*BasedCmdsLatency` per command family and `*BasedCmds` [classic] |
| Server-side latency, p99 and maximum | `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency` [classic] |
| Swap and freeable memory | `system.paging.usage` state=used, `process.paging.faults` [vended]; `SwapUsage`, `FreeableMemory`, `MajorPageFaults` [classic] |
| Traffic management | `valkey.throttling.active` [vended]; `TrafficManagementActive` [classic] |
| Network allowance | `system.network.allowance_exceeded` by reason, `system.network.io.rate`, `system.network.bandwidth.limit` [vended]; `Network*AllowanceExceeded`, `NetworkBaselineUsage*Percentage`, `NetworkBaselineMaxUsageInPercentage`, `NetworkBaselineMaxUsageOutPercentage`, `NetworkMaxBytesIn`, `NetworkMaxBytesOut` [classic] |
| Connections | `valkey.connections.received`, `valkey.clients.connected` [vended] (T7); `NewConnections`, `CurrConnections`, `RejectedConnections` [classic] |
| Replication | `ReplicationBytes`, `ReplicationLag`, `SaveInProgress` [classic]; `valkey.replication.link_healthy`, `valkey.persistence.rdb.save_in_progress` [vended] |
| Serverless | `ThrottledCmds`, `ElastiCacheProcessingUnits` [classic] |
| Event loop (queueing) | `valkey.eventloop.duration`, `valkey.eventloop.command.duration`, `valkey.eventloop.cycles` [detailed] |
| Primary transmit throughput and replicas | `system.network.io` with `"network.io.direction"="transmit"` [vended]; `NetworkBytesOut` [classic]; replicas per shard from `describe_replication_groups` |
| Evictions | `valkey.keys.evicted` [vended] (T7); `Evictions` [classic] |
| Active defragmentation | `valkey.defrag.hits` [vended], `valkey.defrag.running` [detailed]; `ActiveDefragHits` [classic] |
| Configuration | from `describe_replication_groups` and `describe_cache_clusters`: engine version, node type and its vCPU count, `TransitEncryptionEnabled`, `TransitEncryptionMode`, replicas per shard |
| Events and changes at the onset | [instruction-check-events-and-changes.md](instruction-check-events-and-changes.md) |
| Parameters | `maxmemory-policy`, `slowlog-log-slower-than`, `lua-time-limit`, `activedefrag`, `active-defrag-cycle-max`, `lazyfree-lazy-eviction` and `lazyfree-lazy-user-del` (Valkey 7.2 and Redis OSS only) ([instruction-read-parameters.md](instruction-read-parameters.md)) |
| Slow log | the slow log query in [instruction-query-logs.md](instruction-query-logs.md), if log delivery is configured |
| Engine log | the engine log in [instruction-query-logs.md](instruction-query-logs.md) around the onset (scripting, replication), if delivered |

How to read the metrics in this table:
- **OpenTelemetry:** run the triage query named in brackets (T1 to T7) from
  [instruction-query-otel-metrics.md](instruction-query-otel-metrics.md#triage-batch); it already applies the right
  function. For a metric without a triage query, apply the
  [query rules](instruction-query-otel-metrics.md#query-rules): `valkey.commands.processed`,
  `valkey.command.calls`, `valkey.command.duration`, `process.cpu.time`,
  `valkey.connections.received`, `system.network.allowance_exceeded` and
  `process.paging.faults` are counters, cumulative over the node's lifetime, so read them
  with `rate(...[5m])` for a per-second value. `valkey.clients.connected`,
  `system.paging.usage` and `valkey.throttling.active` are read directly, and
  `system.network.io.rate` is a histogram, read with `histogram_quantile`.
- **Classic:** counts such as `GetTypeCmds`, `SetTypeCmds` and `NewConnections` with `Sum`
  over a 60-second period ([instruction-query-classic-metrics.md](instruction-query-classic-metrics.md#querying)).

### Step 2: Judge every cause

#### Decision flow

**Inputs.** The client's measured latency (p99 and maximum) or, when the client only
reports timeouts, its command timeout; the onset time; and the client's AZ. Take them
from the operator's request, and ask for any that is missing before judging a cause. In
an investigation, where you cannot ask, report the missing value as the key gap and
check both branches at gate 1.

Then work through the gates on the data from Step 1. Each gate names the cause section
below whose evidence confirms it. Confirm a cause with that evidence before naming it,
and check the lookalike it lists. Several causes can be true at once.

1. **Server side or not.** Compare the server-side latency
   (`SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency`, p99 and `Maximum`
   [classic]; there is no OpenTelemetry equivalent), per node and per minute, with the
   client's latency or timeout. These metrics cover reading the request from the socket,
   queueing, execution and writing the reply, but not the network round trip
   ([AWS blog](https://aws.amazon.com/blogs/database/monitor-server-side-latency-for-amazon-elasticache-for-valkey/)). Pipelining with `CLIENT REPLY` enabled inflates them
   ([which metrics to monitor](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html), "Latency"). Timeouts that hit a small share of
   commands can show in `Maximum` and not in p99, so compare `Maximum` too.
   - Server-side latency close to the client value, or above the client's timeout: go to
     gate 3.
   - Server-side latency well below the client value: go to gate 2.
   - Server `Maximum` above the timeout in only a few minutes: check both branches; both
     can contribute.
   - The metrics return no data (they are documented from ElastiCache for Valkey 7.2, so
     Redis OSS may have none): record the gap and check both branches.
   - Serverless: these metrics also exclude the trip between the client and the endpoint
     ([Serverless troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)), but the per-node signals in gates 2 and 3 do
     not exist there. Use [Serverless caches](#serverless-caches) instead of these gates.
2. **Network and client:**
   1. TLS handshakes under connection churn:
      [TLS handshake on new connections](#tls-handshake-on-new-connections-connection-churn).
   2. Network allowance exceeded, or per-second maximums above 100% of the baseline:
      [Network allowance exceeded](#network-allowance-exceeded). Its fix depends on the
      reason.
   3. The round trip itself, with the cluster healthy (client in another AZ, extra hops
      such as VPC peering), or a client timeout below the round trip:
      [Client-side cause](#client-side-cause-the-cluster-looks-healthy).
   4. Repeated bursts of commands and new connections right after a small stall:
      [retries without backoff](#variant-retries-without-backoff).
3. **In-server.** Check all of these, because several can be true at once:
   1. [Swap](#swap).
   2. [Expensive commands, big keys or long scripts](#expensive-commands-big-keys-or-long-scripts).
   3. Traffic management because of replication links:
      [Traffic management because of unhealthy replication links](#traffic-management-because-of-unhealthy-replication-links).
   4. Queueing on the main thread:
      [Engine saturation](#engine-saturation-across-all-primaries).
   5. [Hot key or hot slot](#hot-key-or-hot-slot).
   6. [Large replies under high traffic](#large-replies-under-high-traffic).
   7. [Evictions on the main thread](#evictions-on-the-main-thread).
   8. [Active defragmentation](#active-defragmentation).
   9. [Snapshot or full sync, online resharding, or big deletes](#snapshot-or-full-sync-online-resharding-or-big-deletes).
4. **None confirmed.** Report each cause as ruled out or unknown, with the missing
   evidence, and name the command or metric that would settle it.

#### Engine saturation across all primaries

**Cause:** The engine's single main thread is saturated, so commands queue.

**Evidence:**
- Main-thread CPU at or near 90% on every primary, compared with the baseline:
  `process.cpu.time` thread.type=main [vended] (T3) or `EngineCPUUtilization` [classic].
  AWS recommends keeping `EngineCPUUtilization` below 90%
  ([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)), and its query examples say that approaching 100%
  the engine is saturated regardless of how many vCPUs the node has. T3 is a percentage
  of one vCPU.
- Throughput up: `valkey.commands.processed` [vended] (T1).
- **Per-command execution time flat** against the baseline (T5, or `*BasedCmdsLatency`), while
  `SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency` rise: commands queue for
  the main thread, they are not slow themselves. The command-family metrics measure only
  the CPU time to execute a command; the server-side latency also includes queueing
  ([Reading the metrics](instruction-query-classic-metrics.md#reading-the-metrics)). Say so with the
  per-command values.
- `valkey.throttling.active` = 1 [vended] or `TrafficManagementActive` = 1 [classic]:
  ElastiCache adjusts the traffic allocated to incoming commands, monitoring or
  replication, when more commands are sent to the node than the engine can process, and
  to keep replication between the primary and its replicas alive. Datapoints of 1 can
  indicate that the node is underscaled; if the value stays at 1 for long periods,
  evaluate whether to scale up or out. If replication is unhealthy at the same time, see
  [Traffic management because of unhealthy replication links](#traffic-management-because-of-unhealthy-replication-links).
- Detailed only, if configured: `rate({"valkey.eventloop.duration", RG}[5m])` is the
  fraction of time the main thread is busy, and AWS says latency rises sharply as it
  approaches 1; `1e6 * rate(valkey.eventloop.duration) / rate(valkey.eventloop.cycles)` is
  the average event loop cycle time, in µs; and
  `rate(valkey.eventloop.command.duration) / rate(valkey.eventloop.duration)` is the share
  of loop time spent executing commands, where a falling share points to engine overhead
  such as replication or defragmentation ([example queries](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-queries.html), "Event loop"); and
  `(rate(valkey.eventloop.duration) - rate(valkey.eventloop.command.duration)) /
  rate(valkey.eventloop.cycles)` is the time per cycle spent outside commands. They
  measure the loop, not each command's wait: a command waits on average about one cycle.
  They are averages over the window, not percentiles. They exist only if the customer already configured detailed monitoring:
  never create it; if they return no series, record a gap. The engine also reports
  `eventloop_duration_max` in `INFO` (from Valkey 7.2, [server.c](https://github.com/valkey-io/valkey/blob/7.2.12/src/server.c)), which
  OpenTelemetry does not export.

**Reading the CPU metrics.** `EngineCPUUtilization` is the engine's single main thread;
`CPUUtilization` is the whole host. Which one to judge depends on the node type:
- On node types that support enhanced I/O, ElastiCache moves network I/O and TLS to
  dedicated threads on the extra cores. `CPUUtilization` then includes that I/O work and
  is not a reliable indicator of the engine's capacity, while `EngineCPUUtilization`
  shows only the main thread and reflects whether the node is near its processing limit
  ([scaling considerations](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-considerations.html)). Judge saturation with `EngineCPUUtilization`; AWS
  recommends it for nodes with 4 or more vCPUs.
- On node types without enhanced I/O, the main thread handles both commands and network
  I/O. The [supported node types](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheNodes.SupportedTypes.html) page lists support per node type in its "Enhanced I/O"
  column. It is "No" for every T type (`t3`, `t4g`) and for the `.large` sizes of `m4`,
  `m5`, `m6g`, `r4`, `r5`, `r6g`, `c7gn` and `c8gn`. It follows the node type, not the
  size: `m7g.large` and `r7g.large` support it, `m6g.large` and `r6g.large` do not.
- For nodes with 2 vCPUs or fewer, AWS recommends judging with `CPUUtilization` against
  `90 / vCPU count` (45% on 2 vCPUs)
  ([which metrics to monitor](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html)).
- After scaling to a node type with enhanced I/O, `EngineCPUUtilization` may decrease and
  `CPUUtilization` may increase, because the I/O work moves off the main thread
  ([scaling considerations](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-considerations.html)). Do not read that change as a new problem: compare
  with a baseline taken on the same node type.

See also [Reading the metrics](instruction-query-classic-metrics.md#reading-the-metrics). T3 excludes I/O
threads. On burstable nodes (`cache.t3`, `cache.t4g`), CPU credit metrics
(`CPUCreditBalance`, `CPUCreditUsage`) have 5-minute datapoints only.

**Distinguish from:** expensive commands, network allowance exceeded, swap (sections
below).

**Fix (operator), by load.** The single main thread is full, so the fix must take work
off that thread; a larger node type does not make the thread faster. Tell the load apart
with the command families on each primary (`SetTypeCmds` against `GetTypeCmds`
[classic], or T6):
- **Write load:** add shards, so the writes are spread over more primaries.
- **Read load:** add replicas, and have clients read from them (read from replica: the
  reader endpoint, which splits connections between the read replicas
  ([endpoints](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Endpoints.html)), or `READONLY` in cluster mode). Replicas take reads only.
- **Expensive commands** among the load: remove or bound them (see
  [Expensive commands](#expensive-commands-big-keys-or-long-scripts)).
- **Scale up only for the I/O offload:** a node type that supports enhanced I/O moves
  network I/O and TLS from the main thread to dedicated threads, and
  `EngineCPUUtilization` may decrease ([scaling considerations](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-considerations.html)). This helps only
  when the current node type does not offload that work: a node type whose "Enhanced
  I/O" column is "No" on the [supported node types](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheNodes.SupportedTypes.html) page, where the main thread
  handles both commands and network I/O.

These fixes apply only when the load is spread across all primaries: they do not help a
hot key (see below).

**Ruled out when:** engine CPU is not high against its baseline on any primary,
connections are stable, and the queueing evidence above is absent. AWS says the tolerance
to high `EngineCPUUtilization` differs for every use case and there is no universal
threshold, and gives 65% (warn) and 90% (high) as example alarm levels
([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)). So below 90%, do not treat a node as saturated or
as healthy from the CPU value alone: judge each cause from its own evidence.

**Agent can apply:** nothing; operator-only for now. Resharding and changing the node
type both add load while they run, so it is not established which capacity change is
safe at this CPU. Report the evidence and the options, and let the operator choose.

#### Expensive commands, big keys or long scripts

**Cause:** O(N) commands (`KEYS`, `HGETALL`/`SMEMBERS`/`LRANGE` on big keys, `SORT`,
scripts) block the single-threaded engine.

**Evidence:**
- One command's average execution time far above the others (`KEYS`,
  `HGETALL`, `SMEMBERS`, `LRANGE`, `SORT`): `valkey.command.duration` divided by
  `valkey.command.calls` [vended] (T5); or one command family's `*BasedCmdsLatency`
  (for example `KeyBasedCmdsLatency`) far above the others [classic].
- Matching slow log entries at the spike times. The slow log records execution time only,
  above `slowlog-log-slower-than` (default 10,000 µs). It names the slow command, not the
  commands queued behind it, and a fast command called at a high rate never appears in
  it, so read T5 or `*BasedCmdsLatency` next to it. On Valkey 8.1 and later,
  `COMMANDLOG GET <n> slow` gives the same with keys.
- `BUSY` replies in `valkey.errors` [vended] with slow log `EVAL*`/`FCALL` entries and a
  high execution time for those commands: a Lua script or function running longer than
  `lua-time-limit`, which is not modifiable; ElastiCache then issues `SCRIPT KILL` and,
  if that fails, restarts the engine
  ([instruction-error-replies.md](instruction-error-replies.md)). `EvalBasedCmdsLatency` [classic] covers only `EVAL`
  and `EVALSHA` (it sums `eval` and `evalsha`, [metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)), so a slow function
  called with `FCALL` does not show in it: for functions, use the slow log and T5
  (`valkey.command.duration` for `FCALL`).

**Distinguish from:** engine saturation (all commands slow together).

**Confirm (operator):** `SLOWLOG GET`, or `COMMANDLOG GET`, to see the keys and the
client: [instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#slow-commands-naming-the-key-and-the-client).
Delivered slow logs redact them.

**Fix (operator):** `SCAN` instead of `KEYS`, and `SSCAN`/`HSCAN`/`ZSCAN` for large data
structures, with bounded reads; shorten the script.

**Agent can apply:** nothing; operator-only.

#### Hot key or hot slot

**Cause:** Key-distribution skew: a hot key, a shared hash tag, or one growing key puts
the load on one shard.

**Evidence:**
- One primary's commands per second and main-thread CPU far above every other primary
  (T1, T3); compare `EngineCPUUtilization` per node and the command-family metrics (for
  example `GetTypeCmds`, `SetTypeCmds`) across nodes [classic]. Quote the value for each node and shard; do
  not call a node an outlier without the numbers. This is key-distribution skew, not
  "a busy node".
- The command family that dominates on that primary names the data type (T6 filtered to
  that shard's primary, `NODE="<node>"`).
- Per-command execution time normal.

**Distinguish from:** an undersized node type (all primaries carry similar load).

**Confirm (operator):** a command that measures access: `HOTKEYS GET` (Valkey 9.2 or
later, and only if `hotkeys-top-k` is above 0 in the parameter group), `CLUSTER SLOT-STATS
ORDERBY CPU-USEC` (Valkey 8.0+, cluster mode, and only if the parameter group has
`cluster-slot-stats-enabled` = `yes`; otherwise it returns an error), `OBJECT FREQ` under
an LFU policy, or application logging of command and key pairs; not `ORDERBY KEY-COUNT`,
which counts keys, not requests. If the shard's memory also grows while its key count is
flat, `--memkeys`/`--bigkeys` instead; never `MONITOR` on a primary:
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#hot-key-one-shard-hot).

**Fix (operator):** client-side caching with a short TTL, splitting the key
(`hot:1..N`), reads from replicas, then decomposing the value.

**Does not help:** scaling up or adding shards does not spread one hot key.

**Agent can apply:** nothing; operator-only.

#### Swap

**Cause:** The node is under memory pressure and uses swap.

**Evidence:**
- `FreeableMemory` close to 0 (below 100 MB), or `SwapUsage` greater than
  `FreeableMemory` [classic]
  ([documentation](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html#metrics-swap-usage)).
- `deriv({"system.paging.usage", "system.paging.state"="used", RG}[30m])` above 0 [vended],
  or a rising `rate({"process.paging.faults", RG}[5m])` [vended]; `MajorPageFaults`
  [classic].
- Hypothesis only: missing datapoints right after a rise in swap or page faults may
  indicate heavy swapping. Consider it only after ruling out a reboot, a node replacement
  or a failover in the events, which also leave gaps. It is not evidence on its own: when
  you report it, say that it is an inference.

**Distinguish from:** engine saturation.

**Fix (operator):**
- Raise `reserved-memory-percent` (read it with
  [instruction-read-parameters.md](instruction-read-parameters.md)) in a custom parameter group; default parameter
  groups cannot be modified. It sets aside part of the node's memory for nondata use:
  client output buffers on replicas, fragmentation, and copy-on-write memory used by a
  forked save. The default is 25%, and AWS says not to reduce it; for production, AWS
  recommends 30% on small and 50% on micro instances
  ([managing reserved memory](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html)).
- Or reduce memory use: TTLs, smaller values, fewer keys.
- A larger node type is justified when neither is enough: `maxmemory` is the node's
  memory minus the reserve ([managing reserved memory](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html)), so a higher reserve leaves
  less room for data. When the dataset plus the reserve no longer fits the node, and
  memory use cannot be reduced, the node is too small for the data.

**Agent can apply:** nothing; operator-only.

#### Network allowance exceeded

**Cause:** The node's network limits queue or drop packets.

**Evidence:**
- Network allowance exceeded above 0:
  `sum by (NODE, "network.allowance_exceeded.reason") (rate({"system.network.allowance_exceeded", RG}[5m]))`
  [vended] (`bandwidth_in`, `bandwidth_out`, `pps`, `conntrack`), or
  `NetworkBandwidthInAllowanceExceeded`, `NetworkBandwidthOutAllowanceExceeded`,
  `NetworkPacketsPerSecondAllowanceExceeded`, `NetworkConntrackAllowanceExceeded`
  [classic].
- `NetworkBaselineUsage*Percentage` above 100 [classic]: on instance types that support
  network burst, the host is consuming burst credits.
- For bursts, `histogram_quantile(0.99, {"system.network.io.rate", RG})` near
  `{"system.network.bandwidth.limit", RG}` per node [vended], or
  `NetworkBaselineMaxUsageInPercentage`/`NetworkBaselineMaxUsageOutPercentage` above 100
  and `NetworkMaxBytesIn`/`NetworkMaxBytesOut` [classic]. These are per-second maximums,
  which capture microbursts that averaged metrics can hide
  ([Reading the metrics](instruction-query-classic-metrics.md#reading-the-metrics)).

**Distinguish from:** engine saturation (CPU high), expensive commands.

**Fix (operator), by reason.** Read the reason first: `network.allowance_exceeded.reason`
[vended], or which of the classic `Network*AllowanceExceeded` metrics is above 0. Then
check whether the traffic is spread across keys: compare network and command rates across
nodes, and per command (T6).
- `conntrack` or `pps` (`NetworkConntrackAllowanceExceeded`,
  `NetworkPacketsPerSecondAllowanceExceeded`) with a high new-connection rate: connection
  churn. Fix: connection pooling; see
  [TLS handshake on new connections](#tls-handshake-on-new-connections-connection-churn).
- `bandwidth_in` or `bandwidth_out` concentrated on one node, from one hot key or one big
  value read repeatedly: fix with client-side caching or splitting the value; see
  [Hot key or hot slot](#hot-key-or-hot-slot).
- Bandwidth bursts from a few large replies, such as `HGETALL` on a big key: fix with
  bounded reads; see [Large replies under high traffic](#large-replies-under-high-traffic).
- Sustained `bandwidth_in` or `bandwidth_out` spread across keys, above the node's
  allowance: a larger node type, because the network bandwidth available to a node
  depends on its instance type ([EC2 network bandwidth](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html)).

**Does not help:** a larger node type for connection churn, for one hot key or big value,
or for a few large replies. Recommend it only in the last case above.

**Agent can apply:** nothing; operator-only.

#### TLS handshake on new connections (connection churn)

**Cause:** Each new connection pays a TLS handshake, so a client that opens a connection
for every request adds that time to every request and loads the engine.

**Evidence:**
- In-transit encryption is on: `TransitEncryptionEnabled` is true in
  `describe_replication_groups` ([ReplicationGroup](https://docs.aws.amazon.com/AmazonElastiCache/latest/APIReference/API_ReplicationGroup.html)). Without it there is no TLS
  handshake, and this cause is ruled out. With `TransitEncryptionMode` = `preferred`,
  plaintext clients are also accepted, so some clients may not use TLS.
- CPU high at the same time. On supported node types, ElastiCache offloads TLS to the I/O
  threads (TLS offloading from Redis 6.2.5), so handshake work shows in `CPUUtilization`,
  and `EngineCPUUtilization` may even decrease ([scaling considerations](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-considerations.html)). On
  nodes with 2 vCPUs or fewer, judge with `CPUUtilization` against `90 / vCPU count`.
  Each new TLS connection costs a handshake, which is CPU work, so many short-lived
  connections raise CPU.
- `conntrack` allowance exceeded together with the high new-connection rate supports
  this cause.
- New connections per second high against the baseline: `valkey.connections.received`
  rate [vended] (T7) or `NewConnections` [classic], while `valkey.clients.connected`
  [vended] or `CurrConnections` [classic] stays flat. A high accept rate with a flat
  connection count means connections are short-lived. On Redis OSS 6 and later,
  `NewConnections` excludes the connections ElastiCache uses for monitoring; on version
  5 or lower, two to four of them are ElastiCache's ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
- `valkey.connections.rejected` at 0 [vended]: the `maxclients` limit was not hit.

**Distinguish from:** the client-side cause below (connections steady, new-connection
rate low), and `maxclients` reached (rejected connections above 0).

**Fix (operator):** connection pooling, and reuse of connections.

**Agent can apply:** nothing; operator-only.

#### Traffic management because of unhealthy replication links

**Cause:** ElastiCache manages traffic by adjusting the traffic allocated to "incoming
commands, monitoring or replication" ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)). It also shapes customer
traffic so that replication between the primary and its replicas stays alive. So traffic
management on a primary can come from its replication links: a saturated replication
link (one connection per replica), an overloaded primary or replica, or a replication
problem in general. The shaped traffic is what the client sees as latency.

**Evidence:**
- Traffic management active on a primary that has replicas: `valkey.throttling.active`
  = 1 [vended] or `TrafficManagementActive` = 1 [classic].
- Together with unhealthy replication on a replica: `ReplicationLag` rising [classic], or
  `valkey.replication.link_healthy` = 0 [vended], or `SaveInProgress` = 1 after a dropped
  link started a full sync.
- And replication traffic high on the primary: `ReplicationBytes` (the bytes the primary
  sends to all its replicas) [classic], or the primary's network out (`NetworkBytesOut`
  [classic], `system.network.io` with `"network.io.direction"="transmit"` [vended]).

**Is a replication link saturated?** Valkey replicates over one connection per replica,
with a second connection only during a dual-channel full synchronization, available from
Valkey 8.0 ([replication](https://valkey.io/topics/replication/)). EC2 limits single-flow traffic to 5 Gbps between
instances that are not in the same cluster placement group
([EC2 network bandwidth](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html)). Check:
- Per replica: `ReplicationBytes` per second, divided by the number of replicas, against
  5 Gbps (625 MB/s).
- The primary's combined transmit throughput,
  `rate({"system.network.io", "network.io.direction"="transmit", RG, NODE="<primary>"}[5m])`
  [vended] or `NetworkBytesOut` [classic]: if it is at the number of replicas multiplied
  by 5 Gbps, the replication connections are saturated.
- The primary's total against its own node allowance:
  `NetworkBandwidthOutAllowanceExceeded` [classic]. On small node types this allowance can
  be below 5 Gbps and is hit first.
- ElastiCache does not document whether its nodes are in a cluster placement group, so
  the 5 Gbps limit is not confirmed for ElastiCache: report a saturated link as a
  hypothesis, with the values.

If the links are not saturated, check whether the primary or the replica is overloaded
(engine CPU, swap, network allowance on that node), and the events for a failover, a node
replacement or a full sync.

**Distinguish from:** engine saturation from client traffic (traffic management with
replication healthy); network allowance exceeded by client traffic (replication a small
share of the node's traffic).

**Fix (operator), by limit:**
- **One replication link saturated** (the primary's replication traffic near the 5 Gbps
  single-flow limit for each replica, `NetworkBandwidthOutAllowanceExceeded` at 0): reduce
  the write volume, or spread the writes over more shards. A node type with more network
  bandwidth does not help: the single-flow limit applies whatever the instance size
  ([EC2 network bandwidth](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html)), and each replica has one replication connection.
- **The primary's own allowance exceeded** (`NetworkBandwidthOutAllowanceExceeded` above
  0): a node type with more network bandwidth.
- **An overloaded primary or replica:** the fix of that node's cause.

**Agent can apply:** nothing; operator-only.

#### Large replies under high traffic

**Cause:** A command that returns a large value is called at a high rate, so the node
spends its time sending replies.

**Evidence:**
- A high call rate for a read command that returns a whole value (`HGETALL`, `LRANGE`,
  `SMEMBERS`, `GET` of a large string) on the node: T6, or `valkey.command.calls` filtered
  to that node [vended].
- Network out high on that node while other nodes are flat, with engine CPU up:
  `NetworkBytesOut` [classic] or `system.network.io` transmit [vended]. A large value read
  at a high rate shows this way, because the reply bytes leave from the node that owns the
  key.

- Outbound bytes per command high: `NetworkBytesOut` or `system.network.io` transmit,
  divided by the call rate on that node.

**Confirm (operator):** `COMMANDLOG GET 128 large-reply` (Valkey 8.1+, node-based) lists
the commands whose replies are larger than `commandlog-reply-larger-than` (default
1048576 bytes, modifiable on ElastiCache; [parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)). Frequent replies below
that size never appear in it. `COMMANDLOG` is unavailable on serverless caches
([restricted commands](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/SupportedCommands.html)):
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#slow-commands-naming-the-key-and-the-client).

**Distinguish from:** expensive commands (one command's execution time far above the
others); a hot key (high request rate on one key, not large replies).

**Fix (operator):** replace whole-value reads with `HMGET`, bounded ranges or `SSCAN`,
or split the value:
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#big-or-growing-key-one-shards-memory-grows-while-its-key-count-stays-flat).

**Agent can apply:** nothing; operator-only.

#### Evictions on the main thread

**Cause:** Evictions take main-thread time, and the commands behind them wait. Choosing
and deleting the keys to evict always runs on the main thread. With
`lazyfree-lazy-eviction` = `no`, freeing the evicted values does too.

**Evidence:**
- Evictions at the spike times, with memory at maxmemory: `valkey.keys.evicted` [vended]
  (T7) or `Evictions` [classic].
- `lazyfree-lazy-eviction` = `no` in the parameter group. The parameter "performs an
  asynchronous delete on evictions" and defaults to `no` in ElastiCache parameter groups
  for Redis OSS and Valkey 7.2. ElastiCache lists it among the parameters removed in
  Valkey 8.0 ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)), and the Valkey 8.0 engine default is `yes`
  ([config.c](https://github.com/valkey-io/valkey/blob/8.0.0/src/config.c#L3070)). So on Valkey 8.0 and later this cause is much less likely, but
  not ruled out: the value there is inferred from the engine default, not documented by
  ElastiCache, and the parameter moves only the freeing of evicted values to a background
  thread. Check the eviction evidence above on every version.
- `maxmemory-eviction-tenacity` (default 10) bounds how long the engine spends on
  eviction at a time: "Decreasing this value may reduce latency at the risk of eviction
  processing effectiveness" ([valkey.conf](https://github.com/valkey-io/valkey/blob/7.2.12/valkey.conf)). It is not in the ElastiCache
  parameter reference. Since Redis OSS 6.2 the eviction loop is incremental and bounded
  this way; before 6.2 it runs until memory is under the limit, so many keys can be
  evicted at once while commands wait.
- The risk is highest on Redis OSS before 6.2, and on Valkey 7.2 and earlier with big
  values; on Valkey 8.0 and later it is much less likely.

**Distinguish from:** engine saturation (no evictions at the spike times).

**Fix (operator):** smaller values, or more memory if the working set grows; set
`lazyfree-lazy-eviction` to `yes` in a custom parameter group, where the parameter exists
(it takes effect immediately).

**Agent can apply:** nothing; operator-only.

#### Active defragmentation

**Cause:** Active defragmentation uses main-thread CPU while it runs.

**Evidence:**
- `activedefrag` = `yes` in the parameter group. Check the defragmentation activity even
  when it is `no`: in Valkey and Redis OSS 7.0 and above, AWS may defragment when
  operationally necessary, regardless of this setting
  ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)).
- Defragmentation activity at the spike times: `valkey.defrag.hits` [vended] or
  `ActiveDefragHits` [classic] (value reallocations per minute), and
  `valkey.defrag.running` [detailed] above 0 (the percentage of CPU that active
  defragmentation intends to use) ([OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html),
  [metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
- Engine CPU up at the same time.
- How much CPU it may take: active defragmentation runs in the engine's periodic cron
  jobs, and `active-defrag-cycle-max` is the maximal effort for defragmentation, in CPU
  percentage of the main thread. In ElastiCache parameter groups for Redis OSS it
  takes 1 to 75 and defaults to 75 ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)); the Valkey engine default is
  25 ([config.c](https://github.com/valkey-io/valkey/blob/7.2.12/src/config.c#L3169)). Valkey 8.1 adds `active-defrag-cycle-us` (default 500), the time spent,
  in microseconds, in each run of the periodic defrag process, which "affects the latency
  impact of active defrag on client commands" ([valkey.conf](https://github.com/valkey-io/valkey/blob/8.1.0/valkey.conf)).

**Distinguish from:** engine saturation from traffic (commands processed up, no
defragmentation activity).

**Fix (operator):** lower `active-defrag-cycle-max`, or set `activedefrag` to `no`, in a
custom parameter group where the parameters exist, or schedule defragmentation off-peak.

**Agent can apply:** nothing; operator-only.

#### Snapshot or full sync, online resharding, or big deletes

**Cause:** A background save, a slot migration or the deletion of a big key takes engine
time at the onset.

**Evidence:**
- Snapshot or full sync: `SaveInProgress` = 1 [classic] or
  `valkey.persistence.rdb.save_in_progress` = 1 [vended] at the onset. AWS says these
  operations "can cause degraded performance" ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)). Check for a backup
  window or a replica resync in the events.
- Online resharding: `ModifyReplicationGroupShardConfiguration` in CloudTrail, or a
  scaling event, at the onset ([instruction-check-events-and-changes.md](instruction-check-events-and-changes.md)).
  AWS recommends resharding off-peak to reduce its latency and throughput impact
  ([online resharding](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/best-practices-online-resharding.html)).
- Big deletes: `DEL` of a big key on Valkey 7.2 or Redis OSS, where
  `lazyfree-lazy-user-del` is `no` and `DEL` frees the memory on the main thread
  ([instruction-recommend-engine-command.md](instruction-recommend-engine-command.md)).

**Fix (operator):** schedule backups off-peak; reshard off-peak; remove big keys with
`UNLINK`.

**Agent can apply:** nothing; operator-only.

#### Client-side cause (the cluster looks healthy)

**Cause:** The client's command or socket timeout is too tight for the full round trip.

**Evidence:**
- Engine CPU low, connections steady, no errors.
- Server latency (`SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency` p99 and
  maximum) normal [classic]. They are the overall server-side latency (socket read,
  queueing, processing, socket write), so the client's network round trip is not in them.
  Never compare a client timeout with them alone; see
  [Reading the metrics](instruction-query-classic-metrics.md#reading-the-metrics).
- The TLS handshake is paid only when a connection is opened, so it matters only with
  connection churn (the section above).
- The round trip itself can be long: cross-AZ traffic, extra network hops such as VPC
  peering, or insufficient bandwidth (see network allowance exceeded). The cache's
  metrics do not include it.
- Compare the client's timeout with its own observed round trip (p99 and maximum); if
  either is unknown, report it as the key missing fact and ask for it.
- Note the client and node AZs from the deployment details. State the client's location
  and any per-shard or per-AZ effect as a hypothesis unless per-shard client
  measurements exist; with several clients, or clients outside the account, say the
  client cannot be located.

**Distinguish from:** connection churn (new connections high; the section above),
engine saturation (CPU high), network allowance exceeded.

**Fix (operator):** size the timeout only from the client's own measured round trip, p99
and maximum: set it above the maximum, with headroom for brief slowdowns. Do not size it
from `SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency`, which leave out the
network round trip, TLS and the client's processing. If the round trip is long because of a cross-AZ
hop, the client must reach a node in its own AZ: colocate the application with the
primary for writes, and for reads connect to a replica in the client's AZ, through that
replica's node endpoint or a client that supports AZ affinity. The reader endpoint does
not do this: it is a DNS record that resolves to one of the replicas in round robin, not
a load balancer, and does not pick one in the client's AZ ([endpoints](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Endpoints.html)). Use it only
to spread read load off the primary.

**Report (required for this cause):** state, in the root cause or the remediation:
- the client's measured round trip, p99 and maximum, or that they are unknown and must be
  measured on the client;
- the client's current timeout;
- the timeout derived from the measured maximum (above it, with headroom), or, if the
  round trip is unknown, that the timeout must be sized from it once it is measured.

**Does not help:** a bigger node. Never recommend one when CPU and latency are normal: a
healthy cluster with client timeouts is a client-side cause.

**Agent can apply:** nothing; operator-only.

##### Variant: retries without backoff

**Cause:** Retries without backoff amplify a brief stall.

**Evidence:**
- Short bursts where command rate and new connections jump far above the steady level
  right after a small latency or CPU blip, then repeat.
- The user-facing request rate did not change.

**Distinguish from:** steady connection churn (no bursts); a real traffic increase
(application requests rose too).

**Fix (operator):** exponential backoff with jitter and a retry cap, so that retries
spread out over time instead of arriving together right after a stall.

## Serverless caches

Use this part instead of Step 1 and Step 2 when the cache is serverless. Serverless caches
publish a smaller set of metrics: no engine or host CPU, no `*BasedCmdsLatency`, no swap,
network allowance, traffic management, replication, defragmentation or `SaveInProgress`
metrics ([serverless metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/serverless-metrics-events-redis.html)). They emit no OpenTelemetry metrics
([OpenTelemetry metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics.html)), log delivery is not supported for them
([log delivery](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Log_Delivery.html)), and they have no parameter group. They also have no metric
per node, per AZ or per slot. The inputs are the same as in the node-based [Decision flow](#decision-flow):
the client's latency or timeout, the onset, and the client's AZ.

These Step 2 causes are judged from signals serverless caches do not publish, so this
part does not use them: swap, traffic management because of replication links, engine
saturation, network allowance exceeded, active defragmentation, and snapshot or full sync
(metrics above); evictions on the main thread and big deletes (they depend on
`lazyfree-*` parameters); online resharding (a replication group operation). The
client-side cause and connection churn apply to both; the gates below say how to read
them here.

### Serverless: collect once

Query the incident window and a baseline window of the same length before the onset.

| Signal | Source |
|---|---|
| Server-side latency, p99 and maximum | `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency` [classic] |
| Throttling and usage | `ThrottledCmds`, `ElastiCacheProcessingUnits` [classic], against `CacheUsageLimits.ECPUPerSecond` (`Minimum`, `Maximum`) from `describe_serverless_caches` |
| Data stored | `BytesUsedForCache` [classic], against `CacheUsageLimits.DataStorage` |
| Commands and ECPUs per command family | `*BasedCmds`, `*BasedCmdsECPUs`, `TotalCmdsCount` [classic] |
| Connections | `CurrConnections`, `NewConnections` [classic] |
| Network | `NetworkBytesIn`, `NetworkBytesOut` [classic] |
| Events and changes at the onset | serverless events, including "Cache limit approaching" ([instruction-check-events-and-changes.md](instruction-check-events-and-changes.md), source type `serverless-cache`); CloudTrail `ModifyServerlessCache` |
| Configuration | from `describe_serverless_caches`: engine and version, `SubnetIds` (their AZs from `describe_subnets`) and `SecurityGroupIds`; the client's AZ, if known |

### Serverless: decision flow

1. **Server side or not.** Compare the server-side latency (p99 and `Maximum`) with the
   client's latency or timeout. These metrics measure latency internal to ElastiCache
   Serverless: the client side and the trip between the client and the endpoint are not
   included ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).
   - Server-side latency flat while the client sees slowness: go to gate 7.
   - Server-side latency up: check gates 2 to 6, then gate 8.
2. **Throttling** (`ThrottledCmds` above 0):
   - `ElastiCacheProcessingUnits` at the configured maximum:
     [Serverless: ECPU usage limit reached](#serverless-ecpu-usage-limit-reached).
   - Below the maximum, with a sudden rise in the request rate:
     [Serverless: workload ramped faster than scaling](#serverless-workload-ramped-faster-than-scaling).
   - Below the maximum, with steady load: gate 5.
3. **A step after a patch or failover** that persists:
   [Serverless: primary moved to another AZ](#serverless-primary-moved-to-another-az).
4. **Expensive commands:**
   [Serverless: expensive commands](#serverless-expensive-commands).
5. **Hot slot or slot memory:**
   [Serverless: hot slot or slot memory](#serverless-hot-slot-or-slot-memory).
6. **Large values or many requests on few connections:**
   [Serverless: large values or many requests on few connections](#serverless-large-values-or-many-requests-on-few-connections).
7. **Client side or path:**
   - The client runs outside the cache's AZs (the AZs of `SubnetIds`): each request
     crosses AZs. Deploy the application in the same AZs as the cache
     ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).
   - `NewConnections` high against the baseline while `CurrConnections` stays flat:
     connection churn. Serverless requests always use a TLS connection, and the first
     request on a new connection is slower than the rest; fix it with connection pooling
     or reuse ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)). The CPU evidence in
     [TLS handshake on new connections](#tls-handshake-on-new-connections-connection-churn)
     does not exist on serverless.
   - Slow connection setup: the security group must allow both 6379 (primary endpoint)
     and 6380 (reader endpoint). Some clients connect to both ports for every new
     connection, even without read from replica ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).
   - Repeated bursts of `TotalCmdsCount` and `NewConnections` right after a small stall,
     while the application's request rate did not change: retries without backoff. Fix:
     exponential backoff with jitter and a retry cap; see
     [Variant: retries without backoff](#variant-retries-without-backoff).
   - Otherwise, a client-side cause. On serverless, its evidence is: server-side latency
     (`SuccessfulReadRequestLatency`/`SuccessfulWriteRequestLatency`, p99 and `Maximum`)
     flat against the baseline, `CurrConnections` steady, `ThrottledCmds` at 0, and no
     error replies. The CPU evidence of the node-based section does not exist here. For
     the inputs to ask for, the round trip and the fix, use
     [Client-side cause](#client-side-cause-the-cluster-looks-healthy), including its
     required report of the client's round trip and timeout.
8. **None of the above, and server-side latency stays high:**
   [Serverless: service-side event](#serverless-service-side-event).
9. **None confirmed.** Report each cause as ruled out or unknown, with the missing
   evidence. State the gaps: serverless has no metric per node, per AZ or per slot.

### Serverless: ECPU usage limit reached

**Cause:** The serverless cache reached its ECPU usage limit.

**Evidence:**
- `ThrottledCmds` > 0 while `ElastiCacheProcessingUnits` sits at
  `CacheUsageLimits.ECPUPerSecond.Maximum` [classic]. Serverless caches have no OTel
  metrics.

**Distinguish from:** the workload ramping faster than serverless scales (no maximum
reached, throttling during a fast ramp; pre-scale with a minimum ECPU limit); one hot
slot above its 30,000 ECPU/s limit (90,000 with read from replica).

**Agent can apply** (follow the rules in [instruction-propose-mitigation.md](instruction-propose-mitigation.md)):
- **Operation:** `ModifyServerlessCache`: `CacheUsageLimits.ECPUPerSecond.Maximum` = a
  higher value, stated in the proposal for the operator to approve.
- **Pre-check (read-only):** `describe_serverless_caches` shows the current maximum
  (record it as the rollback value). `ThrottledCmds` > 0 while
  `ElastiCacheProcessingUnits` sits at that maximum. If processing units stay below the
  maximum, the throttling comes from a fast ramp or from one slot at its own limit
  (30,000 ECPU/s, or 90,000 with read from replica): stop. The operator confirms the load
  is not concentrated on one key or slot.
- **Verify:** `ThrottledCmds` falls to 0; `ElastiCacheProcessingUnits` rises above the
  old maximum.
- **Rollback (operator-run, not by the agent):** `ModifyServerlessCache` with the
  recorded maximum (lowering a limit removes capacity).

### Serverless: workload ramped faster than scaling

**Cause:** The request rate rose faster than ElastiCache Serverless scales.

**Evidence:**
- `ThrottledCmds` above 0 while `ElastiCacheProcessingUnits` stays below the configured
  maximum.
- A sudden rise in `TotalCmdsCount` and `ElastiCacheProcessingUnits` at the onset.
- How fast serverless scales: AWS says it "can typically increase its supported request
  rate quickly, taking up to 10-12 minutes to double the request rate"
  ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)), and that serverless for Valkey 8.0 "can double the
  supported requests per second (RPS) every 2-3 minutes" ([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)). Use the
  figure for the cache's engine and version.

**Fix (operator):** pre-scale: set the minimum ECPU/s to the expected peak. The new
minimum is available within 1 hour, and AWS recommends setting it at least 60 minutes
before the expected event ([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)).

**Does not help:** raising the maximum, which was not reached.

**Agent can apply:** nothing; operator-only.

### Serverless: primary moved to another AZ

**Cause:** After events such as patching or a failover, ElastiCache Serverless can
promote a node in a different AZ to primary. Writes, and reads not served from a
replica, always go to the primary, so a client in a single AZ now crosses AZs
([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).

**Evidence:**
- A step increase in `SuccessfulReadRequestLatency` and `SuccessfulWriteRequestLatency`
  that persists until the primary moves again. AWS calls it expected behavior and says
  it stays within the normal range ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).

**Fix (operator):** enable read from replica in the client, so reads go to a replica in
the client's AZ (the application must accept eventually consistent reads), and deploy
the client in two or more of the cache's AZs. A client spread evenly over two AZs serves
about half of the primary's requests locally ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).

**Agent can apply:** nothing; operator-only.

### Serverless: expensive commands

**Cause:** Commands on large data structures, or long scripts, take much more work than
the rest.

**Evidence:**
- One command family's ECPUs per command (`*BasedCmdsECPUs` divided by `*BasedCmds`)
  far above the other families and above its own baseline, starting at the onset. AWS
  names these metrics for finding long-running commands on serverless
  ([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).
- Serverless has no slow log: name the command family, and recommend logging the
  commands and keys in the application.

**Fix (operator):** as for node-based caches: `SCAN`-family commands and bounded reads,
shorter scripts ([Expensive commands](#expensive-commands-big-keys-or-long-scripts)).

**Agent can apply:** nothing; operator-only.

### Serverless: hot slot or slot memory

**Cause:** Requests or data concentrate in one slot. Serverless supports at most 30K
ECPUs/second per slot (90K with read from replica on `READONLY` connections), and AWS
recommends keeping the key distribution across slots and the traffic across keys as
uniform as possible ([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)). A slot can hold up to 32 GB.

**Evidence:**
- `ThrottledCmds` above 0 while `ElastiCacheProcessingUnits` stays below the maximum,
  with steady load.
- Or the "Cache limit approaching" event: "Slot X is using more than Y% of the per-slot
  limit of 32 GB" ([serverless events](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/serverless-metrics-events-redis.html)).

**Confirm (operator):** `CLUSTER SLOT-STATS` and `CLUSTER GETKEYSINSLOT`, which serverless
supports ([supported commands](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/SupportedCommands.html)); write the recommendation in the form of
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#recommend-a-command-in-this-form).

**Fix (operator):** spread the keys, or the hash tags, over more slots; use read from
replica for reads.

**Does not help:** raising the ECPU maximum. AWS supports the requested scale "at an
aggregate level on the cache", and the 30K ECPUs/second per slot is a separate maximum
([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)).

**Agent can apply:** nothing; operator-only.

### Serverless: large values or many requests on few connections

**Cause:** Large values, or many requests queued on few connections, raise latency
without throttling.

**Evidence:**
- Server-side latency up while `ElastiCacheProcessingUnits` and `ThrottledCmds` stay
  normal.
- `NetworkBytesOut` per command (`NetworkBytesOut` divided by `TotalCmdsCount`) high
  against the baseline, for large values.
- `CurrConnections` low for the request rate, for queued requests.

**Fix (operator):** more connections, shorter pipelines and smaller values.

**Agent can apply:** nothing; operator-only.

### Serverless: service-side event

**Cause:** A service-side event, such as scaling or patching, which customers do not see
as an event.

**Evidence:** none of the causes above fits, and the server-side latency stays high. AWS:
some variability and occasional spikes are not a cause for concern; if the `Average`
statistic shows a sharp increase and persists, check the Health Dashboard and your
Personal Health Dashboard, and if necessary open a support case
([troubleshooting](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/wwe-troubleshooting.html)).

**Fix (operator):** check the Health Dashboards; open a support case if the increase
persists. Report it as an inference, with the gaps: serverless has no metric per node,
per AZ or per slot.

**Agent can apply:** nothing.
