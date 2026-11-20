# Cost Optimization Opportunity Catalog

Check definitions for Step 4. Evaluate them in the order listed. Each check uses the
state that earlier recommendations would produce. For example, after §4.2 recommends
deleting a GSI, §4.4 and §4.13 exclude that GSI's capacity.

For every finding record: the table (and GSI or replica), Region, evidence (metric,
configuration field, or usage type), unit prices, formula, estimated monthly saving,
severity (SKILL.md), confidence (SKILL.md), and whether the guardrails in
[guardrails.md](guardrails.md) downgraded it.

Thresholds marked *(skill default)* are choices made by this skill rather than
published AWS guidance. State them in the finding so the user can adjust them.

---

## 1. Waste

### 4.1 Idle tables

- **Signal:** `ConsumedReadCapacityUnits` and `ConsumedWriteCapacityUnits` sum to zero
  on the table and every GSI for the whole window, and the table was created at least
  30 days ago. Missing datapoints count as zero under the rule in
  [data-collection.md](data-collection.md).
- **Saving:**
  - Provisioned table: the billed provisioned cost for the table and its GSIs, after
    the Region's free tier. Capacity inside the free allowance saves $0; report it
    as INFO, not as a saving.
  - On-demand table: no throughput saving. Report its billed storage cost only.
- **Recommendation:** confirm with the owner that the table is unused. Then either
  switch a provisioned table to on-demand, which stops throughput charges while it is
  idle, or back it up and delete it.
- **Guardrail:** deletion loses data. Always state that, and require owner confirmation.
- **Interaction:** an idle table is excluded from every later check.

### 4.2 Unused GSIs

- **Signal:** a GSI's `ConsumedReadCapacityUnits` sums to zero over a window of at
  least 30 days, while its table is not idle. `DescribeTable` does not give a GSI's
  creation date. If the GSI has no read datapoints at all, state that it may have been
  added during the window.
- **Saving:** the GSI's provisioned cost (or its consumed write cost if on-demand),
  plus its storage cost.
- **Recommendation:** confirm that no query uses the index, then delete it.
- **Guardrail:** jobs that run monthly or quarterly can be missed by a 30-day window.
  State the window, and mark the finding "needs review" if the window is under 90 days.

### 4.3 Overlapping and stale backups

- **Signal, overlapping:** the table is protected by more than one of these at once:
  PITR enabled, AWS Backup recovery points, and on-demand backups created outside AWS
  Backup.
- **Signal, stale:** on-demand backups not managed by AWS Backup that are older than
  90 days *(skill default)*.
- **Saving:**
  - Stale: the backups' `BackupSizeBytes` × backup storage price.
  - Overlapping: the cost of the mechanism the user could drop, shown for each option.
- **Recommendation:** keep the mechanism that meets the stated recovery point and
  retention requirements, and review the others.
- **Guardrail:** never recommend leaving a table with no backup mechanism. Always
  "needs review", because retention is a compliance decision.

---

## 2. Right-size

### 4.4 Capacity mode fit

Compare on-demand with provisioned plus auto scaling over at least 14 days of metrics.

- **Provisioned table:**
  - Compute `utilization` and the Region's break-even for reads and writes
    ([billing-model.md](billing-model.md)).
  - Compute `cost_prov` and `cost_od` for the window.
  - **On-demand fits** if utilization is below the break-even, or if the traffic shape
    is variable (see below).
  - **Saving:** `cost_prov − cost_od`, only when positive.
- **On-demand table:**
  - Compute `cost_prov_as`, the simulated provisioned cost with auto scaling.
  - **Provisioned fits** if `cost_prov_as < cost_od` and the traffic shape is steady.
  - **Saving:** `cost_od − cost_prov_as`.
- **Traffic shape**, from 1-minute data over the last 14 days. AWS guidance says
  on-demand fits traffic that drops to zero or below 30% of its peak within an hour.
  - For each hour, compare the lowest minute with the highest minute.
  - The hour is **variable** if the lowest minute is zero or below 30% of the highest.
  - The shape is variable if 50% or more of hours with traffic are variable
    *(skill default)*. Otherwise it is steady.
- **Cite** the AWS guidance that on-demand costs less below about 35% average
  provisioned utilization, and show the break-even computed from current prices next
  to it.
- **Guardrail:** switching to provisioned, or lowering provisioned capacity, reduces
  headroom, so apply the throttling and hot-partition checks. On-demand tables can
  absorb up to twice their previous peak. State that switching to provisioned removes
  this.
- **History:** fewer than 14 days of metrics is `SHORT_HISTORY`.

### 4.5 Auto scaling configuration

For each provisioned table and GSI, using `DescribeScalableTargets` and
`DescribeScalingPolicies`:

| Condition | Saving |
|-----------|--------|
| No scalable target for a read or write dimension | `cost_prov − cost_prov_as` for that dimension |
| `MinCapacity` above the highest hourly `(consumed_sum / 3600) / target` in the window | `(MinCapacity − that value) × price × hours`, for hours where the minimum set the capacity |
| `TargetValue` below 50% *(skill default)*; the console default is 70% | `cost_prov − cost_prov_as` recomputed at `target = 0.70` |
| A GSI with no scaling while its table has scaling | As for "no scalable target" |

- **Guardrail:** raising target utilization or lowering minimum capacity reduces
  headroom. Apply the throttling checks.
- **Interaction:** skip this check for a table that §4.4 recommends moving to on-demand.

### 4.6 On-demand maximum throughput

- **Signal:** an on-demand table or GSI has no `OnDemandThroughput` maximum set.
- **Severity:** INFO. No saving is claimed.
- **Recommendation:** consider setting a maximum read and write throughput as a cap on
  runaway spend. A maximum that is too low throttles requests (see
  `ReadMaxOnDemandThroughputThrottleEvents` and `WriteMaxOnDemandThroughputThrottleEvents`).

---

## 3. Storage

### 4.7 Table class

- **Signal:** compute `cost_std` and `cost_ia` with both price sets
  ([billing-model.md](billing-model.md)), using the throughput and storage after §4.1
  to §4.5.
- **Recommend Standard-IA** when `cost_ia < cost_std`. AWS guidance is that
  Standard-IA suits tables where storage is about 50% or more of the table's monthly
  cost.
- **Recommend Standard** for a Standard-IA table when `cost_std < cost_ia`.
- **Saving:** the difference.
- **Precondition:** if the table's provisioned capacity is covered by reserved
  capacity, Standard-IA loses that discount. Include the lost discount in `cost_ia`,
  or set `COMMITMENTS_UNKNOWN` and mark "needs review".
- **Guardrail:** table class does not change performance. A table class can change
  only twice in 30 days.

### 4.8 TTL on tables that keep growing

- **Signal:** TTL is disabled, the table is at least 10 GB *(skill default)*, and it has
  write activity on at least 90% of days in the window *(skill default)*.
- **Severity:** INFO and "needs review". Saving is not quantified, because when data
  may expire is the application's decision.
- **Recommendation:** if the application has a retention period, enable TTL so expired
  items are deleted without consuming write capacity.

### 4.9 GSI projection

- **Signal:** a GSI has `Projection.ProjectionType = ALL`.
- **Severity:** INFO. Report the GSI's storage cost for context. No saving is claimed,
  because the skill cannot see which attributes queries read.
- **Recommendation:** review whether `KEYS_ONLY` or `INCLUDE` would serve the queries.
  Changing a projection means recreating the index.

---

## 4. Features

### 4.10 Global Tables replicas serving few reads

- **Signal:** a replica's `ConsumedReadCapacityUnits` is under 1% *(skill default)* of
  reads across all replicas over the window.
- **Saving, shown as context:** the replica's replicated-write cost, storage, and
  read capacity.
- **Recommendation:** review whether the replica is still needed for DR or latency.
- **Guardrail:** **never** recommend removing a replica automatically. Always "needs
  review", with the DR and Region-failover impact stated. For a global table that uses
  multi-Region strong consistency, state that the replica count has constraints.

### 4.11 PITR on cold tables

- **Signal:** PITR is enabled and the table is cold, meaning writes occurred on at most
  2 days in the last 30 *(skill default)*.
- **Compare** monthly PITR cost (`storage_gb` × PITR price) with:
  - periodic on-demand backups at the frequency the user needs (default monthly), and
  - periodic export to S3 plus S3 storage for the retained exports.
- **Precondition:** export to S3 requires PITR at the time of export. An export-based
  plan therefore enables PITR only around each export. State this, and include the
  PITR cost for those days.
- **Saving:** the PITR cost minus the cheaper alternative's cost.
- **Guardrail:** always "needs review". Disabling PITR removes per-second recovery.
- **Do not** suggest a shorter PITR recovery period as a saving.

### 4.12 Contributor Insights and Kinesis streaming

- **Contributor Insights:** enabled on a table or GSI in accessed-and-throttled-keys
  mode.
  - Recommendation: if continuous monitoring is only for throttling, switch to
    throttled-keys mode, which bills only throttled requests. Otherwise disable it
    where it is no longer used.
  - Saving: quantify from CloudWatch Contributor Insights usage types in Cost Explorer
    when available. Otherwise not quantified.
- **Kinesis Data Streams for DynamoDB:** an `ACTIVE` destination.
  - Recommendation: confirm a consumer still uses the stream.
  - Saving: quantify from the change data capture usage type when present.
- **Severity:** LOW or by share. INFO if not quantified.

---

## 5. Commitments, last

### 4.13 Reserved capacity and Database Savings Plans

Run only after all other checks, on the throughput they leave.

- **Order:** switch mode, observe, then commit. If §4.4 or §4.5 recommends a change,
  recommend observing at least 14 days *(skill default)* after the change before
  committing, and size from the post-change baseline.
- **Reserved capacity eligibility:** provisioned, Standard-class, single-Region RCU and
  WCU only (see Known Quirks in SKILL.md).
- **Baseline:** per Region, the lowest hourly provisioned capacity across the window
  for eligible tables, after right-sizing. Committing to the lowest hour keeps the
  commitment fully used.
- **Reserved capacity saving:** `baseline × (on-demand-term price − effective reserved
  price) × 730` per month. Effective reserved price is the upfront fee spread over the
  term plus the hourly rate. If reserved prices are unavailable, report the baseline
  and mark the saving "not quantified" with `NO_PRICE`.
- **Database Savings Plans:** a 1-year commitment, up to 35% off eligible DynamoDB
  usage, including on-demand, which reserved capacity cannot cover.
  - If `GetSavingsPlansPurchaseRecommendation` (type `DATABASE_SP`) returns a
    recommendation, cite its hourly commitment and estimated saving.
  - If it returns none, say that AWS found no commitment worth making for this usage.
  - If the call fails, present it as an option to evaluate, with saving not quantified.
- **Choose one per workload:** the two cannot combine on the same workload. Recommend
  the larger quantified saving, and show the other for comparison. Never add them.
- **Existing coverage:** check first ([data-collection.md](data-collection.md)). If it
  is unknown, set `COMMITMENTS_UNKNOWN` and mark the finding "needs review".
