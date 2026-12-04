# DynamoDB Cost Optimization — AWS DevOps Agent Skill

A read-only Amazon DynamoDB cost optimization skill for [AWS DevOps Agent](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent.html). It finds, quantifies, and ranks DynamoDB savings for one table or a whole account, aligned with the [DynamoDB cost optimization guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-cost-optimization.html) and [DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/), and generates a shareable report artifact.

## Purpose

DynamoDB cost depends on several levers: capacity mode, auto scaling, table class, indexes, backups, Global Tables replicas, and commitments. Choosing among them means weighing trade-offs and applying changes in the right order, and a saving that removes throughput headroom can cause throttling. This skill teaches the agent how DynamoDB billing works, how to compute each saving from live prices and metrics, and which savings need review because they add throttling or resilience risk.

## Key Capabilities

- Attributes DynamoDB spend by usage type with Cost Explorer, and by table from CloudWatch metrics and Pricing API prices, with a reconciliation gap reported
- Finds idle tables, unused GSIs, and overlapping or stale backups
- Compares on-demand with provisioned plus auto scaling over at least 14 days of metrics, using the break-even computed from current prices and the AWS-published guidance
- Flags auto scaling gaps: missing scaling, minimum capacity above demand, and low target utilization
- Notes on-demand tables without a maximum throughput cap
- Finds the Standard vs Standard-IA break-even for each table
- Flags growing tables without TTL and GSIs that project all attributes
- Flags Global Tables replicas that serve very few reads, and PITR on cold tables, without ever recommending removal automatically
- Flags Contributor Insights and Kinesis Data Streams charges, including the Kinesis stream's own shard cost
- Reports a per-table coverage matrix, so every check has a finding, "none", or a reason code for every table
- Sizes reserved capacity and evaluates Database Savings Plans last, after waste removal and right-sizing, and never counts both for the same workload
- Checks throttling, hot-partition, and latency signals before recommending any saving that reduces headroom, and downgrades risky savings to "needs review"
- Produces a severity-ranked report with dollar estimates, inputs, confidence levels, and a list of items it could not evaluate

## Prerequisites

1. An AWS DevOps Agent Space with the target AWS account configured as a cloud source
2. IAM permissions for the DevOps Agent's primary cloud-source role

The AWS managed `AIDevOpsAgentAccessPolicy` already covers:

- `dynamodb:Describe*`, `dynamodb:List*`
- `application-autoscaling:Describe*`
- `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, `cloudwatch:List*`
- `backup:List*`
- `kinesis:Describe*` (shard count of a Kinesis streaming destination)
- `ce:Get*` (Cost Explorer)

The skill also needs these, which the managed policy does not include:

- `pricing:GetProducts`, `pricing:GetAttributeValues`, `pricing:DescribeServices` for unit prices and free-tier tiers
- `savingsplans:DescribeSavingsPlans` to see existing Database Savings Plans

Grant them by setting `EnableDynamoDbCostOptimization` in [`cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml).

The skill operates entirely in read-only mode. It never calls `UpdateTable`, `DeleteTable`, `DeleteBackup`, `UpdateContinuousBackups`, `UpdateTimeToLive`, any Application Auto Scaling write, or any purchase API, and it never reads table items.

## Limitations

- Cost Explorer does not split DynamoDB spend by table. The skill computes per-table cost from metrics and prices and reports how closely the total matches Cost Explorer.
- Without Pricing API access, findings are still reported, but dollar savings are labeled "not quantified".
- Capacity-mode findings need at least 14 days of CloudWatch metrics. Newer tables are listed as "could not evaluate".
- The provisioned-with-auto-scaling estimate is a simulation that ignores scaling lag.
- The skill cannot see application queries. GSI projection and TTL findings are informational, and unused-GSI findings depend on the analysis window.
- Retention, recovery point, and DR requirements are the user's to confirm. The skill states the trade-off but does not decide it.
- The skill does not diagnose throttling, latency, quotas, or hot keys.

## Agent Types

- **Chat tasks**: for example "why is my DynamoDB bill so high", or "should this table be on-demand".

## Uploading to AWS DevOps Agent

Reference: [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html)

Build the zip from inside the skill directory so `SKILL.md` sits at the archive root, excluding development-only files:

```bash
cd skills/dynamodb-cost-optimization
zip -r ../dynamodb-cost-optimization.zip . \
  -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' '.skilleval.yml' 'evals/*'
```

Then in the Operator Web App: **Skills → Add skill → Upload skill**, drag in the zip, select **Chat tasks**, review validation, and upload.

## How to Use This Skill

In DevOps Agent Chat:

- "Review my DynamoDB costs for account 123456789012 across all Regions."
- "Why is my DynamoDB bill higher than expected this month?"
- "Should the orders table be on-demand or provisioned?"
- "Should I buy DynamoDB reserved capacity or a Database Savings Plan?"
- "Would Standard-IA save money on my largest tables?"
- "Find idle DynamoDB tables and unused GSIs."

The agent attributes spend, evaluates each check in a fixed order, applies the guardrails, and generates `dynamodb-cost-optimization-<account-id>-<YYYY-MM-DD>.md`.

## Non-production disclaimer

> ⚠️ This skill is sample code, not intended for production use without additional review and testing. Validate in a non-production environment first. Recommendations are derived from observed configuration, metrics, and prices. Review the performance, DR, and data-retention impact before applying any change.
