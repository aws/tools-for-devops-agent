# ElastiCache engine error replies

The customer may quote the error, or it shows in `valkey.errors` by `valkey.error.type`
(node-based Valkey; the type is the first word of the reply). Classic `ErrorCount`
gives the total of failed commands without the type. Confirm the cause with the listed
evidence before reporting it.

| Error prefix | Meaning | Confirm with | Fix (operator-run) |
|---|---|---|---|
| `OOM` | Write rejected (see [runbook-memory-pressure.md](runbook-memory-pressure.md)): memory at maxmemory and nothing evictable (`noeviction`, or `volatile-*` with no keys that have a TTL; on serverless, the data storage maximum or a slot's 32 GB limit) | Memory ~100%, evictions 0, `maxmemory-policy`, `CurrVolatileItems` | Add capacity, add TTLs and use a `volatile-*` policy, or `allkeys-lru` only if the data can be lost (not for login sessions or other state that exists only in the cache); trim a growing collection |
| `MOVED` / `ASK` | Cluster redirect to the node that owns the slot | Rate: a client may send a request to any node and be redirected ([cluster specification](https://valkey.io/topics/cluster-spec/)), so some redirects are normal; high or rising means the client is not cluster-aware, has a stale slot map, or resharding is running (event) | Use a cluster-aware client against the configuration endpoint |
| `CROSSSLOT` | Multi-key command whose keys hash to different slots | Error rate with `ClusterEnabled = true` | Hash tags `{...}` for keys used together, or split the command |
| `READONLY` | Write sent to a replica in **cluster mode disabled** | Failover event and role flip at the onset, or a client configured with a replica or reader endpoint | Write through the primary endpoint, not a node endpoint; reconnect on `READONLY` |
| `CLUSTERDOWN` | Slots not served | Failover or node replacement event, shard without a primary | Wait for failover; check `AutomaticFailover` and replicas per shard |
| `LOADING` | Node loading its dataset after a restart or full sync | Reboot, replacement or failover event | Retry with backoff |
| `BUSY` | Lua script running longer than `lua-time-limit` (5000 ms, not modifiable). ElastiCache first issues `SCRIPT KILL`; if that fails, it forcibly restarts the engine, so `LOADING` replies can follow | Slow log `EVAL*`/`FCALL`; execution time per command (`valkey.command.duration` for `EVAL*` and `FCALL`). `EvalBasedCmdsLatency` covers only `EVAL` and `EVALSHA`, not `FCALL` | Shorten the script or function |
| `NOAUTH` / `WRONGPASS` | Authentication missing or wrong | `AuthenticationFailures`, `valkey.acl.denied` reason `auth` | Fix credentials. IAM tokens are valid for 15 minutes, and IAM-authenticated connections are disconnected after 12 hours unless re-authenticated |
| `NOPERM` | Authenticated user lacks permission | `CommandAuthorizationFailures` / `KeyAuthorizationFailures` / `ChannelAuthorizationFailures`, `valkey.acl.denied` reason `cmd`/`key`/`channel` | Fix the user's access string |
| `WRONGTYPE` | Command run against a key of another type | Error rate only | Application bug |
| `ERR max number of clients reached` | `maxclients` hit | Connected clients near the limit, `RejectedConnections` > 0 | Pool connections, close idle ones, and find the client that opens too many: `CurrConnections` per node, and `CLIENT LIST` grouped by `addr` (node-based only; blocked on serverless). Adding nodes does not raise the limit: `maxclients` is fixed per node, and a cluster-aware client connects to every primary |

**Writes rejected by the durability window.** On replication groups with a durability
configuration (a Multi-AZ transactional log), writes are rejected as
`valkey.durability.lag` approaches 10 seconds. The documentation names no error prefix
for these rejections. Confirm with `valkey.durability.buffer_exceeded_errors` above 0
and `valkey.durability.lag` near 10 seconds ([OpenTelemetry reference](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/otel-metrics-reference.html)), or
classic `DurabilityBufferExceededErrorCount` above 0 (only for async writes) and
`DurabilityLag`, in milliseconds ([metrics](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.Redis.html)).

In cluster mode, a replica redirects commands for its slots to the primary with `MOVED`,
so writes sent to a replica return `MOVED`, not `READONLY`. A cluster mode enabled cache
has a single configuration endpoint, and by connecting to it a client discovers the
primary and read endpoints of every shard
([endpoints](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/Endpoints.html)), so a
cluster-aware client connects to each node endpoint after discovery. That is normal, not a
misconfiguration.
