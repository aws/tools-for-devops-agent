# CloudFront Operational Review — AWS Ops Agent Skill

A comprehensive Amazon CloudFront operational review skill for [AWS Ops Agent (formerly AWS DevOps Agent)](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent.html). Conducts best-practices assessments aligned with the [Amazon CloudFront Developer Guide](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html) and the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html) across security, reliability, performance, cost optimization, and operational excellence. Generates one shareable report: a distribution report for a single distribution, or an account report for two or more.

## ⚠️ Non-Production Disclaimer

This skill is provided as **sample code**. It is **not intended for production use without
additional review and testing**. Before relying on it:

- Validate it in a **non-production environment first**.
- Review the IAM permissions below against your organization's security policies.
- Confirm the findings and thresholds match your operational requirements — the severity
  levels in `references/findings-severity-catalog.md` are starting points, not mandates.

The skill is strictly **read-only** — it never modifies, creates, or deletes any CloudFront,
WAF, ACM, or CloudWatch resource — but you remain responsible for validating its behavior in
your environment.

## What It Does

When activated via Chat, this skill instructs AWS Ops Agent to:

1. Discover CloudFront distributions in the account (CloudFront is a global service — no per-region loop).
2. Collect distribution config, origins, cache behaviors, policies, OAC/OAI, WAF association (`WebACLId`), ACM certificate, CloudFront Functions / Lambda@Edge, VPC origins, and tags.
3. Collect origin-side evidence (S3 bucket policy status, Block Public Access (bucket and account), and ACLs; VPC-origin load balancer / target / instance health) before reporting origin security or availability findings; checks it cannot verify are reported as UNKNOWN.
4. Collect 7-day historical CloudWatch metrics (from `us-east-1`), alarm coverage (metric, metric-math, and composite alarms), standard logging (legacy and v2) and real-time log configuration, access-log signals, and configuration-change notes.
5. Report account-level Cost Explorer data and per-distribution usage drivers, detect flat-rate pricing plans, and show per-distribution dollars only when resource-level billing data provides them.
6. Analyze against the Well-Architected pillars (Security, Reliability, Performance, Cost Optimization, Operational Excellence).
7. Generate one report artifact: `cloudfront-review-<distribution-id>-<YYYY-MM-DD>.md` for a single distribution, or `cloudfront-review-<account-id>-<YYYY-MM-DD>.md` for two or more.

### Scope and large accounts

The review runs in a single pass and covers **at most 50 distributions**, which keeps a run
inside the agent's time and output limits. With 25 or fewer distributions and no narrowing in
the prompt, it reviews all of them. With more than 25, it first lists the inventory (counts,
recurring alias domains and `Comment` prefixes) and asks how to narrow: distribution IDs, a
tag (for example `Environment=prod`), an alias or `Comment` pattern, or all (50 or fewer) /
the 50 highest-risk (more than 50).

| Distributions selected | Reviewed | Deep dive (WAF rules, logs query, tags, change notes) |
|---|---|---|
| 1–10 | all | all |
| 11–25 | all | the 10 top-ranked, plus any named |
| 26–50, "all" chosen | all | none — narrow the scope for per-distribution detail |
| more than 50 | the 50 highest-risk, by a fixed ranking (no-WAF, plain-HTTP, and weak-TLS settings first, then traffic) | none |

Distributions over the cap are listed by ID under **Not reviewed**. Ask for "the next 50" to
continue down the same ranking, or narrow by tag or ID for a targeted review.

Fleet checks, including S3 and VPC origin evidence, use fixed JMESPath filters on
`ListDistributions`, so counts and affected-distribution lists come from the API rather than
from the agent reading rows. Account-wide claims appear only for checks evaluated on every
in-scope distribution; otherwise the report states the denominator.

### Report formats

- One distribution: the full distribution report (`assets/report-template.md`).
- Two or more: a compact account report by default, written for the distribution owner:
  - **Summary** with an overall status (Healthy / Needs attention / Action required) and a
    **Start here** list of the top three actions;
  - **Issues to fix**, one row per issue in plain language ("Plain HTTP allowed for viewers"),
    with the affected distributions, what was found, what to do, and a link to the CloudFront
    documentation;
  - **Needs your confirmation** (questions only you can answer, such as whether content has
    geographic limits), **Could not check** (with how to enable each check), and **Passed**;
  - the distributions reviewed, cost, and next steps by urgency.

  Each row carries a short check reference (for example `SEC-12`) in its last column, so a
  finding can be traced to `references/findings-severity-catalog.md`. Ask for the "full
  report" to get the complete account template (`assets/account-report-template.md`).

All data is gathered through native, read-only AWS APIs (`cloudfront`, `cloudwatch`, `logs`,
`wafv2`, `acm`, `ce`, `pricingplanmanager`, plus `s3`, `s3control`, `elasticloadbalancing`, and `ec2`
describe/get calls for origin evidence). The skill does **not** use internal tooling, custom
scripts, or non-AWS MCP servers.

## Agent Types

This skill is intended for the following agent types (selected in the Operator Web App at upload time):

- **Chat tasks** — conversational invocation in Chat ("review my CloudFront distribution", "CDN audit").

Select **All agents** instead if you want the skill available to all agent types.

## Prerequisites

### 1. An AWS Ops Agent Space with the target AWS account

You need an existing [Agent Space](https://docs.aws.amazon.com/devopsagent/latest/userguide/getting-started-with-aws-devops-agent-creating-an-agent-space.html) with the target AWS account configured as a cloud source.

### 2. IAM permissions for the AWS Ops Agent primary cloud-source role

The Agent Space's IAM role needs read access to the following. The AWS managed policy
[`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html)
covers all of them except `cloudfront:GetVpcOrigin`, `s3:GetBucketPolicyStatus`,
`s3:GetAccountPublicAccessBlock`, and `pricingplanmanager:ListSubscriptions` (checked against
policy version v18). The `EnableCloudFrontOperationalReview` parameter of the
[skill policies template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)
adds those four.

- `cloudfront:ListDistributions`, `cloudfront:GetDistribution`, `cloudfront:GetDistributionConfig`
- `cloudfront:ListCachePolicies`, `cloudfront:ListOriginRequestPolicies`, `cloudfront:ListResponseHeadersPolicies`
- `cloudfront:ListOriginAccessControls`, `cloudfront:ListCloudFrontOriginAccessIdentities`
- `cloudfront:ListFieldLevelEncryptionConfigs`, `cloudfront:ListKeyGroups`, `cloudfront:ListFunctions`
- `cloudfront:ListVpcOrigins`, `cloudfront:GetVpcOrigin`
- `cloudfront:ListContinuousDeploymentPolicies` — orphaned and staging continuous deployment policies
- `cloudfront:GetMonitoringSubscription`, `cloudfront:ListRealtimeLogConfigs`
- `cloudfront:ListTagsForResource`
- `wafv2:GetWebACL` (`Scope=CLOUDFRONT`, `us-east-1`) — only to read the rules of the ACL named in `WebACLId`. WAF association itself comes from `WebACLId` in the distribution configuration; `GetWebACLForResource` does not support CloudFront.
- `acm:DescribeCertificate` (called in `us-east-1`)
- `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, `cloudwatch:DescribeAlarms`, `cloudwatch:DescribeAlarmsForMetric`, `cloudwatch:ListMetrics`
- `logs:DescribeDeliverySources`, `logs:DescribeDeliveries`, `logs:DescribeDeliveryDestinations` (`us-east-1`) — detect standard logging v2
- `logs:StartQuery`, `logs:GetQueryResults` — one bounded Logs Insights query when a v2 delivery writes JSON to CloudWatch Logs
- `s3:GetBucketPolicyStatus`, `s3:GetBucketPublicAccessBlock`, `s3:GetAccountPublicAccessBlock`, `s3:GetBucketOwnershipControls`, `s3:GetBucketAcl`, `s3:GetBucketLocation`, `s3:ListAllMyBuckets` — S3 REST origin exposure without OAC/OAI
- `elasticloadbalancing:DescribeLoadBalancers`, `elasticloadbalancing:DescribeTargetGroups`, `elasticloadbalancing:DescribeTargetHealth`, `ec2:DescribeInstanceStatus` — VPC-origin backing-resource health
- `ce:GetCostAndUsage`; optional `ce:GetCostAndUsageWithResources` (per-distribution dollars; requires resource-level data enabled in Cost Explorer, last 14 days)
- `pricingplanmanager:ListSubscriptions` (`us-east-1`) — detect flat-rate pricing plans
- `tag:GetResources` (optional — cross-service tag reporting)

The skill does not read log objects from S3 or Firehose destinations; those log checks are
reported as UNKNOWN.

Without the origin-evidence permissions the review still runs, and the affected checks are
reported under **Could not check** instead of guessed.

> **Most important:** the public-S3-bucket check (`SEC-02`, Critical) needs
> `s3:GetBucketPolicyStatus` and `s3:GetAccountPublicAccessBlock`. Grant them with the
> template parameter above **and** make sure the Agent Space allows the agent to call them —
> if the agent reports the calls as blocked (`DENIED_OPERATION` or
> `ELEVATED_ACTIONS_DISABLED`), the IAM role is not the limit; the agent's own tool settings
> are.

The skill operates entirely in **read-only** mode: it never calls `Create*`, `Update*`,
`Delete*`, `Put*`, `Associate*`, `CreateInvalidation`, or `Tag*` APIs.

### 3. Additional CloudWatch metrics (recommended)

For cache hit ratio, origin latency, and per-status error rates, enable a **monitoring
subscription** (additional metrics) on the distributions you want to review:

- CloudFront console → distribution → **Monitoring** → enable additional metrics, or
- run manually (the skill never makes this call): `aws cloudfront create-monitoring-subscription --distribution-id <id> --monitoring-subscription RealtimeMetricsSubscriptionConfig={RealtimeMetricsSubscriptionStatus=Enabled}`

Additional metrics incur CloudWatch charges. Without them, the skill still produces a
complete report from default metrics, configuration, and access logs, and derives cache hit
ratio from CloudWatch Logs (v2) when available, otherwise reports it as UNKNOWN.

### 4. Standard access logging (recommended)

For log-pattern analysis (Step 5, deep-dive set), deliver standard logs (v2) to CloudWatch Logs in JSON,
including `x-edge-detailed-result-type`. The skill runs one Logs Insights query over the last
24 hours (billed per GB scanned). Logs delivered to S3 or Firehose, and legacy logs, are not
read: those checks are reported as UNKNOWN and the skill relies on CloudWatch metrics.

## Uploading to AWS Ops Agent

> Reference: [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#uploading-a-skill)

### 1. Package the skill

From the `skills/` directory in this repo:

```bash
cd skills
zip -r cloudfront-operational-review.zip cloudfront-operational-review/ \
  -x 'cloudfront-operational-review/evals/*'
```

The resulting `cloudfront-operational-review.zip` contains:

```
cloudfront-operational-review/
├── SKILL.md          # frontmatter + skill instructions (required)
├── references/
│   ├── metrics-thresholds.md
│   ├── findings-severity-catalog.md
│   ├── api-quirks.md
│   └── fleet-queries.md
└── assets/
    ├── report-template.md
    ├── compact-account-report-template.md
    └── account-report-template.md
```

`evals/` is excluded from the upload to keep the zip small (it's only used for offline
evaluation); `references/` and `assets/` are included because `SKILL.md` loads them at runtime.

Constraints (enforced at upload time):

- Total zip size ≤ **6 MB**.
- `SKILL.md` is required and must include `name` and `description` frontmatter.
- A `scripts/` directory is **not** allowed — uploads containing scripts are rejected.

### 2. Upload via the Operator Web App

1. Navigate to the **Skills** page in your Agent Space Operator Web App.
2. Click **Add skill** → **Upload skill**.
3. Drag and drop `cloudfront-operational-review.zip` (or browse to it).
4. Select agent types: **Chat tasks** (or leave **All agents** to make it available to all agent types).
5. Review the validation results.
6. Click **Upload**.

## Usage

In AWS Ops Agent chat, use natural language (don't name the skill — let the agent select it):

- *"Run a CloudFront operational review for all distributions."*
- *"Review my CloudFront distribution `E1EXAMPLEDIST0` for best practices."*
- *"Audit my CDN security — WAF, TLS, and origin access."*
- *"Why is my CloudFront cache hit ratio low?"*
- *"CloudFront health check for `d111111abcdef8.cloudfront.net`."*
- *"ORR for our production CloudFront distributions."*

The agent will:

- Collect data without confirmation prompts, except one scoping question when the account has more than 25 distributions and the prompt does not narrow the scope.
- Use only read-only AWS APIs — no mutating calls, no external scripts.
- Generate one report artifact (distribution or account report, named as above) and return the same report as its final response, without a follow-up question.

## Skill Contents

```
cloudfront-operational-review/
├── SKILL.md                            # main skill instructions (with frontmatter)
├── README.md                           # this file
├── CHANGELOG.md                        # version history
├── .skilleval.yaml                     # audit config for the open-source skill-eval tool
├── references/
│   ├── metrics-thresholds.md           # CloudWatch metric thresholds & severity rules
│   ├── findings-severity-catalog.md    # findings catalog mapped to Well-Architected pillars
│   ├── api-quirks.md                   # API behaviors the review must account for
│   ├── fleet-queries.md                # exact calls, projections, and fleet check filters
│   └── check-guide.md                  # plain issue names, why each matters, and docs links
├── assets/
│   ├── report-template.md              # single-distribution report template (Final Delivery Contract)
│   ├── compact-account-report-template.md  # default account report, two or more distributions
│   └── account-report-template.md      # full account report, on request
└── evals/                              # evaluation data (not included in upload zip)
    ├── evals.json                      # skill-eval functional cases (new-schema)
    ├── additional-permissions.json     # read-only grants for the functional eval's agent space
    └── manual-test-results.md          # recorded skill-eval + manual validation results
```

## Best-Practices Sections Covered

| # | Pillar | Reference |
|---|--------|-----------|
| 1 | Security (WAF, TLS, OAC, FLE, signed URLs, geo) | [Security in CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/security.html) |
| 2 | Reliability (origin failover, origin health, VPC origins) | [Origin failover](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html) |
| 3 | Performance (cache hit ratio, compression, HTTP/3, Origin Shield) | [Optimizing caching](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/ConfiguringCaching.html) |
| 4 | Cost Optimization (price class, cache efficiency, idle distributions) | [Price classes](https://aws.amazon.com/cloudfront/pricing/) |
| 5 | Operational Excellence (alarms, logging, monitoring subscription, tagging) | [Monitoring CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/monitoring-using-cloudwatch.html) |

## Severity Definitions

| Severity | Definition | SLA |
|----------|------------|-----|
| CRITICAL | Immediate risk to availability, security, or data integrity | 24–48 hours |
| HIGH | Significant gap that could lead to incidents | 1 week |
| MEDIUM | Notable improvement opportunity | 30 days |
| LOW | Minor optimization or hardening | When convenient |
| INFO | Observation, no action required | N/A |
| INSPECT | Data collected, but the API cannot prove the outcome (for example failover behavior, default origin timeouts) | Inspect, then re-rate |
| UNKNOWN | Evidence could not be collected | Manual verification |

## License

Apache-2.0. See the repository [LICENSE](https://github.com/aws/tools-for-devops-agent/blob/main/LICENSE).
