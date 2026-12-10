# Reference: DynamoDB throttle ceilings and quotas

`SKILL.md` carries the workflow and points here, section by section, for the lookup tables (verdict
tokens, throttling reasons, documented messages, severity levels), the edge cases and the AWS
documentation behind every fact.

## (a) The 16 throttling reasons, their metrics and tokens

| Throttling reason | Cause-specific metric (index rows: add `GlobalSecondaryIndexName`) | Token |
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
| `IndexWriteAccountLimitExceeded` | `WriteAccountLimitThrottleEvents` (GSI) | `ACCOUNT_LIMIT` (GSI back pressure from the per-table quota) |

The token names the lever. Two index-write reasons are GSI back pressure in mechanism but keep the
token of their lever. AWS documents the per-table quota two ways: ServiceQuotas.html, general/gr/ddb.html,
gsi-throttling.html and TroubleshootingThrottling.html say "for any table, or any individual GSI within
that table" (per resource); throttling-account-limit-exceeded-mitigation.html and
throttling-diagnosing-workflow.html say "collectively to a table and all its GSIs combined". An
index's on-demand maximum is that index's own setting.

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
- `RequestLimitExceeded` is documented for the on-demand account throughput limit and carries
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
| `ProvisionedThroughputExceededException` | Throttling diagnosis workflow Example 1: "The level of configured provisioned throughput for the table was exceeded. Consider increasing your provisioning level with the UpdateTable API." Index form: "The level of configured provisioned throughput for the index was exceeded" |
| `ThrottlingException`, on-demand maximum | "Throughput exceeds the maximum OnDemandThroughput configured on table or index" (observed on a test table with reason `TableWriteMaxOnDemandThroughputExceeded`) |
| `ThrottlingException`, key range on an on-demand table | "Throughput exceeds the current capacity of your table or index. DynamoDB is automatically scaling your table or index so please try again shortly. If exceptions persist, check if you have a hot key" followed by a link to the partition key design page (observed on a test table with reason `TableWriteKeyRangeThroughputExceeded`) |
| `ThrottlingException`, generic | "Rate of requests exceeds the allowed throughput." Control-plane rate limiting (`SKILL.md` Step 4, rule 1) |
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
- Example from burst-adaptive-capacity.html: a 20 KB item costs 5 read units per strongly consistent read, so one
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
  The first case is `ONDEMAND_RAMP` within the scope and conditions of `SKILL.md` Step 4, rule 7,
  its onset condition included.
  This is the skill's composition of four
  documented facts: throttling-key-range-limit-exceeded-mitigation.html defines the reason as
  per-partition throughput limits; that page and throttling-diagnosing-workflow.html list pre-warm
  capacity as a remedy; on-demand-capacity-mode.html says on-demand instantly accommodates double the
  previous peak on a table and throttling can occur past double within 30 minutes; new on-demand tables start at
  4,000 writes per second and 12,000 reads per second.
- Pre-warming a table or a GSI is capped by the per-table quota. A launch planned above 40,000 units
  per second needs the quota raised first and the warm throughput raised second; only the first part
  is a Service Quotas request.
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
- Provisioned capacity cannot be raised past the quotas in section (j), Quota prerequisite; raising
  those quotas is a prerequisite of such a capacity change, not a fix of the throttle.

## (g) Global tables

- The table-level write throughput limit must be the same in every Region that has a replica; raise
  it in every replica Region, or adding a replica can fail with "Cannot create a replica of table ...
  because its exceeds your current account limit in region ...".
- On-demand maximum and warm throughput settings apply to all replicas.
- Replicated writes, including replicated TTL deletes, consume write capacity in each replica Region;
  `ConsumedWriteCapacityUnits` with `Source` `GlobalTable` shows them.
- Contributor Insights monitors each replica as a separate table.

## (h) Service Quotas details

- Service code `dynamodb`. Table-level read throughput limit `L-CF0CBE56`, table-level write
  throughput limit `L-AB614373`, default 40,000 each, adjustable. Concurrent control plane operations
  `L-1BB77E89`, default 500.
- The CLI service name is `service-quotas`. Each quota applies per Region. What the table-level
  quota and the account-level provisioned quota count in each capacity mode is in section (j), Quota prerequisite.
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
  every item read or written.
- Contributor Insights does not see PartiQL requests or DAX cache hits.
- It publishes partition and sort key values to CloudWatch, readable by anyone with the CloudWatch
  permissions, including keys protected by fine-grained access control. Mention this when recommending
  that it be enabled on a table whose keys hold sensitive values.
- A `FAILED` status with `LimitExceededException` means the per-account Contributor Insights rule
  limit was reached.

## (j) Verdict tokens: signal, metric, mode, Service Quotas

Only `ACCOUNT_LIMIT` takes a DynamoDB throughput quota increase (codes in (h)). For `INCONCLUSIVE`,
whether one applies is not known until the one check that would decide. `NOT_A_THROTTLE` takes no
DynamoDB throughput quota increase and names the real limit and its owner from `SKILL.md` Step 4,
rule 1 (another service's quota belongs to `service-quota-check`). Every other token takes none as
its fix.

**Quota prerequisite.** When a change this skill writes out (a token's own fix, or a requested change
in part 3 of `SKILL.md`'s four-part answer) sets provisioned capacity or warm throughput, state the
lines below that apply to it. A quota the change would pass is raised first; that raise is a
prerequisite of that change, not a fix of the throttle. ServiceQuotas.html gives the rules per
capacity mode, and general/gr/ddb.html the names and codes:

- Provisioned mode (a provisioned table, or an on-demand table the change switches to `PROVISIONED`).
  The table-level quota (table-level read throughput limit `L-CF0CBE56`, table-level write throughput
  limit `L-AB614373`, 40,000 each by default) is "the maximum amount of read and
  write capacity units that can be provisioned for any table or any of its GSIs in the Region": each
  table and each GSI is compared with it on its own. Warm throughput is compared with it too:
  warm-throughput.html says "You can pre-warm your table up to the table or index quota limit for your
  account in that Region". The account-level provisioned quota (account-level read
  throughput limit `L-34F6A552`, account-level write throughput limit `L-34F8CCC8`, 80,000 each by
  default) applies to the table plus all its GSIs, and to "the total of all provisioned tables and
  their GSIs" in the Region. This skill does not total the provisioned capacity of every table in the
  Region, so before a provisioned change is applied the user compares the Region's provisioned
  total, this change included, with `DescribeLimits`
  `AccountMaxReadCapacityUnits` or `AccountMaxWriteCapacityUnits`. A table with DynamoDB Streams enabled
  (`StreamSpecification` `StreamEnabled`, section (l)) is also held to the write throughput limit for
  DynamoDB Streams, `L-923BEB7A`, 40,000 write capacity units per table by default.
- On-demand mode. The table-level quota is "the maximum read and write capacity units that are
  available for any table, or any individual GSI within that table", so a warm throughput value is
  compared with it for the table and for each GSI. Two AWS pages describe this quota as the table and
  all its GSIs combined (section (a)), so check both, as `SKILL.md` Step 8 does. "No account-level read
  and write throughput quotas are applied to tables in on-demand mode."
- Global table: the replica-Region rule for the table-level write throughput limit is in section (g).

`ACCOUNT_LIMIT` (`AccountLimitExceeded`) is an on-demand token, so its quota is the table-level quota,
not the account-level provisioned quota. Other lines of this skill name the table-level quota in
other words: "the account-level quota" (the `SKILL.md` description and opening paragraph, and
`README.md` Purpose and When to use); "the per-table account-level quota" (the `SKILL.md` opening
paragraph, Verdict tokens and Step 4, section (n), and `README.md` Purpose and Key Capabilities);
"the per-table quota" (`SKILL.md` Steps 6 and 8, and sections (a), (e) and (o)); "the per-table
account quota" (section (o)); "account quota" (`metadata.summary`); and "Per-table read quota"
and "write quota" (the `ACCOUNT_LIMIT` row below).

| Token | Signal | Cause-specific metric | Mode | DynamoDB throughput quota increase? |
|---|---|---|---|---|
| `KEY_RANGE` | limit type `KeyRangeThroughputExceeded` on a table, or on reads from an index: a hot or rolling partition, unless the `ONDEMAND_RAMP` row holds | `ReadKeyRangeThroughputThrottleEvents`, `WriteKeyRangeThroughputThrottleEvents` | both | No. The per-partition ceiling is 3,000 read units and 1,000 write units per second |
| `PROVISIONED` | `ProvisionedThroughputExceeded` on a table, or on reads from an index | `ReadProvisionedThroughputThrottleEvents`, `WriteProvisionedThroughputThrottleEvents` | provisioned | No. The capacity setting of the table, or of the index for reads, or auto scaling lag |
| `GSI_BACKPRESSURE` | `IndexWriteProvisionedThroughputExceeded` or `IndexWriteKeyRangeThroughputExceeded` while the application writes to the base table | the GSI's own series of the matching metric | both | No. The GSI's write capacity for `IndexWriteProvisionedThroughputExceeded`, the GSI's partition key for `IndexWriteKeyRangeThroughputExceeded`, or, in the on-demand ramp case of section (o), that case's fix |
| `ONDEMAND_MAX` | `MaxOnDemandThroughputExceeded` | `ReadMaxOnDemandThroughputThrottleEvents`, `WriteMaxOnDemandThroughputThrottleEvents` | on-demand | No. The owner-set `MaxReadRequestUnits` or `MaxWriteRequestUnits` |
| `ACCOUNT_LIMIT` | `AccountLimitExceeded` | `ReadAccountLimitThrottleEvents`, `WriteAccountLimitThrottleEvents` | on-demand | Yes. Per-table read quota L-CF0CBE56 and write quota L-AB614373, default 40,000 each, adjustable |
| `ONDEMAND_RAMP` | `KeyRangeThroughputExceeded` on a table, or on reads from an index, when every condition of `SKILL.md` Step 4, rule 7 holds, its onset condition included; that rule states them in full | key-range events that stop once DynamoDB scales | on-demand | No. Pre-warm with warm throughput, or, for a table past double its peak of the last 30 minutes, spread growth over 30 minutes |
| `INCONCLUSIVE` | no throttling reason and no cause-specific metric in the window | only `ThrottledRequests`, `ReadThrottleEvents`, `WriteThrottleEvents` | any | Not known until the one check that would decide. Escalation packet |
| `NOT_A_THROTTLE` | not a table throughput throttle (`SKILL.md` Step 4, rule 1) | none | any | No DynamoDB throughput quota increase. Name the real limit and its owner from `SKILL.md` Step 4, rule 1; another service's quota belongs to `service-quota-check` |

The eight cause-specific metrics are the Read and Write forms of four names: `KeyRangeThroughputThrottleEvents`,
`ProvisionedThroughputThrottleEvents`, `MaxOnDemandThroughputThrottleEvents` and `AccountLimitThrottleEvents`.
Index series need both `TableName` and `GlobalSecondaryIndexName`; `WriteAccountLimitThrottleEvents` is
documented with `TableName` only.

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
| Item data, query plans | Never read | Out of scope for this skill |

All 20 actions the skill reads with, the ones `automation/iam-policy.json` lists, are granted by the
AWS managed policy `AIDevOpsAgentAccessPolicy`, so the default agent role needs nothing extra
(`SKILL.md` Inputs and discovery).

- `dynamodb:DescribeTable`: `TableStatus`, `CreationDateTime`, `BillingModeSummary` (`PROVISIONED` or
  `PAY_PER_REQUEST`, `LastUpdateToPayPerRequestDateTime`), `ProvisionedThroughput`,
  `OnDemandThroughput` (`MaxReadRequestUnits`, `MaxWriteRequestUnits`), `WarmThroughput`
  (`ReadUnitsPerSecond`, `WriteUnitsPerSecond`, `Status`), `Replicas`, `LocalSecondaryIndexes`,
  `StreamSpecification` (`StreamEnabled`), and for every GSI its `IndexStatus`, `KeySchema`,
  `Projection` and its own throughput settings.
- `dynamodb:DescribeContributorInsights` for the table and every GSI: status, mode (`THROTTLED_KEYS`
  or `ACCESSED_AND_THROTTLED_KEYS`) and `ContributorInsightsRuleList`.
- Provisioned mode: `application-autoscaling:DescribeScalableTargets` (namespace `dynamodb`, resource
  IDs `table/<name>` and `table/<name>/index/<index>`, dimensions such as
  `dynamodb:table:WriteCapacityUnits` and `dynamodb:index:WriteCapacityUnits`) for `MinCapacity`,
  `MaxCapacity` and `SuspendedState`; `DescribeScalingPolicies` for the target utilization;
  `DescribeScalingActivities` for when capacity changed; `dynamodb:DescribeLimits` (at most once a
  minute) for the provisioned maximums per table and per account.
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

## (n) Classification rules in detail

The Step 4 rules in full, in the order `SKILL.md` applies them. A reason from Step 1 decides; without one,
a nonzero cause-specific series from Step 3 decides with the same mapping.

1. **`NOT_A_THROTTLE`: not a table throughput throttle.** Neither table capacity nor a throughput
   quota fixes any of these; say so.
   - `ThrottlingException` "Rate of requests exceeds the allowed throughput." on a control-plane call,
     such as `DescribeTable` in a loop, is API rate limiting (control-plane calls made too rapidly), not
     a table ceiling. Fix the caller: cache the table description, call less often, back off.
   - `ItemCollectionSizeLimitExceededException` ("Collection size exceeded.") is the item collection
     size limit of tables with a local secondary index: the items sharing one partition key value, in
     the table and its LSIs, cannot exceed 10 GB. It does not apply to GSIs or to tables without an
     LSI. Fix the data model (delete, shrink or archive items in that collection, or serve the pattern
     from a GSI) and track sizes with `ReturnItemCollectionMetrics` set to `SIZE`. Item size
     questions go to `dynamodb-data-health-inspection`.
   - `LimitExceededException` ("Too many operations for a given subscriber.") is the control-plane
     concurrency limit: at most 500 tables and indexes `CREATING`, `DELETING` or `UPDATING` at once.
   - Connection timeouts with no throttle events go to `aws-db-connectivity-pathtrace`, slow
     successful requests to `dynamodb-latency`, throttling from another service to
     `service-quota-check`.
2. **`ACCOUNT_LIMIT`: any `AccountLimitExceeded` reason.** An on-demand table or GSI alone, or the
   table and its GSIs combined (the two scopes AWS documents, section (a)), consumed more than the
   per-table account-level quota of the Region.
   `IndexWriteAccountLimitExceeded` after a base-table write is GSI back pressure from the same quota;
   the token stays `ACCOUNT_LIMIT` because the quota is the lever.
3. **`ONDEMAND_MAX`: any `MaxOnDemandThroughputExceeded` reason.** Traffic passed the
   `MaxReadRequestUnits` or `MaxWriteRequestUnits` the owner set on the table or GSI: a setting, not a
   Service Quota. `IndexWriteMaxOnDemandThroughputExceeded` after a base-table write is back pressure
   from the GSI's own maximum: still `ONDEMAND_MAX`, on the index.
4. **`GSI_BACKPRESSURE`: `IndexWriteProvisionedThroughputExceeded` or
   `IndexWriteKeyRangeThroughputExceeded`.** GSIs are updated asynchronously; when a GSI cannot absorb
   the updates, DynamoDB throttles the write to the base table. The exception points at the GSI
   through its ARN although the throttled operation is the base-table write, so the base table can
   have plenty of capacity. `IndexWriteProvisionedThroughputExceeded` means the GSI lacks write
   capacity; `IndexWriteKeyRangeThroughputExceeded` means a hot GSI partition. Typically the cause
   is a low-cardinality GSI partition key such as `status` with a few values; on an on-demand GSI
   whose own writes meet the onset condition of `SKILL.md` Step 4, rule 7, with throttles spread
   over many keys that stopped as the GSI scaled, the cause is writes that outgrew the GSI's
   scaling. Section (o) gives the fix for each cause.
5. **`PROVISIONED`: `ProvisionedThroughputExceeded` on a table, or on reads from an index.** Consumed
   capacity at the provisioned value without auto scaling is under-provisioning; auto scaling at
   `MaxCapacity` makes the maximum the ceiling; `DynamicScalingOutSuspended` true means scale-out is
   off; a GSI created on an existing table has no auto scaling until `ACTIVE`. Throttling only in the
   first minutes of each spike, with capacity rising afterwards in `DescribeScalingActivities`, is
   **auto scaling lag**, not a failure: auto scaling triggers only after consumed capacity breaches the
   target utilization for two consecutive minutes, its CloudWatch alarms can add up to a few minutes,
   and spikes more than a minute apart might not trigger it. The `UpdateTable` it issues takes several
   minutes to apply, and requests above the previous provisioned capacity are throttled meanwhile.
6. **`KEY_RANGE`: `KeyRangeThroughputExceeded` on a table, or on reads from an index.** One partition
   exceeded its own ceiling of 3,000 read units and 1,000 write units per second, in either capacity
   mode, however much table capacity is left; throttling while table-level consumed capacity is far
   below provisioned is the signature. A read unit is one strongly consistent read (two eventually
   consistent) per second of up to 4 KB, a write unit one write per second of up to 1 KB. Adaptive
   capacity can isolate a busy item on its own partition, but that item still tops out at 3,000 read
   units and 1,000 write units per second, and on a table with an LSI it does not split item
   collections. Continue with Step 5 unless rule 7 holds.
7. **`ONDEMAND_RAMP`: on-demand growth that outgrew scaling, on a table or on reads from an index.** `KeyRangeThroughputExceeded`
   can cover traffic that temporarily exceeded the warm throughput of a table or index; section (e)
   gives the composition and the documented on-demand rates. Decide it when every condition of
   `SKILL.md` Step 4, rule 7 holds; that rule states them in full, its onset condition included, and its scope is
   a key-range reason or metric on a table, or on reads from an index.
8. **`INCONCLUSIVE`: nothing above decides.** No reason, and none of the eight cause-specific series
   is nonzero with correct dimensions and an active operation, so only aggregates show throttling. Do
   not infer the class from `WriteThrottleEvents`, `ReadThrottleEvents` or `ThrottledRequests` alone.
   Name the likeliest class as a candidate with the check that decides it, and emit the escalation
   packet.

## (o) Fixes per token in detail

The Step 7 fixes in full: the exact setting, the resource and the value for each token, as recommendations
the user applies.

- **`KEY_RANGE`:** neither table capacity nor a Service Quotas increase moves the per-partition
  ceiling; recommend neither. One hot key: write sharding expands the key space. A random suffix
  appends a number from a fixed range to the partition key value, for example `1` to `200` after a
  date (bp-partition-key-sharding.html: `2014-07-09.1` through `2014-07-09.200`); writes spread across partitions, but reading one day
  means a `Query` for every suffix and merging the results. A calculated suffix derives the number
  from something the application can compute when it reads, for example a hash of `OrderId` modulo
  200, plus 1, so a single item stays reachable with `GetItem`. Hot reads: eventually consistent reads
  use half the read units. Rolling hot partition: rate-limit `Scan` reads below 3,000 read units per
  second per key range with parallel (segmented) scans, and rate-limit writes made in key order below
  1,000 write units per second per key range. Long term: a higher-cardinality partition key, which
  means migrating the data.
- **`PROVISIONED`:** raise `ReadCapacityUnits` or `WriteCapacityUnits` on the named table, or on the
  named GSI through `GlobalSecondaryIndexUpdates`, with `UpdateTable`; `ProvisionedThroughput` carries
  both `ReadCapacityUnits` and `WriteCapacityUnits` (API_ProvisionedThroughput.html: each "Required:
  Yes"). On a provisioned table, set the side that does not change to its current value in
  `DescribeTable` `ProvisionedThroughput`. On a table in on-demand mode
  (`BillingModeSummary.BillingMode` `PAY_PER_REQUEST` in `DescribeTable`), the change includes
  `UpdateTable` with `BillingMode` `PROVISIONED` and `ProvisionedThroughput` carrying both
  (API_UpdateTable.html: "When switching from pay-per-request to provisioned capacity, initial
  provisioned capacity values must be set."), and the switch sets provisioned values for the table
  and for each GSI (an `Update` for each GSI's `IndexName` in `GlobalSecondaryIndexUpdates`, as in
  the `GSI_BACKPRESSURE` fix). Set each value the user did not name from that resource's consumed
  capacity (the side the user named keeps the user's value):
  bp-switching-capacity-modes.html says "choose the right provisioned capacity settings of your table
  and global secondary indexes by using Amazon CloudWatch to look at your historical consumption",
  and for a global table "look at the maximum consumption across all your regional replicas for base
  tables and global secondary indexes"; API_UpdateTable.html: "The initial provisioned capacity values
  are estimated based on the consumed read and write capacity of your table and global secondary
  indexes over the past 30 minutes." With auto scaling, raise
  `MinCapacity` to cover the spike, lower the target utilization (allowed range 20 to 90 percent),
  raise `MaxCapacity` if reached, and give every GSI the same auto
  scaling. Or switch to on-demand (up to four switches to on-demand per 24-hour rolling window; the
  switch takes several minutes at the previous provisioned throughput). No Service Quotas increase
  fixes it; when the fix sets provisioned capacity or warm throughput, also state the quota
  prerequisite of section (j) that applies to it.
- **`GSI_BACKPRESSURE`:** base table capacity is not the lever. For
  `IndexWriteProvisionedThroughputExceeded` (a provisioned GSI that lacks write capacity), raise the
  GSI's own `WriteCapacityUnits` with `UpdateTable`: an `Update` for that GSI's `IndexName` in
  `GlobalSecondaryIndexUpdates`, its `ProvisionedThroughput` carrying both `ReadCapacityUnits` and
  `WriteCapacityUnits` as in the `PROVISIONED` fix (API_UpdateTable.html, `Update`: "modify the
  provisioned throughput settings of an existing global secondary index."). Or put the GSI under auto
  scaling. A GSI takes its table's capacity mode (API_ProvisionedThroughput.html: "You must use
  `ProvisionedThroughput` or `OnDemandThroughput` based on your table's capacity mode."), so an
  on-demand GSI has no provisioned capacity to raise: by section (j) and the rule order of (n), its
  `GSI_BACKPRESSURE` is `IndexWriteKeyRangeThroughputExceeded`, and its `OnDemandThroughput` maximum
  is the `ONDEMAND_MAX` lever, not this one. For `IndexWriteKeyRangeThroughputExceeded` (a hot GSI
  partition, in either capacity mode), raising the GSI's provisioned write capacity does not move the
  per-partition ceiling: redesign the low-cardinality GSI partition key by combining it with a
  high-cardinality value (`ACTIVE#customer123` instead of `ACTIVE`) or by sharding the base-table
  attribute that feeds it. On-demand ramp case: on an on-demand GSI whose own writes meet the onset
  condition of `SKILL.md` Step 4, rule 7, with throttles spread over many keys that stopped as the
  GSI scaled, the fix is instead the GSI form of the `ONDEMAND_RAMP` fix below: a pre-warm of the
  GSI's `WarmThroughput` (its `WriteUnitsPerSecond`), with the quota prerequisite of section (j). When one GSI key dominates, the key redesign stays the
  fix.
  For either reason, when the GSI's `Projection` `ProjectionType` is not `KEYS_ONLY`, project fewer
  attributes: an update to an attribute the GSI does not project writes nothing to it. A `KEYS_ONLY`
  GSI already projects only its keys. No Service Quotas increase fixes it; when the fix sets
  provisioned capacity or warm throughput, also state the quota prerequisite of section (j) that
  applies to it.
- **`ONDEMAND_MAX`:** raise `MaxWriteRequestUnits` or `MaxReadRequestUnits` in `OnDemandThroughput`
  on the table or GSI with `UpdateTable`, or set it to `-1` to remove the user-provided limit (the
  per-table account quota still applies). The maximum "must be lower than the default throughput
  quota that is available for any on-demand table, or individual global secondary index within that
  table" (on-demand-capacity-mode-max-throughput.html). The owner set it on purpose, so confirm first. Watch
  `OnDemandMaxReadRequestUnits` and `OnDemandMaxWriteRequestUnits`. On a global table the setting
  applies to every replica. It is not a Service Quota.
- **`ACCOUNT_LIMIT`:** request an increase of `L-CF0CBE56` (reads) or `L-AB614373` (writes) in the
  table's Region through Service Quotas, service code `dynamodb`, with a desired value above the
  projected peak of the table plus its GSIs. Check for a pending request first (Step 6) and request
  the same write limit in every replica Region of a global table. Increases typically take 24 to 48
  hours. The user or `service-quota-check` files it; this skill does not.
- **`ONDEMAND_RAMP`:** pre-warm before the next event with warm throughput, "up to the table or index
  quota limit" (warm-throughput.html), the per-table quota of section (j). For the table, the
  top-level `UpdateTable` `WarmThroughput` with `ReadUnitsPerSecond` and `WriteUnitsPerSecond`; for a
  GSI that outgrew its scaling (the onset condition of `SKILL.md` Step 4, rule 7), an `Update` for its `IndexName` in
  `GlobalSecondaryIndexUpdates` carrying `WarmThroughput` with the same two fields
  (API_UpdateTable.html). Warm throughput cannot be decreased once raised, and a proactive increase
  is billed. Or, for a table past double its peak of the last 30 minutes, spread the
  traffic growth over at least 30 minutes so it stays within double the previous peak. No Service
  Quotas increase fixes it; when the fix sets provisioned capacity or warm throughput, also state
  the quota prerequisite of section (j) that applies to it.
- **`INCONCLUSIVE`:** the escalation packet and the one check that would decide.
- **`NOT_A_THROTTLE`:** the real limit and its owner, from Step 4, rule 1.

## (p) Escalation packet fields

The escalation packet `SKILL.md` adds when a finding is High or Critical or the verdict is `INCONCLUSIVE`,
or when the user asks what to put in a support case: what AWS Support will ask for, pre-filled.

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
- Provisioned throughput exceeded (capacity and auto scaling options):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-provisioned-capacity-exceeded-mitigation.html
- Account limits exceeded (quota codes L-CF0CBE56 and L-AB614373):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-account-limit-exceeded-mitigation.html
- On-demand maximum throughput exceeded (`-1` removes the limit):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/throttling-ondemand-capacity-exceeded-mitigation.html
- GSI write throttling and back pressure:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/gsi-throttling.html
- CloudWatch throttling metrics (`ThrottledRequests` once per request):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TroubleshootingThrottling-cloudwatch.html
- DynamoDB metrics and dimensions:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/metrics-dimensions.html
- Partition key design (3,000 read units and 1,000 write units per partition):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html
- Write sharding (random and calculated suffixes):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-sharding.html
- Burst and adaptive capacity:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/burst-adaptive-capacity.html
- Quotas in Amazon DynamoDB (throughput quotas per capacity mode, the DynamoDB Streams write limit,
  global tables):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html
- DynamoDB endpoints and quotas (quota names and codes):
  https://docs.aws.amazon.com/general/latest/gr/ddb.html
- On-demand capacity mode (4,000 and 12,000, double the previous peak, 30 minutes, four switches):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode.html
- Maximum throughput for on-demand tables:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/on-demand-capacity-mode-max-throughput.html
- Switching capacity modes (table and GSI settings when switching to provisioned, maximum consumption
  across replicas of a global table):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-switching-capacity-modes.html
- Warm throughput: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput.html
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
- UpdateTable (`BillingMode`, initial provisioned values when switching from pay-per-request):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateTable.html
- ProvisionedThroughput (`ReadCapacityUnits` and `WriteCapacityUnits` both required):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_ProvisionedThroughput.html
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
- CloudWatch alarms and missing data:
  https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html
- Service Quotas ListRequestedServiceQuotaChangeHistoryByQuota:
  https://docs.aws.amazon.com/servicequotas/2019-06-24/apireference/API_ListRequestedServiceQuotaChangeHistoryByQuota.html
- Launch announcement for granular throttling exceptions (2025-08-15):
  https://aws.amazon.com/about-aws/whats-new/2025/08/amazon-dynamodb-more-granular-throttle-error-exceptions
- Enhanced throttling observability in Amazon DynamoDB (AWS Database Blog):
  https://aws.amazon.com/blogs/database/enhanced-throttling-observability-in-amazon-dynamodb
- AWS SDK for .NET announcement on the DynamoDB retry and exception change:
  https://github.com/aws/aws-sdk-net/issues/3996
