# DynamoDB Inventory and Cost Signal Collection

Exact read-only calls for Steps 2 and 3. Load this when collecting spend, inventory,
metrics, and prices. Every call is `Describe*`, `Get*`, or `List*`.

## Keep the review's own cost bounded

- Cost Explorer charges per request. Make **one** `GetCostAndUsage` call for spend
  attribution, plus at most one more for commitments. Do not call it per table.
- Batch CloudWatch metrics with `GetMetricData`, up to 500 metric queries per call.
- When "all tables" covers more than 50 tables, rank tables by attributed spend and
  analyze the top 50 in detail. List the rest in the report as not analyzed in detail.

## Step 2: Attribute spend

```
ce.GetCostAndUsage
  TimePeriod   = analysis window
  Granularity  = DAILY
  Metrics      = UnblendedCost, UsageQuantity
  Filter       = SERVICE = "Amazon DynamoDB"
  GroupBy      = USAGE_TYPE
```

Classify each returned usage type by the substrings below. Most usage types carry a
Region prefix (for example `USE2-` or `EU-`), but in `us-east-1` the throughput and
storage types have none (`TimedStorage-ByteHrs`), while backup and PITR types do
(`USE1-TimedPITRStorage-ByteHrs`). Always use the strings Cost Explorer returns, and
match on substrings, never on the prefix. Put anything that matches nothing into
**other**, and never drop it.

| Category | Typical substrings |
|----------|--------------------|
| Provisioned read/write | `ReadCapacityUnit-Hrs`, `WriteCapacityUnit-Hrs` |
| On-demand read/write | `ReadRequestUnits`, `WriteRequestUnits` |
| Storage | `TimedStorage-ByteHrs` |
| PITR and backup | `TimedPITRStorage`, `TimedBackupStorage`, `Restore`, `Export` |
| Replicated writes | `Repl` |
| Streams | `Streams` |
| Standard-IA | an `IA-` marker inside the usage type; classify by the rest of the string |

If Cost Explorer is denied, continue with metrics and prices, and mark spend
attribution `NO_COST_EXPLORER`.

### Per-table attribution

Cost Explorer does not split DynamoDB spend by table unless the account uses cost
allocation tags. Compute each table's cost from its metrics and prices with the
formulas in [billing-model.md](billing-model.md), then reconcile:

    gap = |Σ computed table cost − Cost Explorer DynamoDB total| / Cost Explorer total

Report the gap. It sets the confidence level (see SKILL.md). If the user names a cost
allocation tag that identifies tables, group the same Cost Explorer call by that tag
instead of computing.

## Step 3: Inventory

Per Region that has DynamoDB usage:

```
dynamodb.ListTables
dynamodb.DescribeTable                      # BillingModeSummary, ProvisionedThroughput,
                                            # TableClassSummary, TableSizeBytes, ItemCount,
                                            # GlobalSecondaryIndexes (IndexSizeBytes,
                                            # Projection, ProvisionedThroughput),
                                            # LocalSecondaryIndexes, Replicas,
                                            # OnDemandThroughput, StreamSpecification,
                                            # CreationDateTime
dynamodb.DescribeContinuousBackups          # PITR status and RecoveryPeriodInDays
dynamodb.ListBackups (TableName, BackupType=ALL)   # on-demand and AWS Backup backups,
                                                   # BackupCreationDateTime, BackupSizeBytes
dynamodb.DescribeTimeToLive                 # TTL status
dynamodb.DescribeContributorInsights        # per table and per GSI: status and mode
dynamodb.DescribeKinesisStreamingDestination
dynamodb.ListTagsOfResource                 # grouping only, never evidence
application-autoscaling.DescribeScalableTargets  (ServiceNamespace=dynamodb,
    ResourceIds=["table/<name>", "table/<name>/index/<gsi>" for each GSI])
application-autoscaling.DescribeScalingPolicies  (ServiceNamespace=dynamodb,
    ResourceId="table/<name>", then once per GSI)
                                            # call per table, and follow NextToken.
                                            # Record MinCapacity, MaxCapacity, and
                                            # TargetValue for each dimension.
backup.ListRecoveryPointsByResource         # AWS Backup recovery points for the table ARN
kinesis.DescribeStreamSummary               # for each ACTIVE Kinesis destination:
                                            # OpenShardCount and StreamModeDetails
```

Do not conclude that a table has no auto scaling from an account-wide listing.
Query its own resource IDs: a target is missing only if the per-table call returns
none.

Make every per-table call above for **every** in-scope table, including tables created
during the window. Configuration checks depend on these calls, not on metrics.

For each Global Tables replica, call `DescribeTable` and collect metrics in the
replica's own Region.

## Step 3: Metrics

Namespace `AWS/DynamoDB`, dimension `TableName`, plus `GlobalSecondaryIndexName` for
each GSI.

| Metric | Statistic | Period and range | Used by |
|--------|-----------|------------------|---------|
| `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits` | Sum | 1 hour over the window | Cost, utilization, idle, unused GSI, replicas, cold tables |
| `ConsumedReadCapacityUnits`, `ConsumedWriteCapacityUnits` | Sum | 1 minute over the last 14 days | Traffic shape for §4.4 |
| `ProvisionedReadCapacityUnits`, `ProvisionedWriteCapacityUnits` | Average | 1 hour over the window | Provisioned cost, utilization |
| `ReadThrottleEvents`, `WriteThrottleEvents`, `ThrottledRequests` | Sum | 1 hour over the window | Guardrails |
| `ReadKeyRangeThroughputThrottleEvents`, `WriteKeyRangeThroughputThrottleEvents` | Sum | 1 hour over the window | Hot-partition guardrail |
| `ReadMaxOnDemandThroughputThrottleEvents`, `WriteMaxOnDemandThroughputThrottleEvents` | Sum | 1 hour over the window | Guardrails for §4.6 |
| `SuccessfulRequestLatency` (dimension `Operation`) | p99 | 1 day over the window | Latency guardrail |

**History length** is the time since the table's `CreationDateTime`, capped at the
window. It is not the number of datapoints returned, because an idle table can return
few or none.

**Missing datapoints:**
- Throttle counts: no datapoints means no throttles.
- Consumed capacity, on a table or GSI that existed for the whole window: no
  datapoints means zero consumption. Say so in the finding, and set confidence no
  higher than Medium.
- Any other metric, or a table created during the window: `NO_METRICS`, never zero.

## Step 3: Prices

Call the Pricing API in `us-east-1`. Price each table in its **own** Region and never
default to `us-east-1` for the workload.

```
pricing.GetProducts
  ServiceCode = AmazonDynamoDB
  Filters     = [{Type: TERM_MATCH, Field: usagetype,  Value: <usage type>},
                 {Type: TERM_MATCH, Field: regionCode, Value: <table Region>}]
```

- Always include the `regionCode` filter. It returns exactly one product and works
  whether or not the usage type has a Region prefix.
- Take the usage type from the Cost Explorer results for that Region, so the filter
  matches exactly.
- For a usage type the account does not use yet, such as Standard-IA prices for a
  Standard table, list the values with `pricing.GetAttributeValues` on `usagetype` and
  pick the one with the `IA-` marker, then look it up with the `regionCode` filter.
- Use the OnDemand term. A term can have several price tiers (`beginRange`): a $0
  tier is the free tier (see [billing-model.md](billing-model.md)), and the next tier
  is the price per billed unit. Read the unit from the product.
- Reserved capacity prices are the product's `Reserved` terms on
  `ReadCapacityUnit-Hrs` and `WriteCapacityUnit-Hrs`, with 1-year and 3-year
  `LeaseContractLength`. Each has an upfront fee per capacity unit and an hourly rate.
  Effective hourly price = upfront fee ÷ hours in the term + hourly rate. If no
  Reserved terms are returned, mark the saving "not quantified" with `NO_PRICE`.
- Zero products returned is a lookup failure (`NO_PRICE`), not a zero price.

## Existing commitments

```
savingsplans.DescribeSavingsPlans           # active Database Savings Plans
ce.GetCostAndUsage  Filter SERVICE = Amazon DynamoDB, GroupBy RECORD_TYPE
                                            # anything other than "Usage" (for example a
                                            # reservation fee or Savings Plan covered
                                            # usage) shows existing coverage
ce.GetReservationPurchaseRecommendation  Service = "Amazon DynamoDB Service"
ce.GetSavingsPlansPurchaseRecommendation SavingsPlansType = DATABASE_SP,
                                         TermInYears = ONE_YEAR,
                                         PaymentOption = NO_UPFRONT,
                                         LookbackPeriodInDays = THIRTY_DAYS
```

- If `RECORD_TYPE` returns only `Usage` and `DescribeSavingsPlans` returns no active
  Database Savings Plan, record that no existing commitment was found.
- If either call is denied, set `COMMITMENTS_UNKNOWN`. Never size a new commitment
  without stating that existing coverage was checked, or that it could not be.
- An empty purchase recommendation means AWS found nothing worth committing to. Cite
  that next to the skill's own sizing.
