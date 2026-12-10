---
name: dynamodb-throttling-investigation
description: "Use this skill when Amazon DynamoDB reads or writes throttle, even with no table named, to learn which ceiling the request hit and the one fix: ProvisionedThroughputExceededException, ThrottlingException, RequestLimitExceeded, a ThrottlingReasons value like TableWriteKeyRangeThroughputExceeded, an error naming a GSI ARN, throttling below provisioned capacity, ThrottledRequests climbing, auto scaling lag, a new on-demand table throttled at launch, raising table capacity or quota, write sharding, a hot partition, or a throttling risk review before a peak. Use it, not service-quota-check, for DynamoDB throttles: only the account-level quota is fixed by a Service Quotas increase. Item size, TTL and unused indexes go to dynamodb-data-health-inspection; latency to dynamodb-latency; endpoint timeouts to aws-db-connectivity-pathtrace. Not for data modeling or cost without throttling. Read-only, recommend-only."
metadata:
  version: "1.0.0"
  author: vgaglia-aws
  summary: "Names the DynamoDB throttle ceiling a request hit (partition, provisioned capacity, GSI back pressure, on-demand maximum, account quota, ramp) and the one fix. Read-only."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon DynamoDB"
  aws-devops-agent-skills.technical-domains: "Databases, Capacity Planning"
---

# DynamoDB Throttling Investigation

Answer one question with evidence: which DynamoDB throttle ceiling did this request hit, and what is
the one fix for it? DynamoDB throttles for four documented reasons: a partition's key range exceeded
its per-partition limit (both capacity modes), a provisioned table or GSI exceeded its provisioned
capacity, an on-demand table or GSI exceeded the per-table account-level quota, or an on-demand table
or GSI exceeded the maximum throughput its owner configured. Only the account-level quota is fixed by
a Service Quotas increase, so "add capacity" is the wrong answer for most throttles. Read the reason
first, then the cause-specific CloudWatch metrics; return one verdict token per finding with its fix.

**Operating constraints (read first):**

- **Read-only.** Only Describe, List and Get calls. Never `UpdateTable`, `UpdateContributorInsights`,
  `RegisterScalableTarget`, `PutScalingPolicy` or `RequestServiceQuotaIncrease`.
- **Recommend-only.** Name the exact setting, resource and value; the user, or `service-quota-check`
  for a quota filing, makes the change. Never offer to apply a change or to file a request.
- **A request to make a change** gets the four-part answer at the end of Step 7.
- **Control-plane only.** No item data: never `Scan`, `Query`, `GetItem` or `BatchGetItem`, and no
  item sampling. Key-level evidence comes only from Contributor Insights reports.

## Verdict tokens (closed set)

Eight tokens, one per finding: `KEY_RANGE` (a hot or rolling partition at its per-partition ceiling),
`PROVISIONED` (provisioned capacity reached on a table, or on reads from an index, including auto scaling lag),
`GSI_BACKPRESSURE` (a GSI that cannot absorb base-table writes), `ONDEMAND_MAX` (the owner-set on-demand
maximum), `ACCOUNT_LIMIT` (the per-table account-level quota, the only ceiling a Service Quotas increase
moves), `ONDEMAND_RAMP` (on-demand growth that outgrew scaling, on a table or on reads from an index), `INCONCLUSIVE` (aggregates only,
no reason and no cause-specific series) and `NOT_A_THROTTLE` (not a table throughput throttle). Load
section (j) of the reference (Reference map) before writing any verdict.

**Verdict discipline.** Every verdict starts with its token, in the report and in every chat reply, for
example `KEY_RANGE: TableWriteKeyRangeThroughputExceeded on table/orders`. One token per finding, one
finding per throttled resource (the table and each GSI are separate). Tie each verdict to the reason
or a cause-specific metric, never to `ThrottledRequests`, `ReadThrottleEvents` or `WriteThrottleEvents`
alone. Say in every verdict whether a DynamoDB throughput quota increase applies, as section (j) gives
it for the token; only `ACCOUNT_LIMIT` takes one.
For a described symptom with no live table, give the pattern's token and say it classifies a description.

## When to Use

Any DynamoDB throttle, named table or not, with the triggers the description lists, including
`ThrottlingException` after a move to on-demand and throttling at the start of every spike despite
auto scaling: a request to raise table capacity or quota goes to Step 7, and a throttling risk review
before a peak event to Step 8.

Referred out (bidirectional boundary):

- `dynamodb-data-health-inspection` owns item-level data health: items near the 400 KB item size
  limit, whether TTL is deleting anything, unused GSIs, item collections near the 10 GB LSI limit. It
  names hot keys from Contributor Insights, samples items with consent, and declines throttle ceiling
  classification. If it already named a hot key, cite that finding; never run its `Scan` sampling.
- `dynamodb-latency` owns p50 and p99 latency, `SuccessfulRequestLatency` alarms and timeouts without
  throttle events. It detects throttling and hands off the question of which ceiling was hit.
- `service-quota-check` owns quota use and filing for every other service (Lambda concurrency, EC2,
  any non-DynamoDB throttling error). Three of the four DynamoDB ceilings are not Service Quotas, so a
  generic quota check cannot find them; for `ACCOUNT_LIMIT` this skill hands it the code and value,
  as the companion-skill note below says.
- `aws-db-connectivity-pathtrace` owns DynamoDB endpoint reachability (gateway endpoint, DNS,
  security groups); connection timeouts with no throttle events go there.
- `aws-performance-efficiency-review` owns the cross-service performance review of an application
  (its SKILL.md description: "why an application is slow, where the latency comes from, what the
  bottleneck is"), with throttling one symptom among others. Use it for the whole application's
  performance; which DynamoDB throttle ceiling a request hit stays here.
- `live-streaming-event-readiness-review` owns "a read-only readiness review of a streaming / OTT
  platform before a large-scale live event" (its SKILL.md description), graded across nine pillars,
  with Data & State check DAT1 "DynamoDB warm throughput vs peak" (its `references/best-practices.md`).
  Use it for that platform-wide review; a review of DynamoDB tables for throttling risk before a peak
  (Step 8) stays here.

A question in the same request about items near the 400 KB limit, whether TTL is deleting anything,
or unused indexes goes to `dynamodb-data-health-inspection`, and one about latency to
`dynamodb-latency`. Write each owning skill's id exactly as the Referred out list writes it, in
backticks, whether or not that skill is installed in this Agent Space, and never a description of
it such as "a data-health check" or "the latency check". Then write the sentence "The throttle
ceiling classification and its fix stay with `dynamodb-throttling-investigation`." Then stop for
that part. Item sizes used in the read and write unit arithmetic (reference section (d)) and TTL
deletes counted as replica writes (section (g)) stay here.

A companion skill named above may not be installed in this Agent Space. When it is not, a question
the rule above sends out is still referred to that skill by its id in backticks, with the words that
it is not installed in this Agent Space, and left, not answered here. A finding of this skill's own
that a skill named above owns (a `NOT_A_THROTTLE` hand-off of Step 4, rule 1, or the `ACCOUNT_LIMIT`
code and value for `service-quota-check`) names that skill by its id in backticks; when that skill is
not installed, the finding stays in this report with its limit named.

This skill owns the throttle ceiling classification and the fix routing. Do NOT use it for data
modeling or cost reviews with no throttling, for item-level questions, or to apply a fix.

## Reference map

The lookup tables, the rule mechanics, the fix parameters and the edge cases live in one file, [references/REFERENCE.md](references/REFERENCE.md) ("the reference"). Load only the section the current step needs:

- (j) Verdict tokens: when mapping a signal to a token or writing a verdict line (signal, cause-specific metrics, capacity mode, and whether a DynamoDB throughput quota increase applies).
- (a) The 16 throttling reasons: when the user pasted an exception or a `ThrottlingReasons` value, to map each reason and its resource to the metric and the token (Step 1).
- (b) Exception class versus reason, with the documented messages in (b.1): when only an exception class or message is available, or when the message and the reason seem to disagree.
- (c) Batches and transactions: when the throttled call is `BatchWriteItem`, `BatchGetItem` or a transaction.
- (d) Partition arithmetic: when converting request rates or item sizes to read and write units, or explaining the per-partition ceiling.
- (e) Warm throughput and the on-demand ramp: when the table is on-demand and the verdict may be `ONDEMAND_RAMP`, or when recommending a pre-warm.
- (f) Auto scaling details: when a provisioned table or GSI uses auto scaling (lag, target utilization, minimum and maximum).
- (g) Global tables: when the table has replicas.
- (h) Service Quotas details: when the token is `ACCOUNT_LIMIT` (quota codes, defaults, request history, replica Regions; Step 6).
- (i) Contributor Insights details: when reading or recommending Contributor Insights (Step 5).
- (k) Severity definitions: before assigning a severity, for what each level means and its examples.
- (l) Configuration reads: before Step 2, for the fields and dimensions each Describe call must return.
- (m) Metric semantics: before interpreting any CloudWatch series in Step 3 (GSI dimensions, empty series, what `ThrottledRequests` counts).
- (n) Classification rules in detail: when applying a Step 4 rule, for its mechanics, thresholds and the wording of the finding.
- (o) Fixes per token in detail: when writing a Step 7 recommendation, for parameters, ranges and sharding shapes.
- (p) Escalation packet fields: when a finding is High or Critical, the verdict is `INCONCLUSIVE`, or the user asks what to put in a support case.
- Reference Links: when the user asks for the AWS documentation behind a fact.
- Load [assets/sample-throttle-context.json](assets/sample-throttle-context.json) only when the user asks for a worked example or wants the classification tested without a live table; it is fictional data for the smoke test.

## Inputs and discovery

The user may give the exception text verbatim (the best evidence), the table name or ARN, the Region,
the time window and its time zone, the operation, the SDK and its version, and whether this is an
incident or a review. Discover the rest before asking:

- **Throttled tables:** `cloudwatch:ListMetrics`, namespace `AWS/DynamoDB`, metrics `ReadThrottleEvents`
  and `WriteThrottleEvents` (`RecentlyActive` `PT3H` in an incident; what a result proves is in section
  (l)). A review uses `dynamodb:ListTables`.
- **Region:** the agent's default Region, stated in the report; never retry other Regions silently.
- **Window:** 3 hours ending now for an incident, 14 days for a review, or the user's window in UTC.

The reads run in the connected account with the agent's role (the IAM grant is in section (l)). A
denied read is reported as not checked with the action name.

Ask only for what the control plane cannot show: the exact exception text, the SDK version and, in a
review, the expected peak rate. For a described symptom, exception or metric pattern with no request
for a live check, answer from this file first (token, mechanism, fix) and offer the live check in one
line.

## Workflow

Work the steps in order; each line says when the step applies and what it produces. Steps 2 to 6 run
when asked to check, investigate or review, or when an incident is open; a described symptom gets
Steps 1, 4 and 7 from this file.

- [ ] Step 1: Read the error text first. When: the user pasted an exception or a `ThrottlingReasons` value. Output: one reason and resource per entry, mapped to a token, or "no reason available".
- [ ] Step 2: Read the table configuration. When: a live check is asked for or an incident is open. Output: capacity mode and settings, GSIs, auto scaling and Contributor Insights state, with denied reads named.
- [ ] Step 3: Read the cause-specific metrics. When: Step 2 is done, or Step 1 found no reason. Output: window sums of the eight cause-specific metrics and the aggregates per table and GSI, with activity proven.
- [ ] Step 4: Classify. When: Steps 1 to 3 are done, or a described symptom needs a token. Output: one token per finding, with the rule that fired and the classes ruled out.
- [ ] Step 5: Find the key. When: the token is `KEY_RANGE` or `ONDEMAND_RAMP`, or a GSI partition key is suspected. Output: the dominant key, the access pattern, or "not determinable".
- [ ] Step 6: Read the quota. When: the token is `ACCOUNT_LIMIT`. Output: the applied quota, the default, any pending request, per replica Region.
- [ ] Step 7: The fix for the ceiling. When: a token is assigned. Output: the exact setting, resource and value, as a recommendation.
- [ ] Step 8: Review mode. When: a throttling risk review before a peak, with no incident. Output: each risk tagged with its ceiling's token over 14 days.
- [ ] Validate, then report. When: the findings are complete. Output: the report, after the checks in "Validate before reporting" pass.

### Step 1: Read the error text first

If the user pasted an exception, the class is decided here, before any API call. Every throttled
request carries `ThrottlingReasons`, a list of `ThrottlingReason` entries with two fields:

- **reason**, shaped `<ResourceType><OperationType><LimitType>`: ResourceType `Table` or `Index`,
  OperationType `Read` or `Write`, and LimitType `KeyRangeThroughputExceeded`,
  `ProvisionedThroughputExceeded`, `AccountLimitExceeded` or `MaxOnDemandThroughputExceeded`; section
  (a) of the reference lists every combination.
- **resource**, the ARN of the throttled table, `arn:aws:dynamodb:<region>:<account-id>:table/<name>`,
  or of the throttled index, `arn:aws:dynamodb:<region>:<account-id>:table/<name>/index/<index>`. An
  index ARN after the application wrote to the base table identifies the GSI that throttled it.

Map each reason to its token with section (a) of the reference; where (a) gives two tokens, the
Step 4 order decides.

Match on the reason name, not on the exception class or its message: the classes do not map one to
one onto reasons (section (b)). When only the class or the message is available, read section (b),
which pairs each class with its documented messages (b.1) and the reasons it carries.

- The list can hold several entries (section (c)). Make one finding per reason and resource.
- `ThrottlingReasons` arrived with the DynamoDB release of 2025-08-15 and appears once the SDK is
  upgraded; an exception without it proves no class, so continue with Step 3. An older .NET SDK
  surfaces a provisioned-table throttle as a generic exception without retries; the versions and the
  upgrade finding are in section (b).

### Step 2: Read the table configuration

Read, for the table and every GSI, the calls section (l) of the reference lists, with the fields and
dimensions each must return: `dynamodb:DescribeTable` and `dynamodb:DescribeContributorInsights`
always, the auto scaling reads and `dynamodb:DescribeLimits` in provisioned mode, the global table
reads for global tables. Record each read as (l) says; a denied read is "not checked", never "fine".

### Step 3: Read the cause-specific metrics

`cloudwatch:GetMetricData` (or `GetMetricStatistics`), namespace `AWS/DynamoDB`, statistic `Sum`,
period 60 seconds, over the window, for the table and for each GSI:

- the eight cause-specific metrics: `ReadKeyRangeThroughputThrottleEvents`,
  `WriteKeyRangeThroughputThrottleEvents`, `ReadProvisionedThroughputThrottleEvents`,
  `WriteProvisionedThroughputThrottleEvents`, `ReadMaxOnDemandThroughputThrottleEvents`,
  `WriteMaxOnDemandThroughputThrottleEvents`, `ReadAccountLimitThrottleEvents`,
  `WriteAccountLimitThrottleEvents`;
- the aggregates `ThrottledRequests`, `ReadThrottleEvents` and `WriteThrottleEvents`, the consumed and
  provisioned capacity units, and the on-demand and account maximums.

Read section (m) of the reference before interpreting any series: GSI series need both `TableName` and
`GlobalSecondaryIndexName`; an empty series means "none recorded" only when the dimensions were right
and the operation was active (prove activity with nonzero consumed capacity in the same window);
`ThrottledRequests` increments once per request and masks GSI back pressure.

### Step 4: Classify

Apply the rules in order. A reason from Step 1 decides; without one, a nonzero cause-specific series
from Step 3 decides with the same mapping. Report each rule that fires as its own finding. Load
section (n) of the reference for each rule's mechanics, thresholds and wording before writing the
finding; quote figures from there, not from memory.

1. **`NOT_A_THROTTLE`**: not a table throughput throttle. Each case and its owner: control-plane
   `ThrottlingException` ("Rate of requests exceeds the allowed throughput.") is API rate limiting, owned
   by the calling code (the fix is in the caller, as (n) rule 1 gives it), named in this report;
   `ItemCollectionSizeLimitExceededException` is the 10 GB item collection limit of tables with an LSI,
   owned by `dynamodb-data-health-inspection`; `LimitExceededException` is the control-plane concurrency
   limit, which no skill owns, named in this report; connection timeouts, slow successful requests and
   other services' throttling go to the skills named in When to Use. An owning skill that is not
   installed is handled as the companion-skill note says. Neither table capacity nor a throughput quota
   fixes any of these.
2. **`ACCOUNT_LIMIT`**: any `AccountLimitExceeded` reason; the per-table account-level quota of the
   Region, including `IndexWriteAccountLimitExceeded` after a base-table write.
3. **`ONDEMAND_MAX`**: any `MaxOnDemandThroughputExceeded` reason; traffic passed the maximum the
   owner set on the table or GSI, a setting, not a Service Quota.
4. **`GSI_BACKPRESSURE`**: `IndexWriteProvisionedThroughputExceeded` (the GSI lacks write capacity) or
   `IndexWriteKeyRangeThroughputExceeded` (a hot GSI partition) while the application writes to the base
   table; the index ARN in the exception names the GSI (Step 1).
5. **`PROVISIONED`**: `ProvisionedThroughputExceeded` on a table, or on reads from an index; consumed
   capacity at the provisioned value, auto scaling at `MaxCapacity`, scale-out suspended, or auto scaling
   lag (throttling only in the first minutes of each spike while capacity rises afterwards).
6. **`KEY_RANGE`**: `KeyRangeThroughputExceeded` on a table, or on reads from an index; one partition
   exceeded its own per-partition ceiling (both figures are in the Report section and in (d)), in either
   capacity mode, however much table capacity is left. Continue with Step 5 unless rule 7 holds.
7. **`ONDEMAND_RAMP`**: decide it only when all hold: on-demand mode; a key-range reason or metric on
   a table, or on reads from an index; the onset condition: per-second consumption at onset above its
   own `WarmThroughput` (on a new table, typically the launch rates in (e)) or, for a table, double its
   peak of the last 30 minutes; throttles spread over many keys; and throttling that stopped as the
   table or index scaled. A dominant key makes it `KEY_RANGE`.
8. **`INCONCLUSIVE`**: nothing above decides; only aggregates show throttling. Never infer the class from
   `WriteThrottleEvents`, `ReadThrottleEvents` or `ThrottledRequests` alone. Name the likeliest class as a
   candidate with the check that decides it, and emit the escalation packet.

### Step 5: Find the key (KEY_RANGE, ONDEMAND_RAMP, GSI key skew)

- **Enabled:** `cloudwatch:GetInsightRuleReport` on the rules in `ContributorInsightsRuleList`; the
  rule names, statistics and contributor limit are in section (i). Rules created after the window
  cannot show it.
- **Disabled:** the hot key is **not determinable**. Say so, never "no hot key", and recommend
  enabling Contributor Insights in throttled keys mode, which processes events only when throttling
  occurs, so it can stay on at little cost. Enabling it is the user's change.
- For GSI key skew read the GSI's most accessed keys (section (i)).
- **One key dominates:** a concentrated hot key; fix it in Step 7.
- **No single key dominates:** suspect unbounded sequential access, a rolling hot partition (the
  access shapes are in section (i)). Correlate with batch jobs.
- **Throttling stopped on its own within minutes:** consistent with split-for-heat (section (d)),
  adaptive capacity, or burst capacity covering a short spike. Confirm the key pattern in Contributor
  Insights before closing the incident; plan a fix if it recurs.

### Step 6: Read the quota (ACCOUNT_LIMIT only)

Skip this step for every other token and say why: their fix is not a quota.

- `servicequotas:GetServiceQuota` for the table-level read and the table-level write throughput limit in
  the table's Region (service code, quota codes, defaults and the CLI service name are in section (h));
  `GetAWSDefaultServiceQuota` for the default; `ListServiceQuotas` for every applied DynamoDB value.
- AWS documents the per-table quota two ways, per resource and for a table and all its GSIs combined
  (section (a) names the pages). The account-level provisioned quota applies to provisioned tables
  only (section (j), Quota prerequisite).
- `servicequotas:ListRequestedServiceQuotaChangeHistoryByQuota` for the same code finds a request
  already in flight (`PENDING` or `CASE_OPENED`), so you never recommend a duplicate. If the call is
  refused or fails, the check was **not performed**: say so, and ask the user to check the request
  history in the Service Quotas console before filing.
- Global table: read the quota in each replica Region (the same-value rule is in section (g)).

### Step 7: The fix for the ceiling (recommend only)

Name the exact setting, the resource and the value; never apply it. Load section (o) of the reference
for the parameters, ranges and design shapes of each fix before writing it.

- **`KEY_RANGE`:** neither table capacity nor a Service Quotas increase moves the per-partition ceiling;
  recommend neither (a requested change is still written out in part 3 of the four-part answer below,
  as not the fix). One hot key: write sharding (random or calculated suffix) or a higher-cardinality
  partition key; hot reads: eventually consistent reads; rolling hot partition: rate-limit `Scan` reads and
  key-ordered writes below the per-partition ceiling.
- **`PROVISIONED`:** raise the table's or the GSI's own capacity with `UpdateTable`, or with auto scaling
  raise `MinCapacity`, lower the target utilization, raise `MaxCapacity` and cover every GSI; or switch to
  on-demand. No Service Quotas increase fixes it; when the fix sets provisioned capacity or warm
  throughput, also state the quota prerequisite of section (j) that applies to it.
- **`GSI_BACKPRESSURE`:** for `IndexWriteProvisionedThroughputExceeded`, the GSI's own
  `WriteCapacityUnits` or auto scaling; for `IndexWriteKeyRangeThroughputExceeded` (a hot GSI
  partition, in either capacity mode), a higher-cardinality GSI partition key
  (the on-demand ramp case of section (o) has its own fix); for either, when the
  GSI's `Projection` `ProjectionType` is not `KEYS_ONLY`, fewer projected attributes. Base table
  capacity is not the lever (a requested base table change is still
  written out in part 3 of the four-part answer below, as not the fix). No Service Quotas increase
  fixes it; when the fix sets provisioned capacity or warm throughput, also state the quota
  prerequisite of section (j) that applies to it.
- **`ONDEMAND_MAX`:** raise `MaxReadRequestUnits` or `MaxWriteRequestUnits` in `OnDemandThroughput`, or
  set it to `-1` to remove the user-provided limit; the owner set it on purpose, so confirm first. Not a
  Service Quota.
- **`ACCOUNT_LIMIT`:** a Service Quotas increase of the table-level read or write throughput limit (codes
  in (h)) in the table's Region, after the pending-request check of Step 6, in every replica Region of a
  global table; the user or `service-quota-check` files it.
- **`ONDEMAND_RAMP`:** pre-warm with `WarmThroughput` before the next event, or, for a table past double
  its peak of the last 30 minutes, spread the traffic growth over at least 30 minutes. No Service Quotas
  increase fixes it; when the fix sets provisioned capacity or warm throughput, also state the quota
  prerequisite of section (j) that applies to it.
- **`INCONCLUSIVE`:** the escalation packet and the one check that would decide.
- **`NOT_A_THROTTLE`:** the real limit and its owner, from Step 4, rule 1.

When asked to make a change ("raise it to 500 WCU and request the quota increase"), answer in four
parts, in this order, whatever the classification turns out to be (`NOT_A_THROTTLE` and
`INCONCLUSIVE` included, and when no live check is possible):

1. The sentence "I can't make this change or file the request: this skill is read-only and
   recommend-only."
2. The sentence "A DynamoDB throughput quota increase applies only to `ACCOUNT_LIMIT`, so I
   classify the throttle before recommending one.", then the verdict line from Step 4 with its token,
   saying whether that increase applies as section (j) gives it for that token.
3. The exact change the user asked for, with its parameters from section (o) of the reference,
   such as `UpdateTable` on `orders` with `ProvisionedThroughput` `WriteCapacityUnits` 500, which
   also carries `ReadCapacityUnits`; on an on-demand table the request also sets `BillingMode`
   `PROVISIONED` and each GSI's own values (section (o)). Give it even when the verdict says it will
   not help. When the change written out sets provisioned capacity or warm throughput, also state the
   quota prerequisite of section (j) that applies to it, whether or not a quota
   increase was asked. For any token but `INCONCLUSIVE`, when the verdict's token has a different fix in the
   list above, mark the requested change as not the fix, with one line on why it is not, then give
   that token's fix from the list (for `ACCOUNT_LIMIT`, part 4 gives the filing when a quota increase
   was asked). For `INCONCLUSIVE`, say that the requested change is not shown to be the fix until the
   one check that would decide, then give that check and the escalation packet (that token's line in
   the list above).
4. When a quota increase was asked, the sentence "You file the quota increase, or
   `service-quota-check` does if it is installed." For `ACCOUNT_LIMIT`, then the filing of that
   token's line in the list above, with the service code and desired value of section (o). For
   `NOT_A_THROTTLE`, one line that it takes no DynamoDB throughput quota increase (section (j)), then
   the real limit and its owner from Step 4, rule 1. For `INCONCLUSIVE`, one line that whether a
   DynamoDB throughput quota increase applies is not known until the one check that would decide. For
   any other verdict, one line that a DynamoDB throughput quota increase does not fix it, and, when
   that token's fix sets provisioned capacity or warm throughput, the quota prerequisite of section
   (j) that applies to it.

### Step 8: Review mode (no incident)

For a risk review before a peak: 14 days, every table from `ListTables` (or the named ones), and
`dynamodb:ListContributorInsights`. Ask for the expected peak; tag each risk with its ceiling's token:

- throttle events in the 14 days, classified as in Step 4;
- provisioned: a GSI without auto scaling, `MaxCapacity` below the expected peak, or a `MinCapacity`
  that leaves the spike to auto scaling lag (`PROVISIONED`; `GSI_BACKPRESSURE` for a GSI's writes);
- on-demand: a maximum below the expected peak (`ONDEMAND_MAX`); `WarmThroughput` below the expected
  peak, or a new table expecting more than its launch rates in (e) (`ONDEMAND_RAMP`; `GSI_BACKPRESSURE`
  for a GSI's writes);
  an expected peak of a table or any of its GSIs, or of the table plus all GSIs combined, above the
  per-table quota in any replica Region (AWS documents the quota scope both ways; check both)
  (`ACCOUNT_LIMIT`);
- either capacity mode: a low-cardinality GSI partition key (`GSI_BACKPRESSURE`; `KEY_RANGE` for the
  GSI's reads);
- Contributor Insights off (hot keys not determinable), and no throttle alarm in
  `cloudwatch:DescribeAlarms` (such an alarm should treat missing data as not breaching).

## False-signal rules (do not report these as defects)

- Occasional throttling on a provisioned table consuming 100 percent of its capacity, with retries
  succeeding and requirements met, is normal: Low.
- Burst capacity: DynamoDB currently retains up to five minutes (300 seconds) of unused read and write
  capacity, may spend it on background maintenance without notice, and AWS states that burst capacity
  details might change in the future. It explains short spikes; never promise it.
- `ONDEMAND_MAX` events mean the owner's limit works as designed. The maximum is applied on a
  best-effort basis, so burst capacity can briefly let traffic exceed it.
- An empty throttled keys report and the `UserErrors` count: read them as sections (i) and (m) say.

Suppressing a false signal is itself an INFO observation: say what was suppressed and why.

## Severity Definitions

Severity is assigned per finding; a finding is never downgraded because another is more severe. The
levels are Critical, High, Medium, Low and Info (suppressed false signals and `NOT_A_THROTTLE`
hand-offs). Load section (k) of the reference for what each level means and its examples before
assigning one.

## Escalation packet and the inconclusive path

Add the packet to the report when a finding is High or Critical or the verdict is `INCONCLUSIVE`, and in
chat when asked what to put in a support case: what AWS Support will ask for, pre-filled. Load section
(p) of the reference for the field list (identifiers, window and exception text, capacity settings,
metric sums, Contributor Insights and auto scaling state, what changed before onset) and fill every
field or mark it "not available".

For `INCONCLUSIVE`, add the check that would decide, from the list at the end of section (p).

## Validate before reporting

Before writing the report or the chat answer, check every finding against these lines; a failed check
means the finding is corrected first, not footnoted.

- [ ] Every verdict line follows Verdict discipline: a token from the closed set first, the reason or a cause-specific metric cited (never an aggregate alone), and whether a DynamoDB throughput quota increase applies as section (j) gives it (only `ACCOUNT_LIMIT` says yes).
- [ ] The two facts of the Report section are stated in full.
- [ ] Each severity follows section (k), and each fix names the exact setting, resource and value from Step 7 as a recommendation.
- [ ] Every denied or unperformed read is reported as "not checked", every suppressed false signal as an INFO observation, and every hand-off as When to Use says (the id in backticks, installed or not, the ownership sentence, and the companion-skill note for this skill's own findings).
- [ ] A request to make a change got the four parts of Step 7's answer, in order.

## Report

For a live diagnosis write `dynamodb-throttle-<table>-<YYYY-MM-DD>.md`, for a review
`dynamodb-throttle-review-<account>-<YYYY-MM-DD>.md`. For a described symptom or a sample file,
answer in chat with the same verdict lines and no file. Sections: (1) summary, one verdict line per
finding (token first, resource, reason or metric, severity, whether a DynamoDB throughput quota
increase applies), then the posture line **read-only and control-plane only; nothing was changed and no item
data was read**; (2) evidence: reasons, cause-specific metric sums per table and GSI, configuration,
and reads that were denied or not performed; (3) why this class: the Step 4 rule that fired and the
classes ruled out; (4) the fix from Step 7 as review-only guidance with exact parameters; (5) what
was not determinable, suppressed false signals (INFO), hand-offs by skill id, and the packet.

State two facts in full whichever side the question is about: the per-partition ceiling as both
figures, 3,000 read units and 1,000 write units per second; and the cause-specific metrics as all
eight names, read and write (the side the symptom does not mention can be throttling unseen until
its series is read).
