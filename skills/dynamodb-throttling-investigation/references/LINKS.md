# Reference links

The documentation behind the facts in `SKILL.md`, `REFERENCE.md` and `RULES-AND-FIXES.md`, each page
listed once.

## Throttling diagnosis and mitigation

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
- CloudWatch alarms and missing data:
  https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html

## Partitions, capacity modes and warm throughput

- Partition key design (3,000 read units and 1,000 write units per partition):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html
- Write sharding (random and calculated suffixes):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-sharding.html
- Burst and adaptive capacity:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/burst-adaptive-capacity.html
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

## Quotas

- Quotas in Amazon DynamoDB (throughput quotas per capacity mode, the DynamoDB Streams write limit
  L-923BEB7A, global tables):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ServiceQuotas.html
- DynamoDB endpoints and quotas (quota names and codes):
  https://docs.aws.amazon.com/general/latest/gr/ddb.html

## Other DynamoDB features

- Contributor Insights, how it works:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/contributorinsights_HowItWorks.html
- Local secondary indexes and the 10 GB item collection limit:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/LSI.html
- Error handling (exception names and messages):
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Programming.Errors.html
- Time to Live and global tables:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html

## API reference

- DescribeLimits (`AccountMaxReadCapacityUnits`, `AccountMaxWriteCapacityUnits`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeLimits.html
- DescribeTable (`Table` in the response, with `BillingModeSummary`, `ProvisionedThroughput` and
  `StreamSpecification`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_DescribeTable.html
- TableDescription (`BillingModeSummary` and `ProvisionedThroughput` of a table):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TableDescription.html
- BillingModeSummary (`BillingMode` values `PROVISIONED` and `PAY_PER_REQUEST`):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_BillingModeSummary.html
- UpdateTable (`BillingMode`, initial provisioned values when switching from pay-per-request):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_UpdateTable.html
- ProvisionedThroughput (`ReadCapacityUnits` and `WriteCapacityUnits` both required):
  https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_ProvisionedThroughput.html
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

## Announcements

- Launch announcement for granular throttling exceptions (2025-08-15):
  https://aws.amazon.com/about-aws/whats-new/2025/08/amazon-dynamodb-more-granular-throttle-error-exceptions
- Enhanced throttling observability in Amazon DynamoDB (AWS Database Blog):
  https://aws.amazon.com/blogs/database/enhanced-throttling-observability-in-amazon-dynamodb
- AWS SDK for .NET announcement on the DynamoDB retry and exception change:
  https://github.com/aws/aws-sdk-net/issues/3996
