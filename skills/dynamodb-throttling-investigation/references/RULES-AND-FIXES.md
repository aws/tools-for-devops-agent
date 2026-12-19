# Reference: classification, fixes and review checks

`SKILL.md` carries the workflow and points here for the verdict token table (j), the Step 4 rules
(n), the Step 7 fixes (o) and the Step 8 review checks (q). Sections (a) to (i), (k), (l), (m) and
(p) are in `REFERENCE.md`.

## (j) Verdict tokens: signal, metric, mode, Service Quotas

Only `ACCOUNT_LIMIT` takes a DynamoDB throughput quota increase (codes in section (h) of
`REFERENCE.md`). For `INCONCLUSIVE`,
whether one applies is not known until the one check that would decide. `NOT_A_THROTTLE` takes no
DynamoDB throughput quota increase and names the real limit and its owner from rule 1 of section (n)
(another service's quota belongs to `service-quota-check`). Every other token takes none as
its fix.

**Quota prerequisite.** State it only when a change this skill writes out (a token's own fix, or a
requested change in part 3 of `SKILL.md`'s four-part answer) sets provisioned capacity or warm
throughput to a known value (the user's value, or one the reads give) that would pass, on its own or
in the account-level sum, a quota the lines below hold it to: the table-level quota (`L-CF0CBE56`
reads, `L-AB614373` writes) for the table or a GSI, and, for provisioned capacity, the account-level
provisioned quota (`L-34F6A552` reads, `L-34F8CCC8` writes) and (on a table with DynamoDB Streams
enabled) the DynamoDB Streams write limit (`L-923BEB7A`). Compare with the quota's applied value when a read gave it (the reads are in
section (l) of `REFERENCE.md` and `SKILL.md` Step 6), else its default. A default is never compared
with a quota a current setting it holds already passes: a table-level limit holds the current
setting of the table and of every GSI in its own direction (read or write), provisioned capacity and
warm throughput alike; the DynamoDB Streams write limit holds a provisioned table's write capacity; an
account-level limit holds the current provisioned capacity sum of a provisioned table and its GSIs in
its direction. A quota is the
most that can be provisioned (ServiceQuotas.html: "the maximum amount of read and write capacity
units that can be provisioned"; warm-throughput.html: "up to the table or index quota limit"), so
such a quota's applied value is above its default and not known: the answer states no prerequisite
for it, and when the change sets a value held to it above every known current setting that quota holds, it
adds one line, as a check before the change is applied and not as a quota increase, that the quota's
applied value was not read and the user confirms it allows the value (for an account-level limit,
the Region total check is that line). For the account-level scope, which counts the table plus all
its GSIs, add up the provisioned capacity values that are known, kept ones included: the prerequisite applies when that
sum passes the quota, even with a GSI's value unknown; when the sum does not pass and a value is
unknown, that comparison is not made. A quota the value, or that sum, would pass is raised first;
that raise is a prerequisite of that change, not a fix of the throttle. With no value, or whenever
no prerequisite applies, the answer says nothing about raising a quota
beyond what the verdict line says about a quota increase for its token (for every token but
`ACCOUNT_LIMIT` and `INCONCLUSIVE`, that none fixes it), what parts 2 and 4 of `SKILL.md`'s
four-part answer say and, for `ACCOUNT_LIMIT`, its own fix: the quota increase of section (o),
which is not a prerequisite. ServiceQuotas.html gives the rules per capacity mode,
and general/gr/ddb.html the names and codes:

- Provisioned mode (a provisioned table, or an on-demand table the change switches to `PROVISIONED`).
  The table-level quota (table-level read throughput limit `L-CF0CBE56`, table-level write throughput
  limit `L-AB614373`, 40,000 each by default) is "the maximum amount of read and
  write capacity units that can be provisioned for any table or any of its GSIs in the Region": each
  table and each GSI is compared with it on its own. Warm throughput is compared with it too:
  warm-throughput.html says "You can pre-warm your table up to the table or index quota limit for your
  account in that Region". The account-level provisioned quota (account-level read
  throughput limit `L-34F6A552`, account-level write throughput limit `L-34F8CCC8`, 80,000 each by
  default) applies to the table plus all its GSIs ("The total of any individual table and all its
  GSIs must also remain below the account-level read and write throughput quota"), and to "the total
  of all provisioned tables and their GSIs" in the Region. **Region total check.** This skill does not total the provisioned
  capacity of every table in the Region, so when the answer writes out a provisioned change with a
  value, it adds one line, whether or not the quota prerequisite applies, as a check before the change
  is applied and not as a quota increase: the user compares the Region's provisioned total, this
  change included, with `DescribeLimits` `AccountMaxReadCapacityUnits` or
  `AccountMaxWriteCapacityUnits`. A table with DynamoDB Streams enabled
  (`StreamSpecification` `StreamEnabled`, section (l) of `REFERENCE.md`) is also held to the write throughput limit for
  DynamoDB Streams, `L-923BEB7A`, 40,000 write capacity units per table by default.
- On-demand mode. The table-level quota is "the maximum read and write capacity units that are
  available for any table, or any individual GSI within that table" (ServiceQuotas.html), so a warm
  throughput value is compared with it for the table and for each GSI on its own, as
  warm-throughput.html's "up to the table or index quota limit" reads. Two AWS pages describe this
  quota as the table and all its GSIs combined (section (a) of `REFERENCE.md`); section (q) checks an
  expected peak against that reading too, as a review risk, and warm throughput values are not added
  up for the prerequisite. ServiceQuotas.html also says "No account-level read and write throughput
  quotas are applied to tables in on-demand mode."
- Global table: the replica-Region rule for the table-level write throughput limit is in section (g) of `REFERENCE.md`.

`ACCOUNT_LIMIT` (`AccountLimitExceeded`) is an on-demand token, so its quota is the table-level quota,
not the account-level provisioned quota.

| Token | Signal | Cause-specific metric | Mode | DynamoDB throughput quota increase? |
|---|---|---|---|---|
| `KEY_RANGE` | limit type `KeyRangeThroughputExceeded` on a table, or on reads from an index: a hot or rolling partition, unless the `ONDEMAND_RAMP` row holds | `ReadKeyRangeThroughputThrottleEvents`, `WriteKeyRangeThroughputThrottleEvents` | both | No. The per-partition ceiling is 3,000 read units and 1,000 write units per second |
| `PROVISIONED` | `ProvisionedThroughputExceeded` on a table, or on reads from an index | `ReadProvisionedThroughputThrottleEvents`, `WriteProvisionedThroughputThrottleEvents` | provisioned | No. The capacity setting of the table, or of the index for reads, or auto scaling lag |
| `GSI_BACKPRESSURE` | `IndexWriteProvisionedThroughputExceeded` or `IndexWriteKeyRangeThroughputExceeded` while the application writes to the base table | the GSI's own series of the matching metric | both | No. The GSI's write capacity for `IndexWriteProvisionedThroughputExceeded`, the GSI's partition key for `IndexWriteKeyRangeThroughputExceeded`, or, in the on-demand ramp case of section (o), that case's fix, or, in the two cases of rule 4 of section (n) with two readings, the both-readings fix of section (o) |
| `ONDEMAND_MAX` | `MaxOnDemandThroughputExceeded` | `ReadMaxOnDemandThroughputThrottleEvents`, `WriteMaxOnDemandThroughputThrottleEvents` | on-demand | No. The owner-set `MaxReadRequestUnits` or `MaxWriteRequestUnits` |
| `ACCOUNT_LIMIT` | `AccountLimitExceeded` | `ReadAccountLimitThrottleEvents`, `WriteAccountLimitThrottleEvents` | on-demand | Yes. Table-level quota: L-CF0CBE56 reads, L-AB614373 writes, default 40,000 each, adjustable |
| `ONDEMAND_RAMP` | `KeyRangeThroughputExceeded` on a table, or on reads from an index, when every condition of rule 7 of section (n) holds, its onset condition included; that rule states them in full | key-range events that stop once DynamoDB scales | on-demand | No. Pre-warm with warm throughput, or, for traffic that exceeds double a table's previous peak, space the traffic growth over at least 30 minutes |
| `INCONCLUSIVE` | no throttling reason and no cause-specific metric in the window | only `ThrottledRequests`, `ReadThrottleEvents`, `WriteThrottleEvents` | any | Not known until the one check that would decide. Escalation packet (`SKILL.md`, Escalation packet and the inconclusive path) |
| `NOT_A_THROTTLE` | not a table throughput throttle (rule 1 of section (n)) | none | any | No DynamoDB throughput quota increase. Name the real limit and its owner from rule 1 of section (n); another service's quota belongs to `service-quota-check` |

The eight cause-specific metrics, their dimensions and how to read their series are in section (m) of
`REFERENCE.md`.

## (n) Classification rules in detail

The Step 4 rules in full, in the order `SKILL.md` applies them. A reason from Step 1 decides; without one,
a nonzero cause-specific series from Step 3 decides with the same mapping.

1. **`NOT_A_THROTTLE`: not a table throughput throttle.** Neither table capacity nor a throughput
   quota fixes any of these; say so.
   - `ThrottlingException` "Rate of requests exceeds the allowed throughput." on a control-plane call,
     such as `DescribeTable` in a loop, is API rate limiting (control-plane calls made too rapidly), not
     a table ceiling. Owner: the calling code, named in this report. Fix the caller: cache the table
     description, call less often, back off.
   - `ItemCollectionSizeLimitExceededException` ("Collection size exceeded.") is the item collection
     size limit of tables with a local secondary index: the items sharing one partition key value, in
     the table and its LSIs, cannot exceed 10 GB. It does not apply to GSIs or to tables without an
     LSI. Fix the data model (delete, shrink or archive items in that collection, or serve the pattern
     from a GSI) and track sizes with `ReturnItemCollectionMetrics` set to `SIZE`. Owner:
     `dynamodb-data-health-inspection`, which also takes item size questions.
   - `LimitExceededException` ("Too many operations for a given subscriber.") is the control-plane
     concurrency limit (`L-1BB77E89`): at most 500 tables and indexes `CREATING`, `DELETING` or `UPDATING` at once.
     Name it in this report; a quota increase for it goes to `service-quota-check`.
   - For a DynamoDB call with no DynamoDB throttle events, also one from a Lambda function, connection
     timeouts go to `aws-db-connectivity-pathtrace`, and other timeouts and slow successful requests go
     to `dynamodb-latency`. A Lambda function's own throttle (Lambda throttling the function's
     invocations) goes to `serverless-operation-review`.
     Quota use or a quota increase for Lambda concurrency or any service other than DynamoDB, and other
     throttling from another service, go to `service-quota-check`.
   - An owning skill that is not installed is handled as the companion-skill note of `SKILL.md`
     When to Use says.
2. **`ACCOUNT_LIMIT`: any `AccountLimitExceeded` reason.** An on-demand table or GSI alone, or the
   table and its GSIs combined (the two scopes AWS documents, section (a) of `REFERENCE.md`), consumed more than the
   table-level quota of the Region.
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
   whose own writes meet the onset condition of rule 7, with throttles spread
   over many keys that stopped as the GSI scaled, the cause is writes that outgrew the GSI's
   scaling. Two cases of an on-demand GSI whose own writes meet that onset condition have two
   readings and stay `GSI_BACKPRESSURE`: its key spread cannot be read, whether or not throttling
   stopped (no key data for the window, as rule 7 lists it, or Contributor Insights on the GSI in
   throttled keys mode, which holds none of its most accessed keys: section (i) of `REFERENCE.md`),
   or its throttles are spread over many keys but throttling is still active at the window's end.
   Each needs a read or a pasted context, as in rule 7. Section (o) gives the fix for each cause and for these two cases. What `ThrottledRequests` counts, and why it
   hides this throttle: section (m) of `REFERENCE.md`; cite it in the finding.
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
   of `REFERENCE.md` gives the composition and the documented on-demand rates. Decide it only when all
   hold: on-demand mode; a key-range reason or metric on a table, or on reads from an index; the onset
   condition: per-second consumption at onset above its own `WarmThroughput` (on a new table,
   typically the launch rates in (e) of `REFERENCE.md`) or, for a table, traffic that exceeds double its previous
   peak within 30 minutes (on-demand-capacity-mode.html; (e) of `REFERENCE.md` quotes its sentences); throttles spread over many keys; and throttling that stopped as the table or
   index scaled. A dominant key makes it `KEY_RANGE`. Two cases also fail rule 7 when on-demand mode,
   a key-range reason or metric and the onset condition hold: the key spread cannot be read, whether
   or not throttling stopped (no key data for the window: Contributor Insights
   off, its rules created after the window, its report read denied, or its state not given), or the
   throttles are spread over many keys but throttling is still active at the window's end. In either
   case rule 7 does not hold and the verdict line carries `KEY_RANGE`, as the `KEY_RANGE` row of section
   (j) gives it when the `ONDEMAND_RAMP` row does not hold; its fix is the both-readings fix of section
   (o). This needs a read or a pasted context; a described symptom keeps the pattern's token
   (`SKILL.md`, Verdict discipline).
8. **`INCONCLUSIVE`: nothing above decides.** No reason, and none of the eight cause-specific series
   is nonzero with correct dimensions and an active operation, so only aggregates show throttling. Do
   not infer the class from `WriteThrottleEvents`, `ReadThrottleEvents` or `ThrottledRequests` alone.
   Name the likeliest class as a candidate with the check that decides it, and emit the escalation
   packet (when it goes in: `SKILL.md`, Escalation packet and the inconclusive path).

## (o) Fixes per token in detail

The Step 7 fixes in full: the exact setting, the resource and the value for each token, as recommendations
the user applies.

- **`KEY_RANGE`:** neither table capacity nor a Service Quotas increase moves the per-partition
  ceiling; recommend neither (a requested change is still written out in part 3 of `SKILL.md`'s
  four-part answer, as not the fix). Nor does a pre-warm: for one dominant partition key value, never
  offer a pre-warm or warm throughput as the fix, because a hot partition can throttle "even before you
  reach the table's warm throughput values" (warm-throughput-scenarios.html; section (e) of
  `REFERENCE.md` quotes the pages and says how the skill applies the key-range page's pre-warm
  remedy). Recommend: for one hot key, write sharding expands the key space. A random suffix
  appends a number from a fixed range to the partition key value, for example `1` to `200` after a
  date (bp-partition-key-sharding.html: `2014-07-09.1` through `2014-07-09.200`); writes spread across partitions, but reading one day
  means a `Query` for every suffix and merging the results. A calculated suffix derives the number
  from something the application can compute when it reads, for example a hash of `OrderId` modulo
  200, plus 1, so a single item stays reachable with `GetItem`. Hot reads: eventually consistent reads
  use half the read units. Rolling hot partition: rate-limit `Scan` reads below 3,000 read units per
  second per key range with parallel (segmented) scans, and rate-limit writes made in key order below
  1,000 write units per second per key range. Long term: a higher-cardinality partition key, which
  means migrating the data.
  Both-readings fix (the two cases that rule 7 of section (n) sends here, and the two GSI cases of
  rule 4 that the `GSI_BACKPRESSURE` line below sends here): do not give write sharding
  or a key redesign as the fix, and do not call the throttle a hot key. Name the two readings that fit
  and the check that decides between them, then give each reading's fix. In these cases the token's
  fix in this section is both readings' fixes, so a requested change that is one reading's fix is not
  a different fix in part 3 of `SKILL.md`'s four-part answer: write it out as the fix if that reading
  holds. The readings and the check for each case:
  - Key spread not read (when throttling is still active, the wide spread reading is the two readings
    of the next item): one dominant key (`KEY_RANGE`, with the hot-key fix above) or throttles
    spread over many keys (`ONDEMAND_RAMP`, with the `ONDEMAND_RAMP` fix). The check: the key spread,
    from Contributor Insights in throttled keys mode, read for the window as `SKILL.md` Step 5 reads
    it when its rules covered the window (a denied report read, or a state not given that turns out
    to be enabled during the window); otherwise enabled by the user before the next event, because
    rules created after the window cannot show it (section (i) of `REFERENCE.md`).
  - Throttling still active with throttles spread over many keys: an on-demand ramp still in
    progress, whose fix is the key-range page's "Pre-warm capacity" remedy for the table or index
    (its words under each heading: section (e) of `REFERENCE.md`), so check `WarmThroughput` and
    raise it with the `UpdateTable` change of the `ONDEMAND_RAMP` fix; or a rolling hot partition from
    key-ordered access (section (i) of `REFERENCE.md`), with the rolling hot partition fix above. The
    check: whether the throttled keys move through the key order, and whether throttling stops as the
    table or index scales.
- **`PROVISIONED`:** Recommend: raise `ReadCapacityUnits` or `WriteCapacityUnits` on the named table, or on the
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
  fixes it; state the quota prerequisite of section (j) only on its condition there, which
  needs a known value the change sets, and, for a provisioned change with a value, the Region total check of (j).
- **`GSI_BACKPRESSURE`:** base table capacity is not the lever (a requested base table change is
  still written out in part 3 of `SKILL.md`'s four-part answer, as not the fix). Recommend:
  for `IndexWriteProvisionedThroughputExceeded` (a provisioned GSI that lacks write capacity), raise the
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
  condition of rule 7 of section (n), with throttles spread over many keys that stopped as the
  GSI scaled, the fix is instead the GSI form of the `ONDEMAND_RAMP` fix below: a pre-warm of the
  GSI's `WarmThroughput` (its `WriteUnitsPerSecond`). When one GSI key dominates, the key redesign
  stays the fix. In the two cases of rule 4 of section (n) with two readings, give the both-readings
  fix of the `KEY_RANGE` line above, with the GSI's readings and check:
  - Key spread not read (when throttling is still active, the wide spread reading is the two readings
    of the next item): one dominant GSI key (the key redesign) or throttles spread over many keys
    (the GSI pre-warm). The check: the GSI's most accessed keys (section (i) of `REFERENCE.md`), read
    for the window as `SKILL.md` Step 5 reads them when rules in accessed and throttled keys mode
    covered the window (a denied report read, or a state not given that turns out to be enabled
    during the window); otherwise enabled by the user in accessed and throttled keys mode, or switched
    to it from throttled keys mode, before the next event, because rules created after the window
    cannot show it.
  - Throttling still active with throttles spread over many keys: a GSI ramp still in progress, whose
    fix is the key-range page's remedy under IndexWriteKeyRangeThroughputExceeded, "Pre-warm capacity:
    Check if your GSI is limited by its" warm throughput (section (e) of `REFERENCE.md`), so the GSI
    pre-warm of its `WarmThroughput` `WriteUnitsPerSecond`; or a rolling hot partition from
    key-ordered access on the GSI key (section (i) of `REFERENCE.md`), with the rolling hot partition
    fix of the `KEY_RANGE` line above. The check: whether the GSI's most accessed keys (section (i) of
    `REFERENCE.md`) move through the key order, and whether throttling stops as the GSI scales.
  For either reason, when the GSI's `Projection` `ProjectionType` is not `KEYS_ONLY`, project fewer
  attributes: an update to an attribute the GSI does not project writes nothing to it. A `KEYS_ONLY`
  GSI already projects only its keys. No Service Quotas increase fixes it; state the quota
  prerequisite of section (j) only on its condition there, which needs a known value the change sets, and, for
  a provisioned change with a value, the Region total check of (j).
- **`ONDEMAND_MAX`:** Recommend: raise `MaxWriteRequestUnits` or `MaxReadRequestUnits` in `OnDemandThroughput`
  on the table or GSI with `UpdateTable`, or set it to `-1` to remove the user-provided limit (the
  table-level quota still applies). The maximum "must be lower than the default throughput
  quota that is available for any on-demand table, or individual global secondary index within that
  table" (on-demand-capacity-mode-max-throughput.html). The owner set it on purpose, so confirm first. Watch
  `OnDemandMaxReadRequestUnits` and `OnDemandMaxWriteRequestUnits`. On a global table the setting
  applies to every replica. It is not a Service Quota.
- **`ACCOUNT_LIMIT`:** Recommend: request an increase of `L-CF0CBE56` (reads) or `L-AB614373` (writes) in the
  table's Region through Service Quotas, service code `dynamodb`, with a desired value above the
  projected peak of the table plus its GSIs. Check for a pending request first (Step 6) and request
  the same write limit in every replica Region of a global table. Increases typically take 24 to 48
  hours. The user or `service-quota-check` files it; this skill does not.
- **`ONDEMAND_RAMP`:** Recommend: pre-warm before the next event with warm throughput, "up to the table or index
  quota limit" (warm-throughput.html), the table-level quota of section (j). For the table, the
  top-level `UpdateTable` `WarmThroughput` with `ReadUnitsPerSecond` and `WriteUnitsPerSecond`; for a
  GSI that outgrew its scaling (the onset condition of rule 7 of section (n)), an `Update` for its `IndexName` in
  `GlobalSecondaryIndexUpdates` carrying `WarmThroughput` with the same two fields
  (API_UpdateTable.html). Warm throughput cannot be decreased once raised, and a proactive increase
  is billed. Or, for traffic that exceeds double a table's previous peak, space the
  traffic growth over at least 30 minutes (section (e) of `REFERENCE.md` quotes the recommendation). No Service Quotas increase fixes it; state the quota
  prerequisite of section (j) only on its condition there, which needs a known value the change sets.
- **`INCONCLUSIVE`:** Recommend: the escalation packet (when it goes in: `SKILL.md`, Escalation packet and the
  inconclusive path) and the one check that would decide, from the list at the end of section (p) of
  `REFERENCE.md`.
- **`NOT_A_THROTTLE`:** Recommend: the real limit and its owner, from rule 1 of section (n).

## (q) Review mode risk checks

The `SKILL.md` Step 8 checks, over the review window, for every table in the review. Tag each risk with
its ceiling's token:

- throttle events in the window, classified as in `SKILL.md` Step 4;
- provisioned: a GSI without auto scaling, `MaxCapacity` below the expected peak, or a `MinCapacity`
  that leaves the spike to auto scaling lag (`PROVISIONED`; `GSI_BACKPRESSURE` for a GSI's writes);
- on-demand: a maximum below the expected peak (`ONDEMAND_MAX`); `WarmThroughput` (on a new table,
  typically the launch rates in section (e) of `REFERENCE.md`) below the expected peak
  (`ONDEMAND_RAMP`; `GSI_BACKPRESSURE` for a GSI's writes);
  an expected peak of a table or any of its GSIs, or of the table plus all GSIs combined, above the
  table-level quota in any replica Region (AWS documents the quota scope both ways; check both)
  (`ACCOUNT_LIMIT`);
- either capacity mode: a low-cardinality GSI partition key (`GSI_BACKPRESSURE`; `KEY_RANGE` for the
  GSI's reads);
- visibility gaps (not a ceiling, so no token): Contributor Insights off (hot keys not
  determinable), and no throttle alarm in `cloudwatch:DescribeAlarms` (such an alarm should treat
  missing data as not breaching).

## Reference Links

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
- Warm throughput in different scenarios (uneven access patterns and hot partitions):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/warm-throughput-scenarios.html
- Checking warm throughput: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/check-warm-throughput.html
- Auto scaling: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/AutoScaling.html
- Local secondary indexes and the 10 GB item collection limit:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html
- Error handling (exception names and messages):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html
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
- CloudWatch alarms and missing data:
  https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html
