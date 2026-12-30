# IAM policy template

Least-privilege, read-only IAM policy for the `dynamodb-throttling-investigation` skill: 20 read
actions in five statements. Attach it to the role AWS Ops Agent (formerly AWS DevOps Agent) uses when it runs this skill.

## What each statement grants

- **`DynamoDBTableConfigurationRead`**: `DescribeTable` (capacity mode, provisioned and on-demand
  throughput, warm throughput, GSIs, LSIs, replicas), `ListTables` (finding tables in a review),
  `DescribeLimits` (`AccountMaxReadCapacityUnits`, `AccountMaxWriteCapacityUnits`,
  `TableMaxReadCapacityUnits` and `TableMaxWriteCapacityUnits`), `DescribeTimeToLive` (TTL deletes
  replicate as writes to every replica of a global table), `DescribeGlobalTable` (version 2017.11.29
  global tables only) and `DescribeTableReplicaAutoScaling` (auto scaling across replicas).
- **`DynamoDBContributorInsightsRead`**: `DescribeContributorInsights` (status, mode and rule names for
  a table or GSI) and `ListContributorInsights` (the state of the tables and GSIs in a review, up to
  100 per page).
- **`ApplicationAutoScalingRead`**: `DescribeScalableTargets` (minimum, maximum, suspended state),
  `DescribeScalingPolicies` (target utilization) and `DescribeScalingActivities` (when capacity
  actually changed), for provisioned tables and their GSIs.
- **`CloudWatchMetricsAndInsightsRead`**: `GetMetricData` and `GetMetricStatistics` (the eight
  cause-specific throttle metrics, the aggregate throttle metrics, consumed and provisioned capacity,
  the on-demand maximums, and the table-level quota (L-CF0CBE56 reads, L-AB614373 writes) as
  `AccountMaxTableLevelReads` and `AccountMaxTableLevelWrites`), `ListMetrics` (finding the tables
  and GSIs that throttled recently), `GetInsightRuleReport` (the Contributor Insights most-throttled-keys report and, for GSI
  key skew, the GSI's most-accessed-keys report) and `DescribeAlarms` (whether a throttle alarm
  exists, in a review).
- **`ServiceQuotasRead`**: `GetServiceQuota`, `ListServiceQuotas` and `GetAWSDefaultServiceQuota` (the
  applied and default table-level read and write throughput limits, quota codes L-CF0CBE56 and
  L-AB614373) and `ListRequestedServiceQuotaChangeHistoryByQuota` (an increase request already in
  flight).

## Relation to the agent baseline

All 20 actions are granted by the AWS managed policy `AIDevOpsAgentAccessPolicy`, through its
`dynamodb:Describe*`, `dynamodb:List*`, `application-autoscaling:Describe*`, `cloudwatch:Describe*`,
`cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, `cloudwatch:GetInsightRuleReport`,
`cloudwatch:List*`, `servicequotas:Get*` and `servicequotas:List*` entries (checked against
`AIDevOpsAgentAccessPolicy` v16, copy taken 2026-11-16, v17, created 2026-11-30, v18, created
2026-12-10, and v19, the default version since 2026-12-17).
No action here sits outside that baseline, so
under the default agent role this template adds no privilege. It exists for deployments that attach
their own role.

`servicequotas:RequestServiceQuotaIncrease` is deliberately absent. Filing a quota increase is a
write; the skill names the quota code, Region and desired value, and the user or
`service-quota-check` files it.

## Scope and safety

- Read-only: only `Describe`, `List` and `Get` actions. No `UpdateTable`, no scaling policy changes,
  no Contributor Insights changes, no quota requests.
- This policy only grants permissions, so the role is read-only only if it has no other write
  permissions once every policy that applies to its requests is evaluated: identity-based and
  resource-based policies, permissions boundaries, SCPs, RCPs and session policies. The skill itself
  stays read-only because it makes only the calls listed here.
- No data-plane access: no `Scan`, `Query`, `GetItem` or `BatchGetItem`. Key-level evidence comes only
  from Contributor Insights reports, which can show partition and sort key values.
- Every statement uses `"*"`, as the managed policy statement that grants these actions does. If
  your standards require resource scoping, check the Service Authorization Reference for the
  resource types each action supports before narrowing a statement.

## Use

Review, then attach as a managed or inline policy. The skill diagnoses and recommends only; it never
applies a change.
