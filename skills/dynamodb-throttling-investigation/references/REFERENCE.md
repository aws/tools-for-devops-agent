# Reference: DynamoDB throttle ceilings and quotas

`SKILL.md` carries the workflow and points here, section by section, for the lookup tables (throttling
reasons, documented messages, severity levels), the reads, the metric semantics, the escalation packet
fields, the edge cases and the AWS documentation behind every fact in these sections. Sections (j),
(n), (o) and (q) are in `RULES-AND-FIXES.md`.

## (a) The 16 throttling reasons, their metrics and tokens

A reason's resource is the ARN of the throttled table,
`arn:aws:dynamodb:<region>:<account-id>:table/<name>`, or of the throttled index,
`arn:aws:dynamodb:<region>:<account-id>:table/<name>/index/<index>`.

| Throttling reason | Cause-specific metric (index rows: the GSI series, section (m)) | Token |
|---|---|---|
| `TableReadKeyRangeThroughputExceeded` | `ReadKeyRangeThroughputThrottleEvents` | `KEY_RANGE` (or `ONDEMAND_RAMP`) |
| `TableWriteKeyRangeThroughputExceeded` | `WriteKeyRangeThroughputThrottleEvents` | `KEY_RANGE` (or `ONDEMAND_RAMP`) |
| `IndexReadKeyRangeThroughputExceeded` | `ReadKeyRangeThroughputThrottleEvents` (GSI) | `KEY_RANGE` (or `ONDEMAND_RAMP`) |
| `IndexWriteKeyRangeThroughputExceeded` | `WriteKeyRangeThroughputThrottleEvents` (GSI) | `GSI_BACKPRESSURE` |
| `TableReadProvisionedThroughputExceeded` | `ReadProvisionedThroughputThrottleEvents` | `PROVISIONED` |
| `TableWriteProvisionedThroughputExceeded` | `WriteProvisionedThroughputThrottleEvents` | `PROVISIONED` |
| `IndexReadProvisionedThroughputExceeded` | `ReadProvisionedThroughputThrottleEvents` (GSI) | `PROVISIONED` |
| `IndexWriteProvisionedThroughputExceeded` | `WriteProvisionedThroughputThrottleEvents` (GSI) | `GSI_BACKPRESSURE` |
| `TableReadMaxOnDemandThroughputExceeded` | `ReadMaxOnDemandThroughputThrottleEvents` | `ONDEMAND_MAX` |
| `TableWriteMaxOnDemandThroughputExceeded` | `WriteMaxOnDemandThroughputThrottleEvents` | `ONDEMAND_MAX` |
| `IndexReadMaxOnDemandThroughputExceeded` | `ReadMaxOnDemandThroughputThrottleEvents` (GSI) | `ONDEMAND_MAX` |
| `IndexWriteMaxOnDemandThroughputExceeded` | `WriteMaxOnDemandThroughputThrottleEvents` (GSI) | `ONDEMAND_MAX` (GSI back pressure from the GSI's own maximum) |
| `TableReadAccountLimitExceeded` | `ReadAccountLimitThrottleEvents` | `ACCOUNT_LIMIT` |
| `TableWriteAccountLimitExceeded` | `WriteAccountLimitThrottleEvents` | `ACCOUNT_LIMIT` |
| `IndexReadAccountLimitExceeded` | `ReadAccountLimitThrottleEvents` (GSI) | `ACCOUNT_LIMIT` |
| `IndexWriteAccountLimitExceeded` | `WriteAccountLimitThrottleEvents` (GSI) | `ACCOUNT_LIMIT` (GSI back pressure from the table-level write throughput limit, L-AB614373) |

The token names the lever. Two index-write reasons are GSI back pressure in mechanism but keep the
token of their lever. AWS documents the table-level quota (L-CF0CBE56 reads, L-AB614373 writes) two
ways. Per resource: ServiceQuotas.html says "for any table, or any individual GSI within that table",
general/gr/ddb.html "for a table or global secondary index", gsi-throttling.html "per-table (or any
individual GSI within that table)" and TroubleshootingThrottling.html "a table or GSI to exceed the
per-table account-level service quotas". Combined: throttling-account-limit-exceeded-mitigation.html
says "the maximum read or write capacity that any individual table and its GSIs can collectively
consume" and throttling-diagnosing-workflow.html "for a table and its indexes". An index's on-demand maximum is
that index's own setting.

## (b) Exception class versus reason

The exception class is not a reliable classifier. DynamoDB keeps the codes and messages of
`ProvisionedThroughputExceededException`, `ThrottlingException` and `RequestLimitExceeded` unchanged
for backward compatibility, so they do not map one to one onto reasons. Documented pairings differ
between AWS pages:

- `ProvisionedThroughputExceededException` carries provisioned reasons on provisioned tables, and
  AWS also shows it carrying `TableWriteKeyRangeThroughputExceeded`.
- `ThrottlingException` carries on-demand maximum reasons, key-range reasons on on-demand tables, and,
  per the GSI back-pressure page, `IndexWriteAccountLimitExceeded`. Without `ThrottlingReasons` it is
  also the control-plane rate limit ("Rate of requests exceeds the allowed throughput.").
- Observed on a test on-demand table (2026-11-16, AWS CLI 2.38.0): a hot-key write burst returned
  `ThrottlingException` (`__type` `com.amazon.coral.availability#ThrottlingException`) with the message
  "Throughput exceeds the current capacity of your table or index. DynamoDB is automatically scaling your
  table or index so please try again shortly. If exceptions persist, check if you have a hot key:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html" and
  `throttlingReasons: [{reason: TableWriteKeyRangeThroughputExceeded, resource: <table ARN>}]`; after
  `UpdateTable` set `MaxWriteRequestUnits`, random-key writes above it returned the same class with
  "Throughput exceeds the maximum OnDemandThroughput configured on table or index" and reason
  `TableWriteMaxOnDemandThroughputExceeded`. The CLI's default error format prints
  `throttlingReasons: <complex value>`; `--cli-error-format json` shows the list.
- `RequestLimitExceeded` is documented for on-demand requests above "the allowed account throughput"
  (Programming.Errors.html), which is the table-level quota of `ACCOUNT_LIMIT`, and carries
  `AccountLimitExceeded` reasons. Another service's `RequestLimitExceeded` (for example EC2) is API rate
  limiting of that service and goes to `service-quota-check`.
- Field casing varies by SDK serialization (`reason` and `resource`, or `Reason` and `Resource`).
- Strongly typed SDKs (Java 2.x, .NET, Go) model `ThrottlingException` as its own class from the SDK
  release of 2025-08-15; before it, Java surfaced a generic `DynamoDbException` with error code
  `ThrottlingException`. Exception handlers that compare the exact class can stop matching after an
  upgrade. Boto3 and the AWS CLI are not affected by that modelling change.
- A .NET application on `AWSSDK.DynamoDBv2` earlier than 3.7.407.29 (v3) or 4.0.1.9 (v4) gets a
  provisioned-table throttle as a generic `AmazonDynamoDBException` without retries; report that
  upgrade as a separate finding (`SKILL.md` Step 1).

### (b.1) Documented messages by exception class

| Exception | Documented message |
|---|---|
| `ProvisionedThroughputExceededException` | Programming.Errors.html: "You exceeded your maximum allowed provisioned throughput for a table or for one or more global secondary indexes. To view performance metrics for provisioned throughput vs. consumed throughput, open the Amazon CloudWatch console." |
| `ProvisionedThroughputExceededException` | throttling-diagnosing-workflow.html, Example 1 (reason `IndexWriteProvisionedThroughputExceeded` on a GSI): "The level of configured provisioned throughput for the index was exceeded" |
| `ThrottlingException`, on-demand maximum | "Throughput exceeds the maximum OnDemandThroughput configured on table or index" (observed on a test table with reason `TableWriteMaxOnDemandThroughputExceeded`) |
| `ThrottlingException`, key range on an on-demand table | "Throughput exceeds the current capacity of your table or index. DynamoDB is automatically scaling your table or index so please try again shortly. If exceptions persist, check if you have a hot key" followed by a link to the partition key design page (observed on a test table with reason `TableWriteKeyRangeThroughputExceeded`) |
| `ThrottlingException`, generic | "Rate of requests exceeds the allowed throughput." Control-plane rate limiting (rule 1 of section (n) in `RULES-AND-FIXES.md`) |
| `RequestLimitExceeded` | "Throughput exceeds the current throughput limit for your account." |

The message never decides the class on its own: the same `ThrottlingException` text can carry a
key-range, an on-demand-maximum or no reason at all. Read `ThrottlingReasons` when it is present.

## (c) Batches and transactions

- A throttled item inside `BatchWriteItem` is returned in `UnprocessedItems`, not raised; retry those
  items with backoff. If no item in the batch can be processed, the whole call is throttled.
- A transaction with a throttled item fails with `TransactionCanceledException`.
- `ThrottlingReasons` usually holds one entry; batch requests, transactions and writes touching
  several GSIs can return several (`SKILL.md` Step 1: one finding per reason and resource).
- `ThrottledRequests` increments for a batch only when every item in it is throttled, while
  `ReadThrottleEvents` and `WriteThrottleEvents` count each throttled item.

## (d) Partition arithmetic

- One read unit is one strongly consistent read per second, or two eventually consistent reads, of an
  item up to 4 KB; one write unit is one write per second of an item up to 1 KB.
- Example from bp-partition-key-design.html: a 20 KB item costs 5 read units per strongly consistent read, so one
  item supports about 600 strongly consistent reads per second before the 3,000-unit partition limit.
- Adaptive capacity can move a hot item to its own partition; that item is still capped at 3,000 read
  units and 1,000 write units per second, so a single key above that needs write sharding or a
  different access pattern.
- On a table with an LSI, each item collection lives in one partition and adaptive capacity does not
  split it across partitions.
- Split-for-heat: DynamoDB splits the hot partition so each new partition serves a smaller part of the
  keyspace (`SKILL.md` Step 5).

## (e) Warm throughput and the on-demand ramp

- Warm throughput is what a table or GSI can serve instantly, based on how far it has scaled. A new
  table typically shows `ReadUnitsPerSecond` 12,000 and `WriteUnitsPerSecond` 4,000.
- `KeyRangeThroughputExceeded` can cover traffic that temporarily exceeded warm throughput (DynamoDB
  then scales and the throttling is temporary) and traffic not spread over the key range (persistent).
  The first case is `ONDEMAND_RAMP` within the scope and conditions of rule 7 of section (n) in
  `RULES-AND-FIXES.md`, its onset condition included.
  This is the skill's composition of four
  documented facts: throttling-key-range-limit-exceeded-mitigation.html defines the reason as
  per-partition throughput limits; that page and throttling-diagnosing-workflow.html list pre-warm
  capacity as a remedy (the bullet "When a pre-warm helps key-range throttling" below quotes when); on-demand-capacity-mode.html gives the doubling rule and the 30-minute window that the
  next bullet quotes; new on-demand tables start at 4,000 writes per second and 12,000 reads per second.
- on-demand-capacity-mode.html, section "Initial throughput and scaling properties", in its own words:
  "On-demand capacity mode instantly accommodates up to double the previous peak traffic on a table."
  "However, throttling can occur if you exceed double your previous peak within 30 minutes." After the
  example "50,000 reads per second is the previously reached traffic peak.": "We recommend that you either
  pre-warm your table or space your traffic growth over at least 30 minutes before driving more than
  100,000 reads per second." And: "If your peak traffic exceeds double the peak, make sure that this growth
  occurs 30 minutes after you last reached the peak."
- When a pre-warm helps key-range throttling, in the pages' own words. Under
  TableReadKeyRangeThroughputExceeded and TableWriteKeyRangeThroughputExceeded,
  throttling-key-range-limit-exceeded-mitigation.html lists "Pre-warm capacity" first: "If throttling
  persists, check if your table is limited by its" warm throughput (its link to warm-throughput.html;
  under IndexReadKeyRangeThroughputExceeded, "If throttling persists, check if your GSI is limited by
  its"), then, under TableWriteKeyRangeThroughputExceeded, "Use warm throughput or increase write
  provisioned capacity in advance for expected traffic increases." (the read headings say "read"),
  and "Increasing warm throughput improves your table's ability to handle sudden traffic spikes before
  throttling occurs." Under IndexWriteKeyRangeThroughputExceeded the page lists "Redesign GSI partition
  key" first, then "Pre-warm capacity: Check if your GSI is limited by its" warm throughput, with no
  "If throttling persists", then "Use warm throughput or increase write provisioned capacity in
  advance for expected traffic increases." and "Increasing warm throughput improves your GSI's ability
  to handle sudden traffic spikes before throttling occurs."
  For the table headings it then says: "Identify your hot keys: If the table didn't resolve it automatically and your warm
  throughput is high or raising it didn't help, you'll need to identify specific hot keys." and, under
  TableWriteKeyRangeThroughputExceeded only, "If you see the same partition key appearing frequently in your throttling data, this indicates a
  concentrated hot key." warm-throughput.html: "Warm throughput refers to the number of read and write
  operations your DynamoDB table can instantaneously support." warm-throughput-scenarios.html, section
  "Warm throughput and uneven access patterns": "A table might have a warm throughput of 30,000 read
  units per second and 10,000 write units per second, but you could still experience throttling on
  reads or writes before hitting those values." "This is likely due to a hot partition." "each
  individual partition is limited to 1,000 write units per second and 3,000 read units per second."
  and "throttling can occur even before you reach the table's warm throughput values." The skill's
  reading of these, which none of these pages states in one sentence: every condition of rule 7 of
  section (n) in `RULES-AND-FIXES.md` holding, throttles spread over many keys included, is the
  "limited by its" warm throughput case, which a pre-warm fixes (`ONDEMAND_RAMP`); one dominant
  partition key value above the per-partition limit can throttle below warm throughput, and a
  pre-warm does not raise a partition's limit (`KEY_RANGE`). How the skill applies the page's
  remedy: when every condition of rule 7 holds, the throttling has stopped, and the pre-warm is set "in
  advance for expected traffic increases", before the next event; when throttling persists, in the
  cases of rule 7 in which throttling is still active, the page's check of warm throughput is one of
  the readings of the both-readings fix of section (o) of `RULES-AND-FIXES.md`. For a GSI's
  writes, rule 4 of section (n) applies the IndexWriteKeyRangeThroughputExceeded remedy the same two
  ways: the GSI pre-warm in the on-demand ramp case of rule 4, and one of the readings in its cases
  with two readings (section (o) of `RULES-AND-FIXES.md`).
- Pre-warming a table or a GSI is capped by the table-level quota (40,000 units per second by default).
  A pre-warm value that would pass that quota takes the quota prerequisite of section (j) of
  `RULES-AND-FIXES.md`, on its condition there: the quota is raised first and the warm throughput
  second, and only the first is a Service Quotas request.
- A table switched from provisioned to on-demand for the first time sustains at least 4,000 writes and
  12,000 reads per second, or its highest earlier provisioned capacity (AWS examples: 8,000 WCU and
  24,000 RCU stays at least 8,000 and 24,000; a table once provisioned at 10,000 sustains at least
  10,000).

## (f) Auto scaling details

- Scale-out triggers after two consecutive minutes above the target; scale-in after 15 consecutive data
  points below it. The number of data points cannot be adjusted, although AWS says the current number
  could change in the future.
- When a table is switched from provisioned to on-demand in the console, its auto scaling settings are
  deleted; with the CLI or an SDK they are kept for a later switch back.
- A GSI created on an existing table gets no auto scaling until the backfill finishes and the GSI is
  `ACTIVE`; manage its capacity by hand meanwhile.
- AWS recommends applying the table's auto scaling settings to its GSIs.
- Provisioned capacity cannot be raised past the quotas in section (j) of `RULES-AND-FIXES.md`. Its
  Quota prerequisite says when an answer states raising one first (its condition there needs a known
  value the change sets), and that raise is a prerequisite of the capacity change, not a fix of the
  throttle.

## (g) Global tables

- The table-level write throughput limit must be the same in every Region that has a replica; raise
  it in every replica Region, or adding a replica can fail with "Cannot create a replica of table ...
  because its exceeds your current account limit in region ...".
- On-demand maximum and warm throughput settings apply to all replicas.
- Replicated writes, including replicated TTL deletes, consume write capacity in each replica Region;
  `ConsumedWriteCapacityUnits` with `Source` `GlobalTable` shows them.
- Contributor Insights monitors each replica as a separate table.

## (h) Service Quotas details

- Step 6 calls: `servicequotas:GetServiceQuota` for the table-level read and the table-level write
  throughput limit in the table's Region; `GetAWSDefaultServiceQuota` for the default;
  `ListServiceQuotas` for every applied DynamoDB value; and
  `servicequotas:ListRequestedServiceQuotaChangeHistoryByQuota` for the same code, which finds a
  request already in flight (`PENDING` or `CASE_OPENED`).
- Service code `dynamodb`. Table-level read throughput limit `L-CF0CBE56`, table-level write
  throughput limit `L-AB614373`, default 40,000 each, adjustable. Concurrent control plane operations
  `L-1BB77E89`, default 500, adjustable.
- The CLI service name is `service-quotas`. Each quota applies per Region. What the table-level
  quota and the account-level provisioned quota (L-34F6A552 for reads, L-34F8CCC8 for writes) count in each capacity mode is in section (j) of
  `RULES-AND-FIXES.md`, Quota prerequisite.
- `ListRequestedServiceQuotaChangeHistoryByQuota` statuses: `PENDING`, `CASE_OPENED`, `APPROVED`,
  `DENIED`, `CASE_CLOSED`, `NOT_APPROVED`, `INVALID_REQUEST`. A request in `PENDING` or `CASE_OPENED`
  is in flight.
- Some agent runtimes refuse the request-history calls as mutative even though IAM allows them. A
  refused call means the check did not run; it is not evidence that no request is open.

## (i) Contributor Insights details

- The rules in `ContributorInsightsRuleList` (read with `cloudwatch:GetInsightRuleReport`, `SKILL.md`
  Step 5): `DynamoDBContributorInsights-PKT-<resource>-<timestamp>` (most throttled partition keys)
  and `...-SKT-...` (partition and sort keys); `PKC` and `SKC` hold the most accessed keys in accessed
  and throttled keys mode. Request `MaxContributorValue` and `Maximum`, the only meaningful statistics
  on these rules, for at most 25 contributors. Rules created after the window cannot show it.
- Throttled keys does not count write throttling caused by insufficient GSI write capacity; for GSI
  key skew read the GSI's most accessed keys.
- No single key dominates (a rolling hot partition): writes in key order (sequential timestamps, or
  items written in the order a `Scan` returned them) or a `Scan` walking the keyspace, so a different
  key range is hot each minute.
- Contributor Insights in throttled keys mode with no data means no throttling was recorded while it
  was on (a false signal, `SKILL.md` False-signal rules).
- Throttled keys mode emits events only for requests that end in `ProvisionedThroughputExceededException`,
  `ThrottlingException` or `RequestLimitExceeded`; accessed and throttled keys mode emits an event for
  every item read or written. contributorinsights_HowItWorks.html: throttled keys mode "processes events
  only when throttling occurs, making it cost-effective for continuous monitoring", so it can stay on
  at little cost.
- Contributor Insights does not see PartiQL requests or DAX cache hits.
- It publishes partition and sort key values to CloudWatch, readable by anyone with the CloudWatch
  permissions, including keys protected by fine-grained access control. Mention this when recommending
  that it be enabled on a table whose keys hold sensitive values.
- A `FAILED` status with `LimitExceededException` means the per-account Contributor Insights rule
  limit was reached.

## (k) Severity definitions

Severity is assigned per finding; a finding is never downgraded because another is more severe.

| Severity | Meaning | Example |
|---|---|---|
| Critical | Production traffic throttled now, and it will not stop without a change only the user can make | `ACCOUNT_LIMIT` at the quota during a launch; `GSI_BACKPRESSURE` on every base-table write |
| High | Sustained or recurring throttling past the burst window, with a known fix | one key above 1,000 write units per second (`KEY_RANGE`); auto scaling pinned at `MaxCapacity` |
| Medium | Transient throttling at spike onset, or a dated peak-event risk | auto scaling lag; `ONDEMAND_RAMP` at a launch; warm throughput below the expected peak |
| Low | Retries absorb it, or configuration debt without current impact | occasional throttling at 100 percent provisioned; Contributor Insights off; no throttle alarm |
| Info | Suppressed false signals and `NOT_A_THROTTLE` hand-offs | split-for-heat; control-plane rate limiting |

## (l) Configuration reads: the fields each Step 2 call must return

| Layer | How acquired | IAM action or fallback |
|---|---|---|
| Configuration: table settings, GSIs, auto scaling, Contributor Insights | Read from control plane | 11 actions: `dynamodb:DescribeTable`, `DescribeContributorInsights`, `DescribeLimits`, `DescribeGlobalTable`, `DescribeTableReplicaAutoScaling`, `DescribeTimeToLive`; `application-autoscaling:DescribeScalableTargets`, `DescribeScalingPolicies`, `DescribeScalingActivities`; `cloudwatch:ListMetrics`; `servicequotas:GetServiceQuota` |
| Request history | Read from CloudWatch, often denied (requires cross-account log delivery) | Requested but not checked if denied; Step 3 uses metrics only |
| Exception text, SDK version, expected peak rate | Asked | Prompt user; mark not provided if unavailable |
| Items, query plans | Never read (Contributor Insights reports can show partition and sort key values) | Out of scope for this skill |

All 20 actions the skill reads with, the ones `automation/iam-policy.json` lists, are granted by the
AWS managed policy `AIDevOpsAgentAccessPolicy`, so the default agent role needs nothing extra
(`SKILL.md` Inputs and discovery).

- Always: `dynamodb:DescribeTable`: `TableStatus`, `CreationDateTime`, `BillingModeSummary`
  (`PROVISIONED` or `PAY_PER_REQUEST`, `LastUpdateToPayPerRequestDateTime`), `ProvisionedThroughput`,
  `OnDemandThroughput` (`MaxReadRequestUnits`, `MaxWriteRequestUnits`), `WarmThroughput`
  (`ReadUnitsPerSecond`, `WriteUnitsPerSecond`, `Status`), `Replicas`, `LocalSecondaryIndexes`,
  `StreamSpecification` (`StreamEnabled`), and for every GSI its `IndexStatus`, `KeySchema`,
  `Projection` and its own throughput settings.
- Always: `dynamodb:DescribeContributorInsights` for the table and every GSI: status, mode
  (`THROTTLED_KEYS` or `ACCESSED_AND_THROTTLED_KEYS`) and `ContributorInsightsRuleList`.
- Provisioned mode: `application-autoscaling:DescribeScalableTargets` (namespace `dynamodb`, resource
  IDs `table/<name>` and `table/<name>/index/<index>`, dimensions such as
  `dynamodb:table:WriteCapacityUnits` and `dynamodb:index:WriteCapacityUnits`) for `MinCapacity`,
  `MaxCapacity` and `SuspendedState`; `DescribeScalingPolicies` for the target utilization;
  `DescribeScalingActivities` for when capacity changed; `dynamodb:DescribeLimits` (at most once a
  minute) for `AccountMaxReadCapacityUnits`, `AccountMaxWriteCapacityUnits`, `TableMaxReadCapacityUnits`
  and `TableMaxWriteCapacityUnits`.
- Global tables: `dynamodb:DescribeTableReplicaAutoScaling`, `dynamodb:DescribeGlobalTable` (version
  2017.11.29 Legacy only) and `dynamodb:DescribeTimeToLive` (TTL deletes replicate as replica writes).
- Discovery (`SKILL.md` Inputs and discovery): throttle counters publish only when throttling occurs
  and `ListMetrics` returns only metrics with data in the past two weeks, so each `ReadThrottleEvents`
  or `WriteThrottleEvents` result (a table, or a table and GSI pair) throttled recently.

Record which reads succeeded, which found nothing configured and which were denied. A denied read is
"not checked", never "fine".

## (m) Metric semantics: reading the Step 3 series correctly

The Step 3 reads, `cloudwatch:GetMetricData` (or `GetMetricStatistics`), namespace `AWS/DynamoDB`, statistic
`Sum`, period 60 seconds, over the window, for the table and for each GSI, and how to read what they return:

- the eight cause-specific metrics: `ReadKeyRangeThroughputThrottleEvents`,
  `WriteKeyRangeThroughputThrottleEvents`, `ReadProvisionedThroughputThrottleEvents`,
  `WriteProvisionedThroughputThrottleEvents`, `ReadMaxOnDemandThroughputThrottleEvents`,
  `WriteMaxOnDemandThroughputThrottleEvents`, `ReadAccountLimitThrottleEvents`,
  `WriteAccountLimitThrottleEvents`;
- the aggregates `ThrottledRequests` (dimensions `TableName` and `Operation`), `ReadThrottleEvents`
  and `WriteThrottleEvents`;
- `ConsumedReadCapacityUnits` and `ConsumedWriteCapacityUnits` (one minute's `Sum` divided by 60 is
  the average per second, which hides one-second spikes); `ProvisionedReadCapacityUnits` and
  `ProvisionedWriteCapacityUnits`; on-demand `OnDemandMaxReadRequestUnits`,
  `OnDemandMaxWriteRequestUnits`, `AccountMaxTableLevelReads` and `AccountMaxTableLevelWrites`.
- **GSI series need both `TableName` and `GlobalSecondaryIndexName`.** The `TableName` dimension
  alone returns the table's own events, not any index's, so a GSI throttle stays invisible until its
  series is read. (`WriteAccountLimitThrottleEvents` is documented with `TableName` only; read the
  table series for it.)
- **An empty series means "none recorded" only when the dimensions were right and the operation was
  active.** Throttle counters publish only when throttling occurs. Prove activity with nonzero
  `ConsumedReadCapacityUnits` or `ConsumedWriteCapacityUnits` in the same window; otherwise the series
  is unknown, not zero.
- `UserErrors` never counts `ProvisionedThroughputExceededException` (a false signal, `SKILL.md`
  False-signal rules).
- **`ThrottledRequests` increments once per request**, however many of its events were throttled: a
  `PutItem` on a table with three GSIs is four events, and one throttled index write adds one to
  `ThrottledRequests`. For `BatchGetItem` and `BatchWriteItem` it increments only when every item is
  throttled. It masks GSI back pressure; compare it with the event-level and cause-specific metrics of
  each resource.

## (p) Escalation packet fields

The escalation packet: what AWS Support will ask for, pre-filled. When it goes in is stated once, in
`SKILL.md`, Escalation packet and the inconclusive path.

- the table ARN and every GSI ARN involved, the Region and the account ID;
- the time window in UTC with the time zone stated, the onset time, the exact exception text with
  `ThrottlingReasons` (or "not available" with the SDK and version), and two or three request IDs;
- capacity mode and current settings: provisioned `ReadCapacityUnits` and `WriteCapacityUnits` per
  table and GSI, or `MaxReadRequestUnits`, `MaxWriteRequestUnits` and `WarmThroughput`;
- the window sums of the eight cause-specific metrics per table and GSI, plus `ThrottledRequests`,
  `ReadThrottleEvents` and `WriteThrottleEvents`, and the peak consumed units per second;
- Contributor Insights state and mode (top throttled keys if enabled), and auto scaling settings
  (`MinCapacity`, `MaxCapacity`, target utilization) with recent scaling activities;
- new or regression, and what changed before onset (deployment, traffic shift, capacity mode switch,
  new GSI, changed maximum, new batch job).

For `INCONCLUSIVE`, add the check that would decide: capture the exception from an SDK that returns
`ThrottlingReasons`, read the GSI series with both dimensions, widen the window, or enable
Contributor Insights in throttled keys mode before the next occurrence.

## Reference Links

- Troubleshooting throttling in Amazon DynamoDB (the four scenarios):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling.html
- Diagnosing throttling (`ThrottlingReasons`, the reason-to-metric table, Contributor Insights step,
  sequential access): https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-diagnosing-workflow.html
- DynamoDB throttling resolution guide (16 reasons in four categories):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/troubleshooting-throttling-diagnostics.html
- Key range throughput exceeded (hot partitions, split-for-heat, rolling hot partitions, pre-warm):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-key-range-limit-exceeded-mitigation.html
- Account limits exceeded (quota codes L-CF0CBE56 and L-AB614373):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-account-limit-exceeded-mitigation.html
- GSI write throttling and back pressure:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/gsi-throttling.html
- CloudWatch throttling metrics (`ThrottledRequests` once per request):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling-cloudwatch.html
- DynamoDB metrics and dimensions:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/metrics-dimensions.html
- Partition key design (3,000 read units and 1,000 write units per partition):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html
- Burst and adaptive capacity:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/burst-adaptive-capacity.html
- Quotas in Amazon DynamoDB (throughput quotas per capacity mode, the DynamoDB Streams write limit
  L-923BEB7A, global tables):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html
- DynamoDB endpoints and quotas (quota names and codes):
  https://docs.aws.amazon.com/general/latest/gr/ddb.html
- On-demand capacity mode (4,000 and 12,000, double the previous peak, 30 minutes, four switches):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode.html
- Maximum throughput for on-demand tables:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html
- Warm throughput: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html
- Warm throughput in different scenarios (uneven access patterns and hot partitions):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput-scenarios.html
- Checking warm throughput: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/check-warm-throughput.html
- Auto scaling: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/AutoScaling.html
- Contributor Insights, how it works:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/contributorinsights_HowItWorks.html
- Local secondary indexes and the 10 GB item collection limit:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html
- Error handling (exception names and messages):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html
- Time to Live and global tables:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html
- DescribeLimits (`AccountMaxReadCapacityUnits`, `AccountMaxWriteCapacityUnits`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeLimits.html
- DescribeTable (`Table` in the response, with `BillingModeSummary`, `ProvisionedThroughput` and
  `StreamSpecification`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeTable.html
- TableDescription (`BillingModeSummary` and `ProvisionedThroughput` of a table):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TableDescription.html
- BillingModeSummary (`BillingMode` values `PROVISIONED` and `PAY_PER_REQUEST`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BillingModeSummary.html
- DescribeContributorInsights:
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeContributorInsights.html
- DescribeGlobalTable (legacy global tables):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeGlobalTable.html
- Application Auto Scaling DescribeScalableTargets:
  https://docs.aws.amazon.com/autoscaling/application/APIReference/API_DescribeScalableTargets.html
- CloudWatch ListMetrics:
  https://docs.aws.amazon.com/AmazonCloudWatch/latest/APIReference/API_ListMetrics.html
- Service Quotas ListRequestedServiceQuotaChangeHistoryByQuota:
  https://docs.aws.amazon.com/servicequotas/2019-06-24/apireference/API_ListRequestedServiceQuotaChangeHistoryByQuota.html
- Launch announcement for granular throttling exceptions (2025-08-15):
  https://aws.amazon.com/about-aws/whats-new/2025/08/amazon-dynamodb-more-granular-throttle-error-exceptions
- Enhanced throttling observability in Amazon DynamoDB (AWS Database Blog):
  https://aws.amazon.com/blogs/database/enhanced-throttling-observability-in-amazon-dynamodb
- AWS SDK for .NET announcement on the DynamoDB retry and exception change:
  https://github.com/aws/aws-sdk-net/issues/3996
