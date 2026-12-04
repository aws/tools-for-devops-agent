# Performance and Resilience Guardrails

Checks for Step 5. Load this before reporting any saving. A saving that adds
throttling, latency, or resilience risk is downgraded to **needs review**, keeps its
estimate for context, and is never presented as a ready-to-apply saving.

Sources:
- [CloudWatch throttling metrics](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling-cloudwatch.html)
- [Considerations when switching capacity modes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-switching-capacity-modes.html)

## Which findings the performance guardrails apply to

Apply the performance checks to every finding that reduces throughput headroom:

- switching from on-demand to provisioned (§4.4)
- lowering provisioned capacity (§4.4, §4.5)
- adding auto scaling, raising target utilization, or lowering minimum capacity (§4.5)
- setting an on-demand maximum throughput (§4.6)

Do not apply them to findings that do not change throughput: table class (§4.7), TTL
(§4.8), backups (§4.3, §4.11), or commitments (§4.13).

## Performance checks

Evaluate on the table and on each of its GSIs over the window. A GSI that throttles
writes also throttles writes to its table.

| Signal | Metric | Trigger |
|--------|--------|---------|
| Throttling | `ReadThrottleEvents`, `WriteThrottleEvents`, `ThrottledRequests` | Sum above zero in the window |
| Hot partition | `ReadKeyRangeThroughputThrottleEvents`, `WriteKeyRangeThroughputThrottleEvents` | Sum above zero in the window |
| On-demand cap | `ReadMaxOnDemandThroughputThrottleEvents`, `WriteMaxOnDemandThroughputThrottleEvents` | Sum above zero in the window |
| Latency drift | `SuccessfulRequestLatency` p99 per operation | The last 7 days' p99 is more than 1.5 times the first 7 days' p99 *(skill default)* |
| Thin headroom | Hourly consumed vs provisioned | Any hour with consumption above 90% of provisioned *(skill default)* |

If any trigger fires:
1. Set the finding to **needs review**.
2. Name the signal, the metric, and the value in the finding.
3. Hand off: state that the throttling, hot-partition, or latency cause should be
   diagnosed first. Name the matching DynamoDB troubleshooting skill if one is loaded
   (for example `dynamodb-latency`). Otherwise say that diagnosis is out of scope for
   this skill.
4. Do not diagnose the cause in this skill.

If the throttle metrics have no datapoints, treat throttling as zero. If latency data
is missing, report the latency check as `NO_METRICS` and lower confidence one level.

## Resilience rules

- **Backups (§4.3, §4.11):** never recommend a state where the table has no backup
  mechanism. State the recovery point and retention impact of each option.
- **Global Tables replicas (§4.10):** never recommend removing a replica as a ready
  saving. State the DR and Region-failover impact.
- **Deleting a table or GSI (§4.1, §4.2):** state that data or query capability is lost,
  and require owner confirmation.
- **Commitments (§4.13):** state the term length and that unused commitment is still
  billed.
