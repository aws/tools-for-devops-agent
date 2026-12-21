# Thresholds: Published Baseline and Derived Suggestion

Every threshold you present must fall into exactly one of two clearly labelled tracks. Blurring
them is the single easiest way to make this skill untrustworthy, because an operator cannot tell
whether a number came from AWS or from you.

| Track | Source | How to present it |
|---|---|---|
| **Published** | A specific value in AWS's recommended alarms list | State the value and that AWS publishes it. Safe to accept as-is. |
| **Derived** | Computed from this workload's metric history or configuration | Label it derived, show what you computed it from, and say it needs operator confirmation. |

**Never present a third thing.** If a metric has no published threshold and there is not enough
history to derive one, say so and stop. An invented number is worse than an acknowledged gap: it
produces either an alarm that never fires or one that fires constantly, and in both cases the
operator loses confidence in every other recommendation in the report.

---

## When the published value is enough

For a metric with a specific published threshold — EC2 `CPUUtilization` at 80, ElastiCache
`EngineCPUUtilization` at 90, ACM `DaysToExpiry` at 44 — recommend that value directly.

Offer a derived alternative only when the published value is clearly wrong for this workload, and
say why. AWS itself flags several cases where the published value is a starting point:

- EC2 `CPUUtilization` — the 70–80% band is typical, but consistently high CPU is normal for some
  systems and a problem for others.
- API Gateway `Latency` at 2500 ms and `IntegrationLatency` at 2000 ms — AWS states plainly the
  suggested value does not work for all API workloads.
- Aurora `BufferCacheHitRatio` at 80 and RDS `CPUUtilization` at 90 — adjustable against acceptable
  performance.

In these cases present the published value as the recommendation and the derived value as an
annotation, not the other way around.

---

## When AWS tells you how to derive it

Many "Depends on your situation" metrics come with an explicit derivation rule in the docs. **Use
the documented rule rather than inventing your own statistical approach** — it encodes service
behaviour that history alone will not reveal.

| Metric | Documented derivation |
|---|---|
| Lambda `Duration` | Below the function's configured timeout — a hard ceiling |
| Lambda `ClaimedAccountConcurrency`, `ConcurrentExecutions` | ~90% of the account's Region concurrency quota |
| Lambda `Errors`, `Throttles` | Greater than zero, scaled to error tolerance |
| RDS `DatabaseConnections` | 90–95% of the instance's maximum connections |
| RDS `FreeStorageSpace` | ~10% of allocated storage |
| RDS `FreeLocalStorage` | 10–20% of available local storage, adjusted for growth trend |
| RDS `FreeableMemory` | Not below 25% of total memory; ~5% for Aurora |
| RDS `DBLoad` | Should not exceed the instance class vCPU count |
| RDS `ReadLatency`, `WriteLatency` | Above 20 ms is likely worth investigating |
| Aurora `BlockedTransactions` | 5% of the instance's `ActiveTransactions` |
| Aurora `StorageNetworkThroughput` | 80–90% of the underlying EC2 instance type's network bandwidth |
| Aurora `AuroraVolumeBytesLeftTotal` | 10–20% of the actual volume size limit |
| ECS `HTTPCode_Target_5XX_Count` | ~5% of average traffic, established from `RequestCount` |
| EKS `node_filesystem_utilization` | Below the cluster's kubelet eviction threshold |
| Auto Scaling `GroupInServiceCapacity` | The workload's minimum required capacity, often `GroupDesiredCapacity` |
| SQS `ApproximateAgeOfOldestMessage` | 50% above the maximum expected message processing time |
| SQS `ApproximateNumberOfMessagesNotVisible` | 50% above the maximum expected in-flight count |
| CloudFront `OriginLatency` | ~80% of the origin response timeout |
| NAT Gateway `PacketsDropCount` | 0.01% of total NAT gateway traffic |
| DynamoDB `ReplicationLatency` | Above 3 minutes generally warrants investigation |
| SNS `SMSMonthToDateSpentUSD` | Below the account SMS spend quota, with headroom to request an increase |

**Configuration-derived beats history-derived.** Where the rule references a configured value —
a Lambda timeout, an ASG desired capacity, a concurrency quota, an origin response timeout — read
that value from the API rather than inferring it from metrics. It is exact, and it will not drift
with a quiet week of traffic.

---

## Deriving from metric history

For metrics with neither a published value nor a documented rule, compute from history.

### Method

1. **Window.** Query 14 to 30 days. Shorter than 14 days risks missing a weekly cycle. Prefer 30
   days when available.
2. **Call.** Use `cloudwatch:GetMetricData` for multiple metrics or where metric math helps;
   `cloudwatch:GetMetricStatistics` is sufficient for a single metric. For percentiles, request
   extended statistics rather than computing them from averages.
3. **Match the published statistic.** If the recommendation specifies `p90`, derive from `p90`. Do
   not substitute Average for a percentile — a p90 threshold derived from Average data will be far
   too low.
4. **Set above observed normal.** For error and throttle counts, place the threshold above the
   workload's routine level. AWS is explicit that throttled and transient errors are retried and
   that a threshold at zero makes such alarms too sensitive, causing unwanted state transitions.
5. **Sanity-check against any hard ceiling.** A derived value must never exceed a configured limit
   — see the constraint table below.
6. **Pair the threshold with the operator.** "Greater than zero" is a floor, not a value to copy
   into the `Threshold` field. Under `GreaterThanThreshold` the smallest meaningful threshold is
   0; under `GreaterThanOrEqualToThreshold` it is 1, because `Sum >= 0` is true of every
   datapoint, including the zero-value datapoints a healthy function emits on each invocation. A
   count alarm with a GTE operator and a threshold of 0 is in ALARM whenever the resource is used
   at all. Check the operator column of the service table before writing the number.
7. **Report the inputs.** State the window, the statistic, and the observed values you derived
   from. A threshold whose derivation is visible can be argued with; one that appears from nowhere
   cannot.

### Hard ceilings that override history

Some limits are absolute. A derived threshold above these is wrong no matter what history shows.

| Constraint | Ceiling |
|---|---|
| Lambda `Duration` | The function's configured timeout |
| Lambda concurrency | The account's Region concurrency quota |
| SQS in-flight messages, FIFO and standard | 120,000 by default and adjustable — read the actual value from Service Quotas |
| ElastiCache connections | 65,000 concurrent per node |
| RDS connections | The engine and instance-class maximum |
| EKS `node_filesystem_utilization` | The kubelet eviction threshold |
| ALB `CapacityUtilization` | 100, though brief spikes to 100 are normal during scaling |
| SNS SMS spend | The account spend quota, past which delivery stops |

### When there is not enough data

Stop and report, rather than guessing. Specifically:

- **No datapoints at all.** The resource may be idle, newly created, or not publishing this metric.
  Report it as "cannot derive — no metric data" and check whether a prerequisite is missing (see
  the prerequisite gates in the service reference files).
- **Fewer than 14 days.** Say the window was short and that the value should be revisited.
- **Data present but all zero.** Common and correct for error metrics on a healthy workload. Fall
  back to the documented derivation rule if there is one, or recommend the alarm with the threshold
  left for the operator to set.
- **Extreme variance.** If the metric swings across orders of magnitude, a static threshold will be
  either blind or noisy. Say so, and mention CloudWatch anomaly detection as a better fit than a
  static value.

---

## Do not silently change period, datapoints, or evaluation periods

Published recommendations specify these, and they are chosen deliberately. Examples worth
respecting:

- ACM `DaysToExpiry` uses an 86,400-second period with 1/1 evaluation — daily, alarm on first
  breach.
- RDS `MaximumUsedTransactionIDs` uses 1/1 because transaction ID wraparound is severe enough that
  waiting for confirmation is the wrong trade.
- EventBridge Scheduler throttle alarms use 15/15 because brief throttling is expected and only a
  sustained condition is actionable.
- Lambda `Duration` uses 15/15 because a single slow invocation is not a signal.

Deviate only with a reason you state. The one common exception is a low-traffic resource, where AWS
itself advises increasing evaluation periods rather than lowering the threshold — as with SQS
`NumberOfMessagesSent` on a low-TPS queue.

---

## TreatMissingData

Getting this wrong produces either false alarms or silent blindness, and it depends on whether the
metric reports zero or reports nothing when idle.

**Check the metric's documented reporting criteria before choosing.** Do not generalise from a
service-level statement — individual metrics within the same namespace often differ. ALB is the
clearest example: its error metrics are gated on traffic while its health metrics are gated on
having registered targets, so the two need opposite settings.

| Situation | Setting | Reasoning |
|---|---|---|
| Error or throttle count whose reporting criteria is "there is a nonzero value" | `notBreaching` | Absence means no occurrences, not a failure. Treating it as breaching alarms on an idle workload. |
| Health or availability metric that publishes independently of traffic | `breaching` | If health data stops arriving, assuming health is the dangerous assumption. |
| Traffic-drop alarm using a less-than operator | `breaching` | Absence of traffic is exactly the condition being detected. |
| Metric documented as "always reported" | `missing` | A gap indicates a delivery problem, not a workload state. Preserves prior state. |

Metrics documented as absent rather than zero when there is nothing to report:

- ALB **traffic-gated** metrics — `HTTPCode_ELB_*`, `TargetResponseTime`,
  `TargetConnectionErrorCount`, the TLS negotiation error counts, and the connection counts. All
  carry the reporting criteria "there is a nonzero value".
- Step Functions `ExecutionThrottled`, emitted only when throttling occurs.
- S3 `OperationsFailedReplication`, which emits nothing when no replication occurred in the minute.

Metrics that publish regardless of traffic, so absence is meaningful rather than routine:

- ALB `HealthyHostCount`, `UnHealthyHostCount`, and `HTTPCode_Target_*` — reported whenever targets
  are registered. Absence means no registered targets, which is a capacity-loss condition.
- ALB `CapacityUtilization` and `RequestCountPerTarget` — documented as always reported.

See the reporting-behaviour table in
[recommended-alarms-unlisted-services.md](recommended-alarms-unlisted-services.md) for the full
classification.

See [Configuring how CloudWatch alarms treat missing data](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html).

---

## Presenting both tracks

Keep the provenance visible in the output. A format that works:

```
DynamoDB table: orders-prod
  ReadThrottleEvents (TableName)
    Published threshold:  none — AWS states this depends on the workload
    Derived suggestion:   12 per minute
      Basis: p99 of Sum over 30 days = 8/min; set above routine level per AWS
             guidance that transient throttles are retried
    Statistic: Sum | Period: 60 | Datapoints/Evaluation: 5/5 | Operator: GreaterThanThreshold
    Confirm before use: yes

EC2 instance: i-0abc123 (checkout-web-asg)
  CPUUtilization (InstanceId)
    Published threshold:  80.0  (AWS recommended alarms)
    Statistic: Average | Period: 300 | Datapoints/Evaluation: 3/3 | Operator: GreaterThanThreshold
    Confirm before use: no
    Note: period is 300 because detailed monitoring is off on this instance
```

Two rules for the report. Show `Confirm before use` for every derived value, so the operator can
see at a glance how much of the report is AWS's recommendation and how much is inference. And when
you suppressed a recommendation, say so and give the reason — a report that silently omits an alarm
is indistinguishable from one that missed it.

---

## Sources

- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Using Amazon CloudWatch alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html)
- [GetMetricData](https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_GetMetricData.html)
- [GetMetricStatistics](https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_GetMetricStatistics.html)
- [CloudWatch percentiles and extended statistics](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/cloudwatch_concepts.html#Percentiles)
- [Using CloudWatch anomaly detection](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Anomaly_Detection.html)
