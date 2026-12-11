# Alarm Coverage Review

## Goal

Compare the CloudWatch alarms that already exist against the discovered
resources, then classify each resource as **covered**, **partial**, or
**uncovered** and recommend the alarms needed to close gaps.

## Steps

1. List **all** existing alarms: `cloudwatch:DescribeAlarms` — **page through
   every result** and include **both** `MetricAlarm` and `CompositeAlarm` types
   (`--alarm-types MetricAlarm CompositeAlarm`).
2. Map each alarm to a discovered resource by **metric + dimension** (e.g.
   `DBInstanceIdentifier`, `LoadBalancer`, `InstanceId`, `FunctionName`,
   `ClusterName`).
3. For each discovered resource, compare against the best-practice alarm set
   below and record which recommended alarms are present vs missing.
4. Classify:
   - **covered** — all recommended alarms present
   - **partial** — some present
   - **uncovered** — none present
5. Produce the coverage table and a decision: ingest existing alarms, create the
   missing ones, or both.

> ⛔ **Do NOT discover alarms by tag.** CloudWatch alarms are frequently
> **untagged**, so enumerating alarms via `tag:GetResources` (or filtering by the
> workload's tags) silently under-counts coverage and leads to recommending
> alarms that already exist. Tags are used to find *resources* (Phase 1);
> **alarms are always enumerated in full via `DescribeAlarms` and matched to
> resources by dimension.**

> ⛔ **Never recommend creating an alarm that already exists.** Before adding any
> alarm to the "create" list, confirm no existing alarm already covers that
> **metric + dimension** for that resource (including alarms named differently,
> e.g. `IDR-Static-*`, `IDR-Anomaly-*`, or composite alarms). If coverage exists
> under any name, treat the resource as covered for that metric.

## Best-practice alarm sets (starting point)

These are common, widely recommended CloudWatch metrics per service. Treat them
as a baseline and adjust thresholds to the workload's normal operating range —
alarms that are too sensitive create noise, alarms that are too loose miss
incidents.

| Service | Recommended alarms (metric) |
|---------|-----------------------------|
| EC2 | `StatusCheckFailed`, `CPUUtilization` (sustained high) |
| RDS / Aurora | `CPUUtilization`, `FreeableMemory` (low), `FreeStorageSpace` (low), `DatabaseConnections` (high), `ReadLatency`/`WriteLatency` |
| EKS / containers | node `CPUUtilization`/`MemoryUtilization`, pod restart / not-ready counts, control-plane error metrics |
| Lambda | `Errors`, `Throttles`, `Duration` (approaching timeout), `ConcurrentExecutions` |
| ALB / NLB | `HTTPCode_ELB_5XX_Count`, `TargetResponseTime`, `UnHealthyHostCount`, `RejectedConnectionCount` |
| OpenSearch | `ClusterStatus.red`/`.yellow`, `FreeStorageSpace` (low), `JVMMemoryPressure` (high), `CPUUtilization` |
| DynamoDB | `ThrottledRequests`, `SystemErrors`, consumed vs provisioned capacity |
| SQS | `ApproximateAgeOfOldestMessage` (high), `ApproximateNumberOfMessagesVisible` (backlog) |

> Confirm current service recommendations against the AWS documentation for each
> service — best-practice metrics evolve.

## Output

```json
{
  "coverage": [
    {
      "resource": "<arn>",
      "service": "AWS/RDS",
      "status": "partial",
      "existing_alarms": ["cpu-high"],
      "recommended_missing": ["free-storage-low", "connections-high"]
    }
  ],
  "summary": { "covered": 0, "partial": 1, "uncovered": 0 },
  "decision": "create | ingest | both"
}
```

## Gate

A coverage report plus an explicit decision (ingest existing alarms, create
recommended alarms, or both). This decision drives which `awsidr` commands the
skill generates in Phase 4.
