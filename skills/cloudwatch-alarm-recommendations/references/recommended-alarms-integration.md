# Recommended Alarms — Messaging and Integration

AWS published best-practice alarm recommendations for messaging, queueing, and scheduling
services. Every threshold, period, statistic, and evaluation setting in this file is taken from
[Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html).

See [recommended-alarms-compute.md](recommended-alarms-compute.md) for how to read the tables.

Async and event-driven components fail differently from request/response components. They rarely
return an error to a caller — instead work silently piles up, or is dropped, or is retried
forever. The alarms here mostly detect *absence* and *accumulation* rather than errors, which is
why several use less-than operators and why the DLQ alarms matter as much as the error alarms.

---

## Amazon SQS — `AWS/SQS`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `ApproximateAgeOfOldestMessage` | QueueName | Maximum | Workload-specific | 60 | 15/15 | GTE | Messages not being processed fast enough, or a poison-pill message stuck in the queue |
| `ApproximateNumberOfMessagesVisible` | QueueName | Average | Workload-specific | 60 | 15/15 | GTE | Backlog growing because consumers are too slow or too few |
| `ApproximateNumberOfMessagesNotVisible` | QueueName | Average | Workload-specific | 60 | 15/15 | GTE | In-flight messages accumulating because consumers are not deleting them |
| `NumberOfMessagesSent` | QueueName | Sum | 0.0 | 60 | 15/15 | LTE | Producer has stopped sending messages |

**Threshold derivation, per AWS:**

- `ApproximateAgeOfOldestMessage` — calculate the average message processing time from history,
  then set the threshold **50% above the maximum expected processing time**.
- `ApproximateNumberOfMessagesNotVisible` — establish the maximum expected in-flight count from
  history and set the threshold **50% above** it.
- `ApproximateNumberOfMessagesVisible` — derive from historical backlog levels.

**Read these two together.** `ApproximateAgeOfOldestMessage` combined with
`ApproximateNumberOfMessagesVisible` tells you both how large the backlog is and how quickly it
is draining. Either alone is ambiguous: a large backlog that is draining fast may be fine, and a
small backlog that never drains is not.

**FIFO queues have an in-flight ceiling that fails silently.** A FIFO queue supports a maximum of
**120,000 in-flight messages**, and per the FIFO quotas documentation, when that limit is reached
SQS **does not return an error** — processing is simply impacted. That silence is what makes the
alarm valuable: there is no error for the application to log.

> **Documentation discrepancy — use 120,000.** The recommended alarms page states a maximum of
> 20,000 in-flight messages for FIFO queues. That figure is contradicted by both the
> [FIFO queue quotas page](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/quotas-fifo.html)
> and the [SQS service quotas page](https://docs.aws.amazon.com/general/latest/gr/sqs-service.html),
> which both state 120,000 and list the quota as increasable by contacting AWS Support. Treat the
> quotas pages as authoritative — they are the canonical source for limits. Using 20,000 would set
> the threshold roughly six times too low and produce false alarms.

Related behaviour worth knowing when interpreting in-flight metrics:

- For **standard queues** the limit is also 120,000, but the error behaviour differs by polling
  mode. With short polling SQS returns an `OverLimit` error; with long polling it returns no error
  and simply stops returning new messages until the in-flight count drops.
- For FIFO queues, limits also interact with **active message groups**. A backlog concentrated in
  one message group can block consumption from other groups, which presents as a stalled consumer
  rather than as an error.

Check `FifoQueue` via `sqs:GetQueueAttributes`, and read the account's actual in-flight quota from
Service Quotas rather than assuming the default, since it is adjustable.

**`NumberOfMessagesSent` is a producer-liveness alarm** with a less-than-or-equal-to-zero
threshold. AWS notes that for low-TPS queues you should increase the evaluation periods rather
than lower the threshold, otherwise normal quiet periods will trip it.

**Dead-letter queues.** AWS recommends configuring a DLQ to sideline poison-pill messages so they
do not block the queue. If the workload has a DLQ, it should have its own
`ApproximateNumberOfMessagesVisible` alarm — a DLQ is expected to be empty, so any sustained
depth is actionable. Resolve DLQs from the source queue's `RedrivePolicy` attribute.

---

## Amazon SNS — `AWS/SNS`

### Applies to all topics

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `NumberOfNotificationsFailed` | TopicName | Sum | Workload-specific | 60 | 5/5 | GT | Notifications failing delivery to subscribers |
| `NumberOfNotificationsFilteredOut-InvalidAttributes` | TopicName | Sum | 0.0 | 60 | 5/5 | GT | Publisher sending invalid message attributes, or a bad subscriber filter |
| `NumberOfNotificationsFilteredOut-InvalidMessageBody` | TopicName | Sum | 0.0 | 60 | 5/5 | GT | Publisher sending invalid message bodies, or a bad subscriber filter |
| `NumberOfMessagesPublished` | TopicName | Sum | Workload-specific | 60 | 5/5 | LT | Drop in publishing volume |
| `NumberOfNotificationsDelivered` | TopicName | Sum | Workload-specific | 60 | 5/5 | LT | Drop in delivery volume, possibly from an unintended unsubscribe |

**`NumberOfNotificationsFailed` should be zero when every subscription is SQS, Lambda, or
Firehose.** AWS states this explicitly. Those are AWS-internal delivery paths, so a failure
indicates a real problem — usually a permissions or configuration fault, not transient network
trouble. For topics with HTTP/S or email subscribers, occasional failures are expected and the
threshold should be set from history and the notification SLA instead. Enumerate subscription
protocols via `sns:ListSubscriptionsByTopic` and set the threshold accordingly. This is the
difference between a useful alarm and a noisy one.

**The two `FilteredOut` alarms both use a fixed zero threshold.** AWS's reasoning is that invalid
attributes and invalid message bodies are almost always a publisher mistake and are not expected
in a healthy system.

**The two volume-drop alarms are opt-in.** AWS says to create them only if you expect the system
to serve a minimum baseline of traffic. On a topic with bursty or scheduled publishing they will
produce false alarms.

### Recommend when the topic has SQS, Lambda, or Firehose subscribers

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `NumberOfNotificationsRedrivenToDlq` | TopicName | Sum | 0.0 | 60 | 5/5 | GT | Messages moved to the dead-letter queue |
| `NumberOfNotificationsFailedToRedriveToDlq` | TopicName | Sum | 0.0 | 60 | 5/5 | GT | Messages that could not even reach the dead-letter queue |

In a healthy system messages should never reach a DLQ, so any arrival is worth knowing about —
both to fix the cause and to redrive the messages before they are lost. Failure to redrive is
worse: it means messages are being dropped entirely. Check that the DLQ exists, is configured
correctly, and that SNS has permission to write to it.

### Recommend only for topics delivering SMS

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `SMSMonthToDateSpentUSD` | TopicName | Maximum | Workload-specific | 60 | 5/5 | GT | Approaching the account SMS spend quota |
| `SMSSuccessRate` | TopicName | Average | Workload-specific | 60 | 5/5 | GT | SMS deliveries failing |

Once the account SMS spend quota is reached, SNS stops delivering SMS entirely. Set the threshold
below the account spend limit with enough headroom to request an increase.

---

## Amazon EventBridge Scheduler — `AWS/Scheduler`

**All four metrics are account-and-Region scoped with no dimensions.** These are one alarm each
per account per Region, not per schedule. Do not attempt to create them per schedule.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `InvocationDroppedCount` | None | Sum | 0.0 | 60 | 1/1 | GT | Scheduler dropped an invocation entirely |
| `TargetErrorThrottledCount` | None | Sum | 0.0 | 60 | 15/15 | GT | Target service throttling the scheduler, delaying schedule delivery |
| `InvocationThrottleCount` | None | Sum | 0.0 | 60 | 15/15 | GT | Scheduler throttling its own invocations, delaying schedule delivery |
| `InvocationsFailedToBeSentToDeadLetterCount` | None | Sum | 0.0 | 60 | 15/15 | GT | Invocation could not be written to the configured DLQ |

**`InvocationDroppedCount` can be skipped if every schedule has a correctly configured DLQ.** AWS
states that with DLQs properly configured, dropped invocations land in the DLQ and this alarm is
unnecessary. Check DLQ configuration across the account's schedules before recommending it. Note
its 1/1 evaluation — the tightest of the four, because a dropped invocation is immediate,
unrecoverable work loss.

**Why the throttle alarms use 15/15.** AWS notes brief throttling is normal for some systems and
a concern for others, so the long evaluation window filters transient throttling and catches only
sustained conditions. Same reasoning for
`InvocationsFailedToBeSentToDeadLetterCount`, where retryable errors also appear in the metric.

**Both throttle alarms point at the same remediation:** configure flexible time windows to spread
invocation load, or raise the relevant limit. `TargetErrorThrottledCount` means the target
service is the constraint; `InvocationThrottleCount` means Scheduler itself is.

---

## Amazon Kinesis Data Streams — `AWS/Kinesis`

### Ingestion and consumption failures

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `PutRecord.Success` | StreamName | Average | Workload-specific | 60 | 5/5 | **LT** | Producers failing to write single records |
| `GetRecords.Success` | StreamName | Average | Workload-specific | 60 | 5/5 | **LT** | Consumers failing to read from the stream |
| `PutRecords.FailedRecords` | StreamName | Sum | Workload-specific | 60 | 5/5 | GT | Records failing within batch writes |

**Note the inverted operators.** The two `Success` metrics are success *rates*, so the alarm uses
**less-than** — the threshold is the acceptable percentage of successful operations, not a failure
count. Getting the operator backwards here produces an alarm that fires constantly on a healthy
stream. `PutRecords.FailedRecords` is a count and uses greater-than as normal.

`PutRecords` attempts every record in the request and a single record failure does not stop the
rest, so partial batch failure is normal and the application is expected to detect and retry the
failed records. Set the threshold from history and the application's retry behaviour rather than at
zero.

### Throughput throttling

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `WriteProvisionedThroughputExceeded` | StreamName | Average | Workload-specific | 60 | 5/5 | GT | Producers throttled, unable to write |
| `ReadProvisionedThroughputExceeded` | StreamName | Average | Workload-specific | 60 | 5/5 | GT | Consumers throttled, stream begins backing up |

**Do not set these to zero.** AWS states plainly that throttled requests are usually retried and
that a zero threshold makes the alarm too sensitive. Set a percentage reflecting the application's
throttle rate and retry configuration.

**Capacity mode matters.** AWS scopes the write throttling alarm to streams in **Provisioned**
mode, where shard count determines throughput. For on-demand streams the alarm is less meaningful,
since capacity scales automatically. Check `StreamModeDetails` via `kinesis:DescribeStreamSummary`
and note the mode when recommending.

**Remediation differs by cause, and the metrics distinguish them.** Consistent write throttling
points at shard count or a poor partition key — AWS recommends a random partition key to spread
records evenly. Consistent read throttling points at shard count or at multiple consumers sharing
the `GetRecords` limit, where the remedy is registering consumers through Enhanced Fan-Out. If
adding shards does not reduce throttling, a **hot shard** is likely, found by enabling enhanced
monitoring and then split.

### Processing lag — the data-loss risk

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `GetRecords.IteratorAgeMilliseconds` | StreamName | Maximum | Workload-specific | 60 | 15/15 | GT | Records aging toward expiry because processing is too slow |
| `SubscribeToShardEvent.MillisBehindLatest` | StreamName, ConsumerName | Average | Workload-specific | 60 | 5/5 | GT | Enhanced Fan-Out consumer falling behind |

**`GetRecords.IteratorAgeMilliseconds` is the most consequential alarm on a Kinesis stream**, and it
has a concrete derivation anchor. AWS states that once iterator age passes **50% of the retention
period** there is a risk of data loss through record expiration. Retention defaults to 24 hours and
is configurable up to 365 days, so read the actual value from
`kinesis:DescribeStreamSummary` → `RetentionPeriodHours` and derive from that rather than assuming
the default. Fifty percent of retention is the ceiling; the practical threshold should sit well
below it to leave time to react.

Gradual iterator age growth usually means insufficient consumer resources or record-processing logic
that has not scaled with stream throughput. A fast mitigation is raising the retention period to buy
time while troubleshooting.

`SubscribeToShardEvent.MillisBehindLatest` applies **only to Enhanced Fan-Out consumers** and is
dimensioned per consumer, so recommend one per registered consumer — enumerate via
`kinesis:ListStreamConsumers`. Streams with only shared-throughput consumers do not publish it.
Note that a `SubscribeToShard` subscription lasts up to 5 minutes before it must be renewed, so
brief gaps are part of normal operation.

---

## Namespaces documented but out of scope for this version

For Step Functions, MSK, and Amazon MQ, AWS does not publish entries in the recommended alarms
list. See [recommended-alarms-unlisted-services.md](recommended-alarms-unlisted-services.md) for
how to handle services in that category.

---

## Sources

- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Amazon SQS available CloudWatch metrics](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-available-cloudwatch-metrics.html)
- [Amazon SQS dead-letter queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
- [Amazon SNS message delivery status and DLQs](https://docs.aws.amazon.com/sns/latest/dg/sns-dead-letter-queues.html)
- [Monitoring EventBridge Scheduler with CloudWatch](https://docs.aws.amazon.com/scheduler/latest/UserGuide/monitoring-cloudwatch.html)
