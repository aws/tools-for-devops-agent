---
name: aws-waf-daily-report
description: Use this skill when a user asks for an AWS WAFv2 daily posture report,
  executive WAF summary, blocked-request trends, Web ACL inventory, or 24-hour
  allow/block/count/captcha/challenge metrics. Activate on prompts such as
  "WAF daily report", "executive WAF summary", "which Web ACL blocked the most
  traffic yesterday", "are my WAF logs enabled", "show blocked requests for the
  last 24 hours", or "review CloudFront and regional Web ACL metrics". Also use
  during security or edge incidents when WAFv2 metrics, sampled requests, or
  logging gaps may explain elevated blocks, false positives, or missing
  observability. Prefer CloudWatch AWS/WAFV2 metrics for 24-hour volume and treat
  GetSampledRequests as last-three-hours examples only.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Produce executive and detailed AWS WAFv2 reports from 24-hour metrics and recent samples.
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION"
  aws-devops-agent-skills.aws-services: "Amazon CloudWatch, Amazon CloudFront"
  aws-devops-agent-skills.technical-domains: "Security, Observability, Operations"
---

# AWS WAFv2 daily report

Produce a read-only AWS WAFv2 posture report for the previous 24 hours with both an executive summary and a detailed operator appendix.

This skill uses **read-only WAFv2, CloudWatch, CloudWatch Logs, and CloudFront APIs**. It never creates, updates, deletes, or associates Web ACLs, rules, or logging configurations.

## When to use

- User asks for a daily / 24-hour WAF report or executive WAF briefing
- User asks which Web ACLs blocked or counted traffic
- User asks whether WAF logging or metrics are enabled
- Edge or application incident where WAF blocks, challenges, or missing samples may matter

## Hard AWS constraints

1. Use **WAFv2** APIs only (`wafv2`), never classic WAF.
2. `CLOUDFRONT` scope must call the **us-east-1** endpoint.
3. `REGIONAL` scope must use the region of the Web ACL and protected resource.
4. CloudWatch namespace for metrics is `AWS/WAFV2`.
5. `GetSampledRequests` covers about the **last 3 hours** only, MaxItems 1–500. Never claim 24-hour sample history from that API.
6. CloudWatch Logs destinations for WAF must use log group names starting with `aws-waf-logs-`.
7. An Application Load Balancer associated with an empty Web ACL may emit neither metrics nor sampled requests.
8. One AWS resource associates with at most one Web ACL.

## Prerequisites

- Host identity already available in the Ops Agent / DevOps Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- CloudWatch metrics enabled on Web ACLs and rules you want to report
- Optional: WAF logging to `aws-waf-logs-*` for day-long request forensics

Load `references/prerequisites.md` when validating setup before the first report in an account.

## Procedure

### 1. Establish the reporting window

- Default window: last 24 hours ending at the current UTC time
- Record `window_start` and `window_end` in ISO 8601 UTC
- If the user names a different window, use it for metrics only; samples remain capped by the 3-hour retention rule

### 2. Inventory Web ACLs

1. List `CLOUDFRONT` Web ACLs in `us-east-1`.
2. List `REGIONAL` Web ACLs in the active region(s) the user cares about (default: current region, then expand if they ask).
3. For each Web ACL, get configuration: default action, rules, metric names, capacity, associations.
4. For CloudFront associations, use CloudFront list-by-WebACL helpers when needed.

### 3. Collect 24-hour metrics

For each Web ACL metric name, query CloudWatch `GetMetricData` in `AWS/WAFV2` for:

- `AllowedRequests`
- `BlockedRequests`
- `CountedRequests`
- `CaptchaRequests`
- `ChallengeRequests`

Dimensions typically include `WebACL`, `Region`, and `Rule`:

- CloudFront: `Region` dimension value is usually `CloudFront`
- Regional: `Region` is the AWS region name
- Use `Rule=ALL` for Web ACL totals; break out top blocking rule metrics when rule metric names are known

Prefer hourly periods across the 24-hour window. Sum values for executive totals.

If every series is empty, check metric enablement, associations, and empty-ACL behavior before claiming zero traffic. See `references/metrics.md`.

### 4. Collect recent samples (optional but recommended)

For active rule metric names with blocks or counts:

- Call `GetSampledRequests` only for a window inside the last 3 hours
- Cap MaxItems at or below 500
- Record the **effective** time window returned by the API
- Summarize method, URI, country/client IP, and action when present

See `references/sampled-requests.md`.

### 5. Check logging readiness

For each Web ACL:

- Read logging configuration if present
- List CloudWatch log groups with prefix `aws-waf-logs-` in the same region as the Web ACL
- Flag missing logging as an observability gap for full-day forensics

See `references/logging.md`.

### 6. Draft reports

Produce **both** outputs:

1. Executive report — follow `references/executive-report.md`
2. Detailed report — follow `references/detailed-report.md`

Then persist a single combined artifact (or two artifacts if the platform prefers) titled like:

`AWS WAFv2 Daily Report — [window_start] to [window_end]`

If an artifact already exists for the same window, update it instead of duplicating.

## Decision tree

- Metrics available for 24h → use them as volume source of truth
- Samples available only for ≤3h → label as recent examples, not daily volume
- Logging disabled → call out forensic gap in both reports
- No Web ACLs found → report empty inventory and stop; do not invent ACLs
- Permission errors → report the denied action and continue with remaining scopes/regions

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not invent metric values
- Separate facts from recommendations
- Never print secrets or full credential material
