# Amazon ElastiCache troubleshooting

This skill helps AWS Ops Agent (formerly AWS DevOps Agent) name the root cause of an
Amazon ElastiCache incident from read-only telemetry. This version has two runbooks. The
first is for slower responses and command timeouts, with causes such as engine
saturation, a hot key or slot, expensive commands and big keys, large replies,
connection churn, network limits, evictions on the main thread, snapshots and
resharding, and a client timeout below the round trip, with a separate part for
serverless caches (throttling, slot limits, large values, ports). The second is for
memory pressure, with causes such as memory concentrated on one shard, big keys, buffer
overhead, a dataset that outgrows the memory, writes rejected with `OOM`, evictions,
fragmentation and swap, with a separate part for serverless caches (data storage
maximum, slot limit). Runbooks for other symptoms follow in later versions. When the
operator asks, it can also apply one approved mitigation through AWS Ops Agent directed
actions and verify it.

## Purpose

Several ElastiCache failure modes look identical from the application. Keys that
"disappear" can be evictions, TTL expiry or a cold cache. Latency on one shard can be a
hot key or an undersized node. Telling them apart needs ElastiCache-specific
knowledge: which metric separates the causes, which units and limits apply, and
which engine data is redacted from delivered logs. This skill gives the agent that
knowledge as reference files (the queries to collect the evidence and the ElastiCache
facts needed to read it) and, so far, two runbooks: latency and command timeouts, and
memory pressure.

## Key Capabilities

- Identifies the deployment (node-based or serverless, engine, cluster mode) and picks
  the metrics path
- Queries the native ElastiCache for Valkey OpenTelemetry metrics with PromQL:
  per-shard load and skew, per-command calls and execution time, error replies by type,
  memory, connections and network allowance
- Uses classic `AWS/ElastiCache` CloudWatch metrics for serverless caches, Redis OSS and
  Memcached, and for the metrics OpenTelemetry has no equivalent for
- Correlates ElastiCache events, CloudTrail changes, parameter groups and delivered
  slow logs with the onset
- Rules out the lookalike cause with evidence before naming the root cause
- Recommends operator-run engine commands (for example `CLUSTER SLOT-STATS`,
  `SLOWLOG GET`) when only engine data can name a key or client
- On request, applies one approval-gated mitigation from the runbooks (for example a
  higher ECPU or data storage maximum for a serverless cache, or `activedefrag` in a
  custom parameter group), with a pre-check, verification and rollback

## Prerequisites

- An Agent Space with access to the account and Region of the cache.
- Read-only permissions, all included in the AWS managed policy
  `AIDevOpsAgentAccessPolicy`: `elasticache:Describe*`, `cloudwatch:GetMetricData`,
  `cloudwatch:ListMetrics`, `logs:StartQuery`, `logs:GetQueryResults`,
  `logs:FilterLogEvents`, `cloudtrail:LookupEvents`. In that policy,
  `cloudwatch:ListMetrics` is covered by `cloudwatch:List*`.
- The OpenTelemetry queries use CloudWatch PromQL (the `list_prometheus_metadata` and
  `get_prometheus_metrics` tools). CloudWatch documents that PromQL queries need
  `cloudwatch:GetMetricData` and `cloudwatch:ListMetrics`
  ([IAM permissions for PromQL](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PromQL.html#CloudWatch-PromQL-IAM)),
  both of which the managed policy above allows.
- Optional but recommended: slow log delivery to CloudWatch Logs for node-based
  clusters.
- OpenTelemetry metrics are emitted automatically for node-based Valkey replication
  groups. No configuration is needed for the vended metrics the skill uses. Queries
  through the CloudWatch API are charged by samples scanned.

### Optional: applying mitigations

To let the agent apply a mitigation after approval
([directed actions](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-working-with-directed-actions.html)):

1. Create an actions role that trusts `aidevops.amazonaws.com` with `sts:AssumeRole`,
   `sts:SetSourceIdentity` and `sts:TagSession`, with `aws:SourceAccount` and
   `aws:SourceArn` conditions for your Agent Spaces. Allow only the actions the skill
   can propose: `elasticache:ModifyServerlessCache`, scoped to your serverless caches,
   and `elasticache:ModifyCacheParameterGroup`, scoped to the parameter groups of the
   caches you want the agent to change (or a tag condition for both).

   The agent never removes capacity, and rollbacks that remove capacity are operator-run.
   `ModifyServerlessCache` can also lower a limit, and IAM cannot tell the two
   directions apart. `ModifyCacheParameterGroup` has no condition key for the parameter
   name, so a role that allows it can change **any** parameter in the groups it covers,
   including `maxmemory-policy` (an `allkeys-*` policy can evict data that exists nowhere
   else), `reserved-memory-percent` and `timeout`, and a change applies to every cluster
   that uses the group
   ([IAM actions for ElastiCache](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonelasticache.html)).
   Scope it to the parameter groups of the caches you want the agent to change, not to
   all your custom groups. For both actions, the rule is enforced by the skill and by the
   operator's approval of each action, not by the role.
2. Register it as the elevated (actions) role on the Agent Space's AWS account
   (`agentElevatedRoleArn` on the association).
3. Enable directed actions in the Agent Space settings.

Every change still needs the operator's approval in chat. The agent acts only when an
operator explicitly asks it to, and it refuses delete operations.

## Usage

The skill loads for investigations and chat about ElastiCache. Example prompts:

- "Since about 14:15 UTC our application sees slower responses and command timeouts
  from ElastiCache cluster my-cache in us-east-1, and the cluster CPU went up. Find the
  root cause."
- "We see periodic latency spikes on ElastiCache cluster my-cache. Find the root cause."
- "A CloudWatch alarm on EngineCPUUtilization for my-cache went into ALARM at 13:00 UTC.
  Find the root cause."
- In chat, after an investigation of a throttled serverless cache: "Apply the
  mitigation."

## Limitations

- Scope is Amazon ElastiCache (node-based and serverless). Self-managed Valkey, Redis OSS
  or Memcached on EC2 is not covered: its telemetry and operations are not defined by
  ElastiCache.
- ElastiCache for Redis OSS has no OpenTelemetry metrics, and older versions lack some
  metrics and commands. The skill checks the engine version first. Memcached is covered
  with classic metrics only.
- The agent cannot connect to the cache (it runs outside the customer VPC), so it
  cannot name a hot or big key by itself. It recommends the engine command for the
  operator to run.
- Delivered slow logs redact key names and arguments.
- OpenTelemetry metrics are not emitted for serverless caches, Redis OSS, Memcached or
  replication groups on Outposts.
- Mitigations are limited to the ElastiCache API operations in the runbooks' "Agent can
  apply" entries, under the rules in `references/instruction-propose-mitigation.md`. Data commands (`LTRIM`, `DEL`, `EXPIRE`), client changes
  and application fixes stay with the operator.

## Files

| File | Content |
|---|---|
| `SKILL.md` | Scope, rules, workflow checklist, runbook routing, validation step, output format |
| `references/runbook-latency-and-timeouts.md` | Runbook: slower responses, command timeouts, serverless throttling |
| `references/runbook-memory-pressure.md` | Runbook: high or growing memory, `OOM` error replies, evictions |
| `references/instruction-discover-deployment.md` | Which kind of cache it is, metrics path, features by engine version |
| `references/instruction-check-events-and-changes.md` | ElastiCache events and CloudTrail lookups |
| `references/instruction-read-parameters.md` | Reading parameters, and the parameters this skill names |
| `references/instruction-query-logs.md` | Slow log and engine log, and the Logs Insights queries |
| `references/instruction-query-otel-metrics.md` | OpenTelemetry PromQL rules, triage batch and interpretation |
| `references/instruction-query-classic-metrics.md` | Classic CloudWatch metrics by question |
| `references/instruction-error-replies.md` | Engine error replies, how to confirm, how to fix |
| `references/instruction-recommend-engine-command.md` | Operator-run engine commands for keys, slots and clients |
| `references/instruction-propose-mitigation.md` | General rules for every approval-gated mitigation |

## Non-production disclaimer

> ⚠️ This skill is sample code, not intended for production use without additional
> review and testing. Users should validate in a non-production environment first.
> Investigations are read-only: every change is a recommendation. The skill applies a
> change only when the operator asks in chat, directed actions are enabled, and the
> operator approves that single action.
