# Lambda Troubleshooting Runbooks

Decision trees for when the user reports a **symptom** about one Lambda function ("why is X
erroring", "why is X throttling", "why is X timing out") instead of asking for a full review.
Use them after Steps 3 to 5 have collected configuration, metrics, and logs for that function.

Every step is read-only. Read metrics and logs. Never invoke the function. Recommend a fix and do
not apply it. Severities and detection rules come from `checks-lambda.md` and
`checks-event-sources.md`, so cite the check ID instead of restating a threshold. The log pattern
table is in `metrics-and-logs.md` section 5.1.

Log source: `/aws/lambda/<function-name>`. Use `logs.FilterLogEvents` for a keyword scan or
`logs.StartQuery` for aggregation. Scope every query to the incident window.

## Runbook A: Elevated errors

1. From `Errors` and `Invocations`, find the onset time. Compare it with the function's
   `LastModified`. An error onset that matches a deploy points at the change.
2. Classify the failure from the logs, then follow the row:

| Log signature | Likely cause | Next step |
|---|---|---|
| `Status: timeout` or `Task timed out` | Invocation hit the timeout | Runbook C |
| `Runtime.OutOfMemory`, `Error Type: Runtime.OutOfMemory`, or a language allocator error | Memory exhaustion | SLS-LMB-033 and SLS-LMB-033a. Check `Max Memory Used`, and remember it can under-report |
| `Unable to import module` or `Cannot find module` | Bad deployment package or layer | Compare the package or layer version with the last working deploy |
| `AccessDenied` or `not authorized to perform` | Execution role is missing an action | Name the denied action and resource from the message. Recommend adding that action only |
| `ThrottlingException`, `Rate exceeded`, or `TooManyRequestsException` from a downstream | Downstream throttling | Add retry with backoff and jitter at the caller. Check SLS-LMB-026 |
| `connect ETIMEDOUT`, `ENOTFOUND`, or `Connection refused` | Network path, DNS, or downstream outage | Runbook D |
| `Traceback` or an unhandled `errorType` | Application error | Report the top stack frames by count. Tie it to a deploy if the onset matches |

3. Check where failures go. Review `DeadLetterErrors` and `DestinationDeliveryFailures`. If an
   async function has no `OnFailure` destination or DLQ, report SLS-LMB-001. Failed events are
   otherwise dropped.
4. If every invocation failed, report SLS-LMB-011 and treat it as an active incident.

## Runbook B: Throttling

1. Confirm `Throttles` > 0 and note whether the function is synchronous (SLS-LMB-022) or
   async or stream-driven (SLS-LMB-023).
2. Find which ceiling applies:
   - `lambda.GetFunctionConcurrency`. A `ReservedConcurrentExecutions` of `0` throttles every
     invocation (SLS-LMB-025). Confirm whether that is deliberate containment.
   - `lambda.GetAccountSettings` against `ClaimedAccountConcurrency`. See SLS-LMB-020 and
     SLS-LMB-021.
   - Whether another function's reserved concurrency is taking from the shared pool
     (SLS-LMB-024). `UnreservedConcurrentExecutions` is in `metrics-and-logs.md`.
3. Recommend, in this order: reserve concurrency for the throttled function, request a quota
   increase if the account pool is the limit, and rebalance reservations. For spiky synchronous
   traffic, provisioned concurrency smooths cold starts but does not raise the throttle ceiling.

## Runbook C: Timeouts

1. Compare `Duration` p90 and maximum with the configured `Timeout`. Count `Status: timeout`
   and `Task timed out` matches. See SLS-LMB-030 and SLS-LMB-032.
2. Find the slow segment in the logs: a downstream call, retries, or cold-start initialization.
   If timeouts cluster on cold starts, compare them with `Init Duration`.
3. Check the caller. For API Gateway, a `Timeout` above the integration timeout means the client
   gets a 504 while the function keeps running (SLS-LMB-034).
4. Recommend, in this order: shorten or fix the slow downstream call and add a client timeout
   shorter than the function timeout so it fails fast, raise memory only if the work is
   CPU-bound, and raise the function timeout last, with evidence that the work needs it.

## Runbook D: VPC and network errors

1. Confirm the function has a `VpcConfig`. If not, the cause is not VPC networking.
2. Read-only checks:
   - Free IPs in each subnet (`ec2.DescribeSubnets`, `AvailableIpAddressCount`), and
     `EC2ThrottledException` or `ENILimitReachedException` from the caller. See SLS-LMB-015.
   - Subnets in fewer than two Availability Zones (SLS-LMB-016).
   - Security group egress rules, and whether the target is reachable through a NAT gateway or a
     VPC endpoint.
3. If name resolution is the suspected cause (`ENOTFOUND`, intermittent resolution failures),
   hand off to the `aws-vpc-dns-investigation` skill and pass the function name, subnets, and
   failing hostname.

## Runbook E: Cold-start latency

1. From `Init Duration`, report the share of invocations that cold start and the p99 init time
   (SLS-LMB-035). This check is INFO unless the user gives a latency target.
2. Likely causes: heavy initialization, a large package, and Java or .NET runtime start. VPC
   attachment is not a cold-start cause: Lambda creates the network interfaces when the function is
   created or its VPC configuration changes, not per invocation.
3. Recommend, in this order: move SDK client and connection setup outside the handler, trim the
   package, SnapStart for Java (SLS-LMB-038), and provisioned concurrency for predictable latency.
   If provisioned concurrency is already set and `ProvisionedConcurrencySpilloverInvocations` is
   above zero, see SLS-LMB-036.

## Runbook F: Stream consumer lag (Kinesis and DynamoDB Streams)

1. Confirm `IteratorAge` is rising. SLS-STR-008 and SLS-STR-007 set the severity. Check whether
   records are close to expiring from the stream.
2. Find the cause: slow per-record processing, too little parallelism, or a poison record that
   blocks a shard. A batch that keeps failing on the same shard points at a poison record.
3. Check the mapping for `BisectBatchOnFunctionError` (SLS-STR-003), bounded retries
   (SLS-STR-005), and an `OnFailure` destination (SLS-STR-002).
4. Recommend, in this order: enable bisection and an `OnFailure` destination so one bad record
   does not block the shard, reduce per-record work or raise memory, and raise
   `ParallelizationFactor` (SLS-STR-011).
