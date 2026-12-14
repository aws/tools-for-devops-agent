---
name: aws-elasticache-devops
description: Use this skill when investigating a problem with an application's use of
  Amazon ElastiCache (node-based or serverless; Valkey, Redis OSS or Memcached), or an
  alarm on an ElastiCache metric, even if only the symptom is described. It gives the
  ElastiCache-specific evidence to collect (OpenTelemetry and CloudWatch metrics, events,
  parameters and logs) and runbooks per symptom to find the root cause, rule out the
  causes that look the same, and give the operator a fix, or apply an approved
  mitigation when the operator asks. Do not use it to create, size or migrate caches, or
  for self-managed Valkey or Redis (for example on EC2).
metadata:
  author: PopaCarlaDiana, nanyan0312
  version: "1.1.0"
  summary: "Root-cause analysis for ElastiCache incidents from OpenTelemetry and CloudWatch metrics, events and logs, with approval-gated mitigation."
  aws-devops-agent-skills.agent-types: "INCIDENT_TRIAGE, INCIDENT_RCA, INCIDENT_MITIGATION, CHAT"
  aws-devops-agent-skills.aws-services: "Amazon ElastiCache, Amazon CloudWatch"
  aws-devops-agent-skills.technical-domains: "Databases, Observability"
---

# Amazon ElastiCache troubleshooting

Name the root cause of an ElastiCache incident from evidence, rule out the lookalike
cause that produces the same symptom, and recommend a mitigation to the operator. When
the operator asks and approves, apply one mitigation and verify it.

## Scope

- **Amazon ElastiCache only**, node-based and serverless. Self-managed Valkey, Redis OSS
  or Memcached (for example on EC2) is out of scope: its metrics, logs and operations
  are not defined by ElastiCache.
- **Valkey is the primary target.** ElastiCache for Redis OSS is covered with classic
  metrics only: it has no OpenTelemetry metrics, and older versions lack some metrics
  and commands. Check the engine version before recommending a feature
  ([instruction-discover-deployment.md](references/instruction-discover-deployment.md)).
- **Memcached** is covered with classic metrics only.

## Rules

- **Read-only while investigating.** An investigation must not change the system it is
  investigating, and every change can affect the customer's applications or bill. So
  never run `modify-*`, `reboot-*`, `test-failover`, scaling, snapshot or delete
  operations during an investigation, and never create a resource metrics configuration
  (detailed OpenTelemetry metrics are billed). Present every change as a recommendation
  with its impact.
- **Changes only on request, one at a time.** The operator is accountable for every
  change, and AWS Ops Agent (formerly AWS DevOps Agent) requires their approval for each
  directed action. So apply a change only when the operator asks you in chat to apply a
  mitigation and approves that one directed action, then follow Step 7. Never delete a
  resource, never change a production setting the operator did not name, and never batch
  several changes into one approval.
- **No data-plane access.** The cache endpoint is inside the customer's VPC, and you run
  outside it, so do not try to connect. When only engine data can settle the question
  (for example, naming a hot key), recommend an operator-run command from
  [references/instruction-recommend-engine-command.md](references/instruction-recommend-engine-command.md) and
  say which result confirms the hypothesis.
- **Evidence over symptoms.** A cause stated without values cannot be checked, and
  group-level aggregates hide skew between nodes. So every finding quotes the metric, the
  node or shard, the value and the time, compared with a baseline window of the same
  length before the onset, and every metric is broken down by node or shard.
- **Keep metric queries narrow.** PromQL and `GetMetricData` calls through the API are
  billed by CloudWatch (PromQL by samples scanned). So filter on the cache and the window,
  and aggregate.
- **For node-based Valkey, query both metric paths, not classic only as a fallback.**
  Each path has signals the other lacks. OpenTelemetry gives the per-shard, per-command
  and error-type breakdowns. Classic gives the signals OpenTelemetry does not emit
  (`CurrItems`, `CurrVolatileItems`, latency percentiles, `ReplicationLag`,
  `CPUUtilization`, CPU credits, IAM expirations, `NetworkBaselineUsage*`), the metric
  the alarm fired on, and incidents older than the OpenTelemetry retention.
- **Never recommend a fix that loses data without the condition that the data is
  safe to lose.** Only the data owner knows whether the data exists anywhere else. So
  state the condition and what is lost. For example `allkeys-*` eviction policies,
  deletes and flushes.
- **Recommend only data-plane commands that do not hurt the node.** The operator runs
  them on a production node, and the engine runs commands on one main thread, so one
  expensive command delays every client. Use the form and the never-recommend list in
  [references/instruction-recommend-engine-command.md](references/instruction-recommend-engine-command.md).
- **Never recommend a capacity change that cannot fix the root cause.** A capacity
  change raises the customer's bill, so recommend one only when the cause is a lack of
  capacity. For example, a larger node, more shards or replicas, or higher serverless
  limits do not fix a hot key or a large collection (split it or spread its load), or a
  client-side cause.

## Workflow

Copy this checklist and complete every step in order.

- [ ] Step 1: Identify the deployment
- [ ] Step 2: Pick the runbook
- [ ] Step 3: Collect the evidence once
- [ ] Step 4: Judge every cause
- [ ] Step 5: Validate before reporting
- [ ] Step 6: Report
- [ ] Step 7: Apply an approved mitigation (only when the operator asks)

### Step 1: Identify the deployment

Follow [references/instruction-discover-deployment.md](references/instruction-discover-deployment.md): which
kind of cache it is, which metrics path applies, which features its engine version
supports. For an alarm, the alarm's metric and dimensions name the cache and the runbook
(table in Step 2). The onset is the first datapoint of the failure signal; the baseline
is a window of the same length before it.

### Step 2: Pick the runbook

Map the reported symptom to its runbook here, before collecting any evidence: the runbook
says which evidence to collect in Step 3 and which causes to judge in Step 4. Load the
runbook that the table below lists for the symptom the operator reported. If several
symptoms are reported, load each runbook that exists. If none matches, use the general
references and judge the causes from the evidence.

| The application reports | Runbook |
|---|---|
| Slower responses, command timeouts, serverless throttling | [runbook-latency-and-timeouts.md](references/runbook-latency-and-timeouts.md) |
| High or growing memory, `OOM` error replies on writes, evicted keys (Valkey and Redis OSS) | [runbook-memory-pressure.md](references/runbook-memory-pressure.md) |

When the investigation starts from an alarm, start with the runbook for its metric:

| The alarm is on | Runbook |
|---|---|
| `EngineCPUUtilization`, `CPUUtilization`, `SuccessfulReadRequestLatency`, `SuccessfulWriteRequestLatency`, `TrafficManagementActive`, `ThrottledCmds`, `SwapUsage`, `FreeableMemory`, `Network*AllowanceExceeded` | [runbook-latency-and-timeouts.md](references/runbook-latency-and-timeouts.md) |
| `DatabaseMemoryUsagePercentage`, `DatabaseCapacityUsagePercentage`, `DatabaseMemoryUsageCountedForEvictPercentage`, `Evictions`, `BytesUsedForCache` (on Valkey and Redis OSS) | [runbook-memory-pressure.md](references/runbook-memory-pressure.md) |

### Step 3: Collect the evidence once

When there is a runbook, use its "Collect once" table. Collect all of it before judging
any cause, so that configuration and logs count as evidence next to the metrics:

- Metrics: OpenTelemetry ([references/instruction-query-otel-metrics.md](references/instruction-query-otel-metrics.md))
  and classic ([references/instruction-query-classic-metrics.md](references/instruction-query-classic-metrics.md)).
  For node-based Valkey, run the OpenTelemetry queries yourself, whatever your role: the
  OTel file says how to get the PromQL tools.
- Events and changes at the onset:
  [references/instruction-check-events-and-changes.md](references/instruction-check-events-and-changes.md).
- Parameters: [references/instruction-read-parameters.md](references/instruction-read-parameters.md).
- Slow log and engine log: [references/instruction-query-logs.md](references/instruction-query-logs.md).

### Step 4: Judge every cause

Anchor on the reported symptom and onset, then use the runbook for that symptom when
there is one, even if another anomaly looks bigger. A change that *ended* before the onset (traffic stopping, a
load going away) does not cause symptoms that start after it. Traffic that stops on every
node with no errors and no events means the clients stopped, not that the cache failed.
If the window just before the onset contains a different anomaly, say so, report it
separately, and choose an earlier steady-state window as the baseline. Mention an earlier
episode outside the incident window only with facts you verified, and keep it separate
from the root cause.

Mark each cause **confirmed** (all its evidence is present), **ruled out**
(its deciding evidence is absent) or **unknown** (evidence missing; name the gap). The
cause is confirmed only when its evidence is present **and** the lookalike's evidence is
absent. More than one cause can be confirmed: report one primary cause and the
contributing ones, with the evidence for each. When comparing nodes or shards,
quote the values for each one; do not call a node an outlier without the numbers.

When the operator quotes an engine error reply, or the error metrics show one, load
[references/instruction-error-replies.md](references/instruction-error-replies.md) to map it to its cause.

### Step 5: Validate before reporting

Check your draft against each point. If one fails, go back to the step that produces
the missing evidence, then check again.

- [ ] Every metric value and timestamp is quoted from a tool result, not estimated.
- [ ] The onset is the first datapoint of the failure signal, and the baseline window
      contains no other incident.
- [ ] The cause's discriminating evidence is present.
- [ ] The lookalike's evidence was checked and is absent, not just unchecked.
- [ ] Every remediation is phrased as an operator-run action (Step 7 is the only
      exception, and only on request).

### Step 6: Report

Always give all five parts, even when the cause looks obvious.

1. **Root cause:** one sentence naming the mechanism, not the symptom.
2. **Evidence:** metric, node/shard, value and time, against the baseline.
3. **Ruled out:** the lookalike and the evidence that excludes it.
4. **Remediation:** an immediate mitigation and a durable fix, both for the operator
   to run. If the cause's runbook entry has an "Agent can apply" operation, say that you
   can apply it when the operator asks (Step 7).
5. **Gaps:** what could not be verified, with the command that would verify it.

### Step 7: Apply an approved mitigation (only when the operator asks)

Use this step only after a root cause is confirmed and the operator asks you to apply
the fix. Use the confirmed cause's "Agent can apply" entry in its runbook, and the rules
in [references/instruction-propose-mitigation.md](references/instruction-propose-mitigation.md). If the cause
has no such entry, or the entry says operator-only, give the manual steps instead.

1. **Pre-check:** run the entry's read-only checks and quote the values. Stop and say why
   if a check fails.
2. **Propose exactly one operation:** the API operation, the target resource, the exact
   parameters, the expected effect, the risk and blast radius, how long it takes, and the
   rollback operation. Then request approval.
3. **After approval, apply it**, then wait for the entry's verification signal over at
   least 5 one-minute datapoints after the change, and quote it against the values from
   the pre-check.
4. **Report:** applied or not, verified or not, and the rollback command. If the
   verification signal did not appear, say so and propose the rollback; do not try a
   second change on your own. A rollback that removes capacity (scale-in, removing a
   shard or a replica) is operator-run: give the command, do not apply it.

## Reference files

Load a reference file when its condition applies:

- [references/instruction-discover-deployment.md](references/instruction-discover-deployment.md): Step 1, for every investigation.
- [references/runbook-latency-and-timeouts.md](references/runbook-latency-and-timeouts.md): Step 2, when the operator reports slower responses, command timeouts or serverless throttling, or an alarm on a latency or CPU metric.
- [references/runbook-memory-pressure.md](references/runbook-memory-pressure.md): Step 2, when the operator reports high or growing memory, `OOM` error replies on writes or evicted keys, or an alarm on a memory metric, on Valkey or Redis OSS (not Memcached).
- [references/instruction-query-otel-metrics.md](references/instruction-query-otel-metrics.md): Step 3, for the OpenTelemetry metrics of node-based Valkey.
- [references/instruction-query-classic-metrics.md](references/instruction-query-classic-metrics.md): Step 3, for serverless, Redis OSS and Memcached, and for node-based Valkey next to OpenTelemetry.
- [references/instruction-check-events-and-changes.md](references/instruction-check-events-and-changes.md): Step 3, for ElastiCache events and CloudTrail changes at the onset.
- [references/instruction-read-parameters.md](references/instruction-read-parameters.md): Step 3, for the parameters of a node-based cache.
- [references/instruction-query-logs.md](references/instruction-query-logs.md): Step 3, for the slow log and the engine log.
- [references/instruction-error-replies.md](references/instruction-error-replies.md): Step 4, when the operator quotes an engine error reply or the error metrics show one.
- [references/instruction-recommend-engine-command.md](references/instruction-recommend-engine-command.md): when only engine data can name a key, a slot or a client.
- [references/instruction-propose-mitigation.md](references/instruction-propose-mitigation.md): Step 7, only when the operator asks to apply a fix: the general rules for every mitigation.
