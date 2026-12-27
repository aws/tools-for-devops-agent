# Memory pressure

Load this file when memory use on the cache is high or growing, an alarm fires on a
memory metric, writes fail with an `OOM` error reply, or keys are evicted.

This runbook covers Valkey and Redis OSS caches, node-based and serverless. It does not
cover Memcached, which has no eviction policy setting (it always evicts in LRU order).

Metric tags **[vended]**, **[detailed]** and **[classic]** are explained in
[instruction-query-otel-metrics.md](instruction-query-otel-metrics.md#tier-tags).

Two memory limits apply to a node-based cache:
- **`maxmemory`**, which equals the node's advertised memory minus the reserve set by
  `reserved-memory-percent`. The reserve defaults to 25% and is set aside for client
  output buffers on replicas, memory lost to fragmentation, and the copy-on-write memory
  of a forked save
  ([managing reserved memory](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html)).
  `DatabaseMemoryUsagePercentage` is `used_memory` / `maxmemory`
  ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
  At the limit, `maxmemory-policy` decides. The parameter reference describes it as "The
  eviction policy for keys when maximum memory usage is reached", with the default
  `volatile-lru` ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)).
  On the Valkey eviction page, `volatile-lru` "Removes least recently used keys with a
  time-to-live (TTL) set", `noeviction` means "New values aren't saved when memory limit
  is reached", and the `volatile-*` policies "behave like `noeviction` if there are no
  keys to evict matching the prerequisites"
  ([Valkey eviction policies](https://valkey.io/topics/lru-cache/)).
- **The host's memory.** `FreeableMemory` "close to 0 (i.e., below 100MB)" or `SwapUsage`
  greater than `FreeableMemory` "indicates a node is under memory pressure"
  ([which metrics to monitor](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html)).

Evictions are not a fault by themselves: "Evictions aren't necessarily indicative of an
issue or degraded performance. Some workloads expect or rely on evictions"
([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)).

This runbook has two parts. Use the one for the cache's deployment type (from
[instruction-discover-deployment.md](instruction-discover-deployment.md)):
- [Node-based caches](#node-based-caches): Step 1 (collect once) and Step 2 (decision flow
  and causes).
- [Serverless caches](#serverless-caches): its own collect table, decision flow and
  causes, because a serverless cache has a data storage maximum instead of `maxmemory`
  and does not emit the node-based signals.

## Node-based caches

### Step 1: Collect once

Every cause below is judged from this one batch. Query the incident window and a
baseline window of the same length before the onset. Break every metric down by node and
shard: group-level aggregates hide skew.

| Signal | Source |
|---|---|
| Memory % of maxmemory per node | `valkey.memory.used` / `valkey.memory.max` [vended] (T2); `DatabaseMemoryUsagePercentage` [classic] |
| Memory that counts toward eviction | `valkey.memory.used` minus `valkey.memory.not_counted_for_evict`, against `valkey.memory.max` [vended]; `DatabaseMemoryUsageCountedForEvictPercentage` [classic] |
| Dataset against total | `valkey.memory.used.dataset` and `valkey.memory.used` [vended]; `UsedMemoryDataset` and `BytesUsedForCache` [classic] (`UsedMemoryDataset` is available on Valkey 7.2 and later, and Redis OSS 4.0 and later) |
| Overhead by kind | `valkey.memory.clients.normal`, `valkey.memory.clients.replica`, `valkey.memory.replication_buffers`, `valkey.memory.replication_backlog`, `valkey.memory.used.overhead` [detailed] |
| Memory growth per shard | `deriv({"valkey.memory.used", RG, SHARD="<shard>"}[30m])`, in bytes per second [vended] |
| Projection | `100 * predict_linear({"valkey.memory.used", RG}[1h], 3600) / on (NODE) group_left max by (NODE) ({"valkey.memory.max", RG})` [vended]. Above 100 means the node reaches maxmemory within an hour |
| Key count | `CurrItems` [classic] |
| Keys with a TTL | `CurrVolatileItems` [classic] |
| Evictions and expirations | `valkey.keys.evicted`, `valkey.keys.expired` [vended] (T7); `Evictions` [classic] |
| Error replies by type | `valkey.errors` by `valkey.error.type`, including `OOM` [vended] (T4); `ErrorCount` [classic] (total, no type) |
| Hit rate | `CacheHitRate`, `CacheHits`, `CacheMisses` [classic] |
| Fragmentation | `valkey.memory.allocator_frag_ratio`, `valkey.memory.fragmentation_ratio` [vended]; `AllocatorFragmentationRatio`, `AllocatorFragmentationBytes`, `MemoryFragmentationRatio` [classic] |
| Host memory and swap | `system.memory.usage` state=free, `system.paging.usage` state=used, `process.paging.faults` [vended]; `FreeableMemory`, `SwapUsage`, `MajorPageFaults` [classic] |
| Background save | `valkey.persistence.rdb.save_in_progress` [vended]; `SaveInProgress` [classic] |
| Role of each node | `valkey.replication.is_primary` [vended]; `IsMaster` [classic] |
| Configuration | from `describe_replication_groups` and `describe_cache_clusters`: engine version, node type, cluster mode, shards, replicas per shard |
| Events and changes at the onset | [instruction-check-events-and-changes.md](instruction-check-events-and-changes.md), including parameter group changes and `ModifyReplicationGroupShardConfiguration` in CloudTrail |
| Parameters | `maxmemory-policy`, `reserved-memory-percent`, `activedefrag`, `client-output-buffer-limit-normal-hard-limit` ([instruction-read-parameters.md](instruction-read-parameters.md)) |

How to read the metrics in this table:
- **OpenTelemetry:** run the triage query named in brackets (T2, T4, T7) from
  [instruction-query-otel-metrics.md](instruction-query-otel-metrics.md#triage-batch). For
  the others apply the [query rules](instruction-query-otel-metrics.md#query-rules).
  `valkey.keys.evicted`, `valkey.keys.expired` and `process.paging.faults` are counters:
  read them with `rate(...[5m])`.
- **Classic:** counts such as `Evictions` with `Sum` over a 60-second period
  ([instruction-query-classic-metrics.md](instruction-query-classic-metrics.md#querying)).

### Step 2: Judge every cause

#### Decision flow

**Inputs.** The onset; the symptom the operator reports (`OOM` replies, evicted keys,
high memory, or an alarm); the shard or node, if known; and whether the data can be lost
if it is evicted. Take them from the operator's request, and ask for any that is missing
before recommending a change to the eviction policy. In an investigation, where you
cannot ask, report the missing value as a gap and state the condition with the
recommendation.

Then work through the gates on the data from Step 1. Each gate names the cause section
below whose evidence confirms it. Confirm a cause with that evidence before naming it,
and check the lookalike it lists. Several causes can be true at once.

1. **Which limit:**
   - **Evictions alone** (memory at maxmemory, evictions above 0 (T7), and no `OOM`
     replies, no hit-rate drop (`CacheHitRate` [classic] against the baseline) and no
     symptom reported by the operator) are expected behavior. Report it as a cache that
     evicts, with the values, and go no further.
   - Otherwise, memory near maxmemory (T2), `OOM` replies (T4), or evictions (T7) with a
     hit-rate drop or a reported symptom: gates 2 to 5.
   - `FreeableMemory` and `SwapUsage` as in the introduction:
     [Host memory exhausted](#host-memory-exhausted-swap). Check
     [Fragmentation](#fragmentation) in this branch too: fragmentation is memory the host
     uses beyond `used_memory`, so it does not raise `DatabaseMemoryUsagePercentage`; it
     shows as `FreeableMemory` falling while a fragmentation ratio rises.
   - None of these: memory is not the cause of the reported symptom. Use the runbook for
     that symptom.
2. **One shard or all:** quote memory % for every primary (T2).
   - One primary well above the others:
     [Memory grows on one shard](#memory-grows-on-one-shard) and [Big keys](#big-keys).
   - All primaries in a similar range, or a cache with one shard (cluster mode disabled):
     gate 3.
3. **Dataset or overhead:** compare `valkey.memory.used.dataset` with `valkey.memory.used`
   (or `UsedMemoryDataset` with `BytesUsedForCache`).
   - The gap between them grows: [Overhead, not data](#overhead-not-data).
   - The dataset grows with the key count: [Dataset outgrows memory](#dataset-outgrows-memory).
   - The dataset grows faster than the key count (dataset bytes per item,
     `UsedMemoryDataset` / `CurrItems` [classic], rising against the baseline):
     [Big keys](#big-keys). This is reachable without a hot shard.
4. **What the application sees:**
   - `OOM` replies: [Writes rejected at maxmemory](#writes-rejected-at-maxmemory-oom).
   - Evicted keys: [Evictions](#evictions). Latency while keys are evicted:
     [Evictions on the main thread](runbook-latency-and-timeouts.md#evictions-on-the-main-thread).
5. **Fragmentation:** `valkey.memory.allocator_frag_ratio`, `AllocatorFragmentationRatio`
   or `MemoryFragmentationRatio` rising against the baseline, whether or not memory is
   near maxmemory: [Fragmentation](#fragmentation).
6. **None confirmed.** Report each cause as ruled out or unknown, with the missing
   evidence, and name the command or metric that would settle it.

#### Memory grows on one shard

**Cause:** In cluster mode a hash slot is served by a single node, and keys that share a
hash tag are stored in the same slot
([cluster specification](https://valkey.io/topics/cluster-spec/)). So the keys of one slot,
for example all the keys that share a hash tag, or one large key, take their memory from
one shard's primary.

**Evidence:**
- One primary's memory well above the others (quote each): T2 per node [vended].
- Memory that grows on one shard while its key count (`CurrItems` [classic]) does not
  grow with it: the `deriv` and `predict_linear` queries above [vended]. Project when it
  reaches maxmemory.

**Distinguish from:** uniform memory pressure (all primaries similar; gate 3).

**Confirm (operator):** to name the key, and to find many keys concentrated in one slot,
use the commands in
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#big-or-growing-key-one-shards-memory-grows-while-its-key-count-stays-flat)
and
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#many-keys-concentrated-on-one-shard-memory-and-key-count-both-high).

**Fix (operator):** the removal and trimming commands, and the guidance on the data
owner's confirmation, are in
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#big-or-growing-key-one-shards-memory-grows-while-its-key-count-stays-flat).
For keys that share a hash tag, use a hash tag that spreads them over more slots.

**Does not help:** resharding when one slot holds most of the keys, because a single
node serves a slot.

**Agent can apply:** nothing; operator-only. The fixes are data commands or application
changes.

#### Big keys

**Cause:** A few keys hold a large share of the node's memory. A key is big by that share
(its bytes against `valkey.memory.max`), not by a fixed size, which depends on the
workload.

**Evidence:**
- Dataset bytes per item (`UsedMemoryDataset` / `CurrItems` [classic]) rising against the
  baseline: memory grows faster than the key count.

**Distinguish from:** many small keys (dataset bytes per item flat).

**Confirm (operator) and fix (operator):** the samplers (`--memkeys`, `--bigkeys`), the
removal commands and the guidance on splitting a value are in
[instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#big-or-growing-key-one-shards-memory-grows-while-its-key-count-stays-flat).

**Agent can apply:** nothing; operator-only. The fixes are data commands or application
changes.

#### Overhead, not data

**Cause:** Memory goes to buffers and internal structures, not to the dataset.

**Evidence:**
- The gap `valkey.memory.used` minus `valkey.memory.used.dataset` [vended], or
  `BytesUsedForCache` minus `UsedMemoryDataset` [classic], grows against the baseline
  while the key count (`CurrItems`) does not. `valkey.memory.used.dataset` is "the memory
  used by the dataset, which is used memory minus overhead"
  ([OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html)),
  and `UsedMemoryDataset` excludes "overhead such as replication buffers, client output
  buffers, and internal metadata"
  ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
- Which kind (detailed metrics, if enabled): `valkey.memory.clients.normal`,
  `valkey.memory.clients.replica`, `valkey.memory.replication_buffers`,
  `valkey.memory.replication_backlog` [detailed]. Without them, say that the kind is not
  confirmed.
- Part of this memory does not count toward eviction: `valkey.memory.not_counted_for_evict`
  is "the used memory that is not counted for key eviction, which is mainly transient
  replica and append-only file (AOF) buffers", and `valkey.memory.used` minus it, against
  `valkey.memory.max`, is the memory that counts
  ([OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html)).
- When this memory fills the node, `OOM` replies can occur while evictions are above 0,
  because evicting keys cannot free it: see
  [Writes rejected at maxmemory](#writes-rejected-at-maxmemory-oom).

**Distinguish from:** dataset growth (the dataset line rises with the key count).

**Fix (operator):**
- `client-output-buffer-limit-normal-hard-limit` (default 0, no hard limit; modifiable in
  a custom parameter group): when a client's output buffer reaches the limit, "the client
  will be disconnected"
  ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)).
  Valkey documents these limits as a way to disconnect clients "that are not reading data
  from the server fast enough"
  ([valkey.conf](https://github.com/valkey-io/valkey/blob/8.0.0/valkey.conf)). State the
  cost: that client's connection is dropped.
- A larger `reserved-memory-percent` leaves more room for buffers, and since `maxmemory`
  is the advertised memory minus the reserve, it also lowers `maxmemory`. AWS keeps 25%
  as the default and says not to reduce it. It names the cases for increasing it: 30% on
  small and 50% on micro instances, a forked bgsave or full sync, and when AWS Support
  directs it
  ([managing reserved memory](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html)).
  Change it in a custom parameter group: default parameter groups cannot be modified.

**Agent can apply:** nothing; operator-only. A larger `reserved-memory-percent` lowers
`maxmemory`, and an output buffer limit disconnects clients.

#### Dataset outgrows memory

**Cause:** Memory is near maxmemory on every primary and grows along with the key count:
the dataset no longer fits.

**Evidence:**
- Every primary's memory % within a similar range (quote each) [vended] (T2); no hot
  shard.
- `CurrItems` rising with memory on every primary [classic], and the dataset line
  (`valkey.memory.used.dataset`) rising with it.
- `CurrVolatileItems` far below `CurrItems`: most keys have no TTL [classic]
  (`CurrVolatileItems` is the number of keys that have a TTL).
- Evictions (T7) under an eviction policy, or `OOM` errors under `noeviction`.
  Evictions with expirations flat rule out TTL expiry.

**Fix (operator):** AWS: "For cluster mode disabled, scaling up to the next available
node type provides more memory capacity. However, for cluster mode enabled, scaling out"
is the appropriate solution; TTLs on the keys are another way to control the growth of
the dataset; CloudWatch alarms at different levels of `DatabaseMemoryUsagePercentage`
give notice before more memory is needed
([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)).
Adding capacity raises the bill, so recommend it only when this cause is confirmed.

**Agent can apply:** nothing; operator-only. More capacity raises the bill, and the agent
never removes capacity to roll it back.

#### Writes rejected at maxmemory (`OOM`)

**Cause:** Memory is at maxmemory and no key can be evicted, so writes are rejected. The
error reply is `OOM command not allowed when used memory > 'maxmemory'`
([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)).

**Evidence:**
- Memory at ~100% of maxmemory: T2 [vended] or `DatabaseMemoryUsagePercentage` [classic].
- `OOM` error replies increased: `valkey.errors` with `valkey.error.type="OOM"` [vended]
  (T4).
- Evictions are 0 (quote the value): `valkey.keys.evicted` [vended] or `Evictions`
  [classic].
- `maxmemory-policy` is `noeviction`; or it is a `volatile-*` policy and
  `CurrVolatileItems` [classic] is 0 (no key has a TTL). The default of
  `maxmemory-policy` is `volatile-lru`
  ([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)).
- The affected nodes are primaries: `valkey.replication.is_primary` = 1 [vended] or
  `IsMaster` = 1 [classic]. With `noeviction`, rejecting new values "applies to the
  primary database" when a database uses replication
  ([Valkey eviction policies](https://valkey.io/topics/lru-cache/)).

**Ruled out when:** there are no `OOM` replies. Evictions above 0 do not rule it out:
when memory that does not count toward eviction (`valkey.memory.not_counted_for_evict`)
fills the node, evicting keys cannot free enough, and writes are rejected while
evictions are above 0. Judge [Overhead, not data](#overhead-not-data) for that case.

**Fix (operator):** the options depend on the keys:
- More capacity (see [Dataset outgrows memory](#dataset-outgrows-memory)).
- TTLs on the keys, with a `volatile-*` policy: `volatile-lru` "Removes least recently
  used keys with a time-to-live (TTL) set"
  ([Valkey eviction policies](https://valkey.io/topics/lru-cache/)).
- `allkeys-lru`, which "removes least recently used (LRU) keys"
  ([Valkey eviction policies](https://valkey.io/topics/lru-cache/)),
  **only if the data can be lost**: it can evict any key. Do not recommend it for login
  sessions or other state that exists only in the cache. State that condition with the
  recommendation.
- If one collection keeps growing, trim or expire it first
  ([Memory grows on one shard](#memory-grows-on-one-shard)).
- The policy is set in a custom parameter group: default parameter groups cannot be
  modified.

**Report (required for a policy change):** state the current `maxmemory-policy`,
`CurrVolatileItems` against `CurrItems`, and the condition that the data can be lost.

**Agent can apply:** nothing; operator-only. A policy change makes the engine evict keys
that may exist nowhere else.

#### Evictions

**Cause:** Keys are evicted because memory reached `maxmemory`, and the application
misses them.

**Evidence:**
- Evictions above 0 and rising while memory sits at the maximum: `valkey.keys.evicted`
  [vended] (T7) or `Evictions` [classic] ("The number of keys that have been evicted due
  to the maxmemory limit").
- Evictions while memory % looks below 100: compare `valkey.memory.used` minus
  `valkey.memory.not_counted_for_evict` with `valkey.memory.max` [vended], or
  `DatabaseMemoryUsageCountedForEvictPercentage` [classic].
- Expirations flat: `valkey.keys.expired` [vended] (T7).
- The hit rate falls (`CacheHitRate` [classic]). AWS: a low hit rate means "a significant
  amount of keys are evicted, expired, or don't exist", so evictions with flat
  expirations separate evicted keys from the other two
  ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
- AWS also notes that "High volumes of evictions generally lead to high
  EngineCPUUtilization"
  ([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)):
  check [Evictions on the main thread](runbook-latency-and-timeouts.md#evictions-on-the-main-thread)
  when latency rises with them.

**Distinguish from:** TTL expiry (expirations up, evictions 0).

**Ruled out when:** evictions are 0 and memory is well below maxmemory.

**Fix (operator):** evictions are not necessarily a problem; some workloads rely on them.
If the workload is not designed for evictions, the recommended approach is CloudWatch
alarms on `DatabaseMemoryUsagePercentage` and more memory capacity (see
[Dataset outgrows memory](#dataset-outgrows-memory)).

**Agent can apply:** nothing; operator-only. More memory is judged in
[Dataset outgrows memory](#dataset-outgrows-memory).

#### Fragmentation

**Cause:** Allocator fragmentation wastes memory: the host uses it beyond `used_memory`.

**Evidence:**
- `valkey.memory.allocator_frag_ratio` [vended], or `AllocatorFragmentationRatio` and
  `AllocatorFragmentationBytes` [classic], rising against the baseline. It isolates the
  fragmentation that the `activedefrag` parameter can address, unlike
  `valkey.memory.fragmentation_ratio` / `MemoryFragmentationRatio`, which include
  OS-level overhead
  ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).
  Check all three against the baseline.
- `DatabaseMemoryUsagePercentage` does not show it, because `used_memory` counts only the
  memory the allocator hands out. It shows as `FreeableMemory` falling [classic] while a
  fragmentation ratio rises, so a fragmented node can approach swap with the memory
  percentage flat.

**Fix (operator):** set `activedefrag` to `yes` in a custom parameter group; it takes
effect immediately. On Valkey and Redis OSS 7.0 and above, AWS may defragment
automatically when operationally necessary, regardless of this setting
([parameters](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html)).
Active defragmentation uses engine CPU: see
[Active defragmentation](runbook-latency-and-timeouts.md#active-defragmentation).

**Agent can apply** (follow the rules in [instruction-propose-mitigation.md](instruction-propose-mitigation.md)):
- **Operation:** `ModifyCacheParameterGroup`: `activedefrag` = `yes` in the cache's
  custom parameter group. A default group (`default.*`) cannot be modified: give the
  manual steps instead.
- **Pre-check (read-only):**
  - `describe_cache_parameters` on the group, without a `Source` filter: `activedefrag` is
    `no` (record it as the rollback value), and the current `active-defrag-cycle-max`, the
    largest share of the main thread, in percent, that defragmentation may use. Quote both
    in the proposal.
  - `describe_cache_clusters` lists the clusters that use the group: name them in the
    proposal, because the change applies to all of them.
  - The fragmentation evidence above is present.
  - Defragmentation is not already running (`valkey.defrag.hits` or `ActiveDefragHits` is
    0), because AWS may defragment on its own on Valkey and Redis OSS 7.0 and above.
  - CPU headroom on every node of those clusters: the peak main-thread CPU over the
    incident window (T3, or `EngineCPUUtilization` with `Maximum`) plus
    `active-defrag-cycle-max` is below 90%, the level AWS recommends keeping
    `EngineCPUUtilization` below
    ([monitoring best practices](https://aws.amazon.com/blogs/database/monitoring-best-practices-with-amazon-elasticache-for-redis-using-amazon-cloudwatch/)).
    If it is not, stop and say why: lowering `active-defrag-cycle-max` first is a separate
    change for the operator to approve.
- **Verify:** over at least 5 one-minute datapoints after the change, quoted against the
  pre-check:
  - `valkey.defrag.hits` or `ActiveDefragHits` above 0: defragmentation is running.
  - Server-side latency (`SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency`,
    p99 and maximum) not worse than at the pre-check.
  - Main-thread CPU (T3, or `EngineCPUUtilization`) below 90% on every node. A rise below
    that level is expected, because defragmentation uses main-thread CPU.
  - `AllocatorFragmentationBytes` does not rise. It falls slowly, so do not require it to
    fall within the window.

  If the latency is worse, or main-thread CPU reaches 90%, say so and propose the rollback.
- **Rollback:** `ModifyCacheParameterGroup` with the recorded value (`no`). It removes no
  capacity, so the agent applies it when the operator asks.

#### Host memory exhausted (swap)

**Cause:** The node is under memory pressure at the host level, as AWS defines it in the
introduction. During a forked bgsave or full sync, Valkey and Redis OSS memory usage can
"double (or more)", and if `FreeableMemory` is not enough for it, ElastiCache switches to
a forkless save, which "can add client latencies"
([managing reserved memory](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/redis-memory-management.html)).

**Evidence:**
- `FreeableMemory` below 100 MB, or `SwapUsage` greater than `FreeableMemory`
  [classic]. `MajorPageFaults`: "High values indicate that the engine is actively
  swapping and experiencing memory pressure that can degrade performance"
  ([host-level metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.HostLevel.html)).
  `system.paging.usage` and `process.paging.faults` [vended].
- Whether a background save ran at the same time: `SaveInProgress` = 1 [classic], or
  `valkey.persistence.rdb.save_in_progress` [vended].
- Fragmentation against the baseline: `valkey.memory.allocator_frag_ratio` [vended];
  `AllocatorFragmentationRatio`, `MemoryFragmentationRatio` [classic]. If a ratio rose
  while `FreeableMemory` fell, judge [Fragmentation](#fragmentation) as well: it can be
  part of the same incident, and the memory percentage does not show it.

The lookalike (engine saturation) and the fix are in
[Swap](runbook-latency-and-timeouts.md#swap), where they are kept.

**Agent can apply:** nothing; operator-only. A larger `reserved-memory-percent` lowers
`maxmemory`, a larger node raises the bill and the agent never removes capacity to roll
it back, and using less memory is an application change.

## Serverless caches

Use this part instead of Step 1 and Step 2 when the cache is serverless. Serverless
caches do not emit OpenTelemetry metrics
([OpenTelemetry metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics.html)),
and their CloudWatch dimension name is `clusterId`, which is the cache name
([serverless metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/serverless-metrics-events-redis.html)).
A serverless cache's `maxmemory-policy` is `volatile-lru`
([configuration and limits](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/RedisConfiguration.html)):
only items with a TTL are evicted. The limits are the data storage maximum, if the
operator set one (`CacheUsageLimits.DataStorage` from `describe_serverless_caches`,
expressed in GB
([API reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/APIReference/API_CacheUsageLimits.html))),
and the per-slot limit of 32 GB.

### Serverless: collect once

Query the incident window and a baseline window of the same length before the onset.

| Signal | Source |
|---|---|
| Data stored | `BytesUsedForCache` [classic], against `CacheUsageLimits.DataStorage` (`Minimum`, `Maximum`, `Unit`) from `describe_serverless_caches` |
| Items and keys with a TTL | `CurrItems`, `CurrVolatileItems` [classic] |
| Evictions | `Evictions` [classic] |
| Hit rate | `CacheHitRate` (a ratio from 0 to 1 on serverless), `CacheHits`, `CacheMisses` [classic] |
| Events and changes at the onset | serverless events, including "Limits updated" and "Cache limit approaching" ([instruction-check-events-and-changes.md](instruction-check-events-and-changes.md), source type `serverless-cache`); CloudTrail `ModifyServerlessCache` |
| Configuration | from `describe_serverless_caches`: engine and version, `CacheUsageLimits` |

### Serverless: decision flow

1. **Data storage maximum:** `BytesUsedForCache` at the configured maximum, or the
   maximum changed at the onset (CloudTrail `ModifyServerlessCache`, "Limits updated"
   event):
   [Serverless: data storage maximum reached](#serverless-data-storage-maximum-reached).
2. **One slot:** the "Cache limit approaching" event ("Slot <X> is using more than <Y>% of
   the per-slot limit of 32 GB"), or `OOM` replies with no data storage maximum
   configured:
   [Serverless: one slot near its 32 GB limit](#serverless-one-slot-near-its-32-gb-limit).
3. **None confirmed.** Report each cause as ruled out or unknown, with the missing
   evidence.

### Serverless: data storage maximum reached

**Cause:** The cache reached the data storage maximum. AWS: "When you set a cache data
storage maximum and your cache data storage hits the maximum, ElastiCache will begin
evicting data in your cache that has a Time-To-Live (TTL) set, using the LRU logic. If
there is no data that can be evicted, then requests to write additional data will receive
an Out Of Memory (OOM) error message"
([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)).

**Evidence:**
- `BytesUsedForCache` at `CacheUsageLimits.DataStorage.Maximum` (convert the maximum from
  GB to bytes, and quote both values) [classic].
- `Evictions` above 0 (keys with a TTL evicted), or `OOM` replies reported by the
  operator with `CurrVolatileItems` at 0 (nothing to evict).
- A hit-rate drop that follows the evictions.
- The maximum changed at the onset: CloudTrail `ModifyServerlessCache`, and the "Limits
  updated for the cache" event.
- AWS recommends a CloudWatch alarm at 75% of the maximum limit you set.

**Distinguish from:** a cache with no data storage maximum (the behavior above applies
when one is set). A slot at its 32 GB limit also rejects writes with `OOM`, with no
maximum set: see
[Serverless: one slot near its 32 GB limit](#serverless-one-slot-near-its-32-gb-limit).

**Pre-check (operator), before raising the maximum:** a higher maximum raises the bill,
so it needs the same check as any capacity change. Confirm that the growth is many keys,
not one collection that is never trimmed or a hash tag that concentrates data:
`CurrItems` rises together with `BytesUsedForCache` [classic]. If bytes per item
(`BytesUsedForCache` / `CurrItems`) rise instead, a higher maximum only delays the
`OOM`: find the collection or the slot first (the commands are in
[Serverless: one slot near its 32 GB limit](#serverless-one-slot-near-its-32-gb-limit)).

**Fix (operator):** after the pre-check, raise `CacheUsageLimits.DataStorage.Maximum`
with `ModifyServerlessCache` (AWS: the maximum controls cache costs, so state the new
value), or reduce the data (TTLs, deleting keys). Confirm afterwards that `BytesUsedForCache`
rises above the old maximum and that `Evictions` and `OOM` replies stop. The rollback is
the maximum recorded from `describe_serverless_caches` before the change, run by the
operator (lowering a limit removes capacity).

**Does not help:** raising the ECPU maximum, which is a separate limit.

**Agent can apply** (follow the rules in [instruction-propose-mitigation.md](instruction-propose-mitigation.md)):
- **Operation:** `ModifyServerlessCache`: `CacheUsageLimits.DataStorage.Maximum` = a
  higher value, stated in the proposal for the operator to approve. Send the full
  `CacheUsageLimits`, with the current `ECPUPerSecond` values unchanged.
- **Pre-check (read-only):** the pre-check above, with the values quoted.
  `describe_serverless_caches` shows the current limits (record the storage maximum as
  the rollback value), `BytesUsedForCache` sits at that maximum, and `CurrItems` rises
  together with `BytesUsedForCache`. If bytes per item rise, or the "Cache limit
  approaching" event names a slot, stop: the operator finds the collection or the slot
  first.
- **Verify:** over at least 5 one-minute datapoints after the change, `BytesUsedForCache`
  rises above the old maximum and `Evictions` falls to 0; the operator confirms that the
  `OOM` replies stopped.
- **Rollback (operator-run, not by the agent):** `ModifyServerlessCache` with the
  recorded maximum (lowering a limit removes capacity).

### Serverless: one slot near its 32 GB limit

**Cause:** One slot holds so much data that it approaches the 32 GB per-slot limit. A slot
at its limit rejects writes with `OOM` even when no data storage maximum is set, so do
not stop at "no maximum configured".

**Evidence:** the "Cache limit approaching" event: "Slot <X> is using more than <Y>% of the
per-slot limit of 32 GB"
([serverless events](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/serverless-metrics-events-redis.html)).

**Confirm (operator):** `CLUSTER SLOT-STATS` and `CLUSTER GETKEYSINSLOT`, which
serverless caches support
([supported commands](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/SupportedCommands.html));
see
[Serverless: hot slot or slot memory](runbook-latency-and-timeouts.md#serverless-hot-slot-or-slot-memory).
`CLUSTER SLOT-STATS` has no memory statistic: it ranks slots by `KEY-COUNT` (or by CPU
and network, if enabled), so it finds slots with many keys, not slots with a few large
values. Those need `--bigkeys`-style sampling or application knowledge, because `MEMORY`
commands are blocked on serverless
([instruction-recommend-engine-command.md](instruction-recommend-engine-command.md#blocked-on-serverless)).

**Fix (operator):** AWS: "your application should ensure that key distribution across
Valkey or Redis OSS slots and traffic across keys is as uniform as possible"
([scaling](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Scaling-serverless.html)).
Spread the keys, or the hash tags, over more slots.

**Agent can apply:** nothing; operator-only. Spreading keys over more slots is an
application change.
