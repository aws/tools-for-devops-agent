# Metrics and Log Analysis Reference

Steps 4 and 5 of `SKILL.md` in detail: exactly which CloudWatch metrics to request per resource type,
the derived values to compute from them, and the log patterns to scan for.

Collection rules that apply throughout:

- **One** `cloudwatch.GetMetricData` call per resource, `Period: 21600` (6 hours), `StartTime` 7 days
  ago, `EndTime` now.
- A percentile goes in `MetricStat.Stat` as a string such as `"p99"`. `GetMetricData` has no
  `ExtendedStatistic` field; that belongs to `GetMetricStatistics` and `PutMetricAlarm`.
- A metric that returns no data because the configuration does not emit it is **not** a finding.
  Omit the row. An empty series only means "not emitted" when the dimensions below are right; for a
  metric you expected, report "no datapoints" in Scope Covered and never call it a measured zero.

---

## 4.1 Lambda — dimension `FunctionName`

| id | metricName | stat | unit |
|----|------------|------|------|
| `inv` | Invocations | Sum | count |
| `err` | Errors | Sum | count |
| `thr` | Throttles | Sum | count |
| `durAvg` | Duration | Average | ms |
| `durP90` | Duration | p90 | ms |
| `durP99` | Duration | p99 | ms |
| `durMax` | Duration | Maximum | ms |
| `conc` | ConcurrentExecutions | Maximum | count |
| `dlqErr` | DeadLetterErrors | Sum | count |
| `destFail` | DestinationDeliveryFailures | Sum | count |
| `iterAge` | IteratorAge | Maximum | ms |
| `asyncAge` | AsyncEventAge | Maximum | ms |
| `asyncDrop` | AsyncEventsDropped | Sum | count |
| `pcSpill` | ProvisionedConcurrencySpilloverInvocations | Sum | count |
| `pcUtil` | ProvisionedConcurrencyUtilization | Maximum | fraction (0–1) |
| `recDrop` | RecursiveInvocationsDropped | Sum | count |
| `extDur` | PostRuntimeExtensionsDuration | Average | ms |

`IteratorAge` only exists for stream event sources; `AsyncEventAge`/`AsyncEventsDropped` only for
async invocation; `pcSpill`/`pcUtil` only when provisioned concurrency is configured.
`ProvisionedConcurrencyUtilization` and the spillover metric are per alias or version: query them
with `FunctionName` plus `Resource` (`<function>:<alias-or-version>`), not `FunctionName` alone.
`RecursiveInvocationsDropped` > 0 is how a stopped recursive loop shows up (SLS-LMB-012); Lambda
does not write loop detection to the function's log group, and the metric is not emitted for a
function configured to allow recursive loops. Absent metrics are not findings.

## 4.2 Lambda — account level (once per Region, no dimensions)

| id | metricName | stat | unit |
|----|------------|------|------|
| `claimed` | ClaimedAccountConcurrency | Maximum | count |
| `unreserved` | UnreservedConcurrentExecutions | Maximum | count |

Compare `claimed` against the Region quota from `lambda.GetAccountSettings`
(`AccountLimit.ConcurrentExecutions`, default 1,000). CloudWatch's recommended alarm sits at ~90% of
that quota, so 90% is the HIGH threshold for concurrency headroom.

## 4.3 Event sources

| Service | Dimension | Metrics |
|---|---|---|
| SQS | `QueueName` | `ApproximateAgeOfOldestMessage` (Max), `ApproximateNumberOfMessagesVisible` (Avg), `ApproximateNumberOfMessagesNotVisible` (Avg), `NumberOfMessagesSent` (Sum), `NumberOfMessagesDeleted` (Sum) |
| SQS DLQ | `QueueName` | `ApproximateNumberOfMessagesVisible` (Max) — a non-zero DLQ depth is always reportable |
| SNS | `TopicName` | `NumberOfNotificationsFailed`, `NumberOfNotificationsRedrivenToDlq`, `NumberOfNotificationsFailedToRedriveToDlq`, `NumberOfNotificationsFilteredOut-InvalidAttributes` (all Sum) |
| EventBridge | `RuleName` | `FailedInvocations`, `ThrottledRules`, `InvocationsSentToDlq`, `InvocationsFailedToBeSentToDlq` (all Sum) |
| Scheduler | `ScheduleGroup` | `InvocationDroppedCount`, `InvocationsFailedToBeSentToDeadLetterCount`, `TargetErrorThrottledCount`, `InvocationThrottleCount` (all Sum) |
| Kinesis | `StreamName` | `GetRecords.IteratorAgeMilliseconds` (Max), `ReadProvisionedThroughputExceeded`, `WriteProvisionedThroughputExceeded`, `PutRecord.Success`, `GetRecords.Success` |

## 4.4 API Gateway

REST uses dimensions `ApiName, Stage`; HTTP and WebSocket use `ApiId, Stage`.

| id | metricName (REST / HTTP) | stat | unit |
|----|--------------------------|------|------|
| `count` | Count | Sum | count |
| `e4xx` | 4XXError / 4xx | Sum and Average | count / ratio |
| `e5xx` | 5XXError / 5xx | Sum and Average | count / ratio |
| `lat` | Latency | p90 | ms |
| `intLat` | IntegrationLatency | p90 | ms |
| `cacheHit` | CacheHitCount | Sum | count |
| `cacheMiss` | CacheMissCount | Sum | count |

WebSocket APIs additionally use `ClientError`, `IntegrationError`, `ExecutionError`, `MessageCount`.

Documented thresholds: 4XX and 5XX error **ratio** at 0.05 (5% of requests), `Latency` p90 at
2500 ms, `IntegrationLatency` p90 at 2000 ms.

## 4.5 Step Functions

Execution metrics, dimension `StateMachineArn`: `ExecutionsStarted`, `ExecutionsSucceeded`,
`ExecutionsFailed`, `ExecutionsTimedOut`, `ExecutionThrottled`, `ExecutionsAborted` (Sum),
`ExecutionTime` (Average and p99).

Task metrics use a different dimension, so read the definition first and query by task resource:

| Task `Resource` in the ASL | Metric (Sum) | Dimension |
|---|---|---|
| A Lambda function ARN directly (legacy) | `LambdaFunctionsTimedOut`, `LambdaFunctionsFailed` | `LambdaFunctionArn` |
| `arn:aws:states:::lambda:invoke` or another service integration | `ServiceIntegrationsTimedOut`, `ServiceIntegrationsFailed` | `ServiceIntegrationResourceArn` |
| An activity ARN | `ActivitiesTimedOut`, `ActivitiesHeartbeatTimedOut` | `ActivityArn` |

Querying task metrics by `StateMachineArn` returns nothing.

## 4.6 DynamoDB

Dimension `TableName`: `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits`,
`ReadThrottleEvents`, `WriteThrottleEvents` (Sum). `ThrottledRequests` and `SystemErrors` (Sum) need
`TableName` **and** `Operation`; query each operation the table serves (or use a `SEARCH` expression)
and sum them. `UserErrors` (Sum) has no dimensions: it is one account-and-Region figure, so query it
once per Region and do not attribute it to a table. Also
`SuccessfulRequestLatency` (Average, per `Operation`), and for provisioned tables the account-level
`AccountProvisionedReadCapacityUtilization` / `AccountProvisionedWriteCapacityUtilization` (Maximum)
against the documented 80% threshold. Repeat throttle metrics per GSI with the
`GlobalSecondaryIndexName` dimension.

The derived values computed from these metrics (error rate, throttle rate, timeout
headroom, concurrency headroom, memory utilization, cost weight) are defined in `SKILL.md` Step 4.

---

# Step 5 — Log Collection and Analysis

Per function, resolve the log group (`LoggingConfig.LogGroup`, default `/aws/lambda/<name>`) and:

```
logs.DescribeLogGroups   # logGroupNamePrefix; capture retentionInDays and storedBytes
logs.FilterLogEvents     # 7-day window, one call per pattern, limit results
```

A missing log group does not prove the function was never invoked: the role may lack `logs:*`
permissions, the group may have been deleted, or `LoggingConfig.LogGroup` may point elsewhere.
Cross-check `Invocations`. Zero means never invoked (`INFO`); non-zero means the logs are being lost,
which is itself a finding.

## 5.1 Pattern scan

The patterns below were validated against a live test bed. Two of them are easy to get wrong, so scan
for **all** the listed variants rather than the one you expect:

| Pattern | What it indicates |
|---|---|
| `Status: timeout` (in the REPORT line) **or** `Task timed out` | invocation hit the configured timeout. Current managed runtimes record the timeout as a `Status: timeout` field on the REPORT line and may emit no `Task timed out` message at all — scan for both |
| `Runtime.OutOfMemory` / `Runtime exited` | the runtime process was killed for exceeding the memory allocation |
| `MemoryError` (Python) / `JavaScript heap out of memory` (Node.js) / `OutOfMemoryError` (Java) | the language runtime's allocator refused the allocation. This is a memory failure that `Max Memory Used` will **not** reveal — see 5.2 |
| `Status: error` (in the REPORT line) | the invocation ended in an unhandled error. When the runtime itself failed, the REPORT line also carries an `Error Type` field — `Error Type: Runtime.OutOfMemory` is the clearest OOM signal available and needs no message-level scan |
| `Unable to import module` / `Cannot find module` | packaging or layer defect |
| `errorType` / `ERROR` / `Traceback` | handled and unhandled application errors |
| `Rate exceeded` / `ThrottlingException` / `TooManyRequestsException` | downstream AWS throttling |
| `ProvisionedThroughputExceededException` | DynamoDB or Kinesis throttling from inside the function |
| `AccessDenied` / `not authorized to perform` | execution-role permission gaps |
| `connect ETIMEDOUT` / `SocketTimeout` / `Connection refused` | downstream dependency or NAT/keep-alive issue |
| `ENOTFOUND` / `Temporary failure in name resolution` | DNS name resolution failure for a downstream host |
| `No space left on device` / `ENOSPC` | the function exhausted its `/tmp` ephemeral storage (SLS-LMB-040) |

Record occurrence counts per pattern over the 7-day window, and the first and last occurrence
timestamp for anything above zero.

Two failure modes never reach the function's log group, so no pattern scan can find them:

- **Recursive loops.** Use the `RecursiveInvocationsDropped` metric (4.1) for SLS-LMB-012.
- **VPC ENI errors.** `EC2ThrottledException` and `ENILimitReachedException` are errors the Invoke API
  returns to the caller. For SLS-LMB-015, check the subnets' free IPs (`ec2.DescribeSubnets`,
  `AvailableIpAddressCount`), and look for those error names in the caller's logs or an event source
  mapping's `LastProcessingResult`.

A timeout is also visible without any log scan: a REPORT `Duration` that equals the configured
`Timeout` almost exactly (for example `Duration: 5000.00 ms` on a 5-second timeout) is a timed-out
invocation. Use that as corroboration when log retention is short.

## 5.2 Memory and cold-start extraction

Every Lambda invocation emits a `REPORT` line, unless the function uses JSON logging with
`SystemLogLevel` above `INFO` (REPORT is an INFO-level platform record). Extract `Max Memory Used`, `Memory Size`,
`Init Duration` (cold starts only), `Billed Duration`, and `Status` when present.

Handle **both** log formats:

- Text (`LogFormat: Text`) — parse
  `REPORT RequestId: ... Duration: 12.34 ms Billed Duration: 100 ms Memory Size: 128 MB Max Memory Used: 18 MB Init Duration: 250.00 ms Status: timeout`
- JSON (`LogFormat: JSON`) — read `record.metrics.maxMemoryUsedMB`, `record.metrics.memorySizeMB`,
  `record.metrics.initDurationMs`, `record.metrics.billedDurationMs`

From the sampled REPORT lines compute peak `Max Memory Used`, memory utilization against
`MemorySize`, cold-start count as a share of invocations, and p99 `Init Duration`. The Lambda best
practices guide names `Max Memory Used` as the signal for over- and under-provisioning, and CloudWatch
recommends alarming Lambda Insights `memory_utilization` at 90%.

**`Max Memory Used` does not always reveal a memory failure.** When the language runtime's allocator
refuses a large allocation up front — a Python `MemoryError`, for instance — the pages are never
touched, so `Max Memory Used` can report a low figure on the very invocation that failed for lack of
memory. Observed in practice: a 128 MB function that failed with `MemoryError` reported
`Max Memory Used: 35 MB`. Treat the log evidence as authoritative for memory failures and
`Max Memory Used` as the signal for right-sizing a *healthy* function.

Sample rather than scan exhaustively: 200–500 REPORT lines spread across the window is enough to
size memory, and keeps the log-read cost bounded.
