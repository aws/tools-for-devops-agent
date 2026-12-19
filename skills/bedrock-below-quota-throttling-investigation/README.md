# Bedrock Below-Quota Throttling Investigation

An AWS Ops Agent (formerly AWS DevOps Agent) skill that finds why Amazon Bedrock throttles a
workload whose token use looks below its quota, and ranks the cheapest fix.

## Purpose

Amazon Bedrock decides whether to admit a request from what the request could use, not from what
it ends up using. On the bedrock-runtime endpoint, the input tokens plus cache-write tokens plus
the full `max_tokens` value are deducted from the quota when the request starts, and the
deduction is adjusted to the real output only as the response is generated. A workload whose `max_tokens` is far above its real
output can be throttled while its measured token use, and `EstimatedTPMQuotaUsage`, look well
below the quota. On bedrock-runtime, other limits can also be the one hit: a requests-per-minute
quota, the per-day quota shared by all supported models in the account and Region, or the quota
entry for a different way of calling the model. Ops Agent works out which limit it is from the metrics and quotas, then
recommends the cheapest change that stops the throttling.

## Key Capabilities

- Works out, with the user's numbers or with token metrics divided by `Invocations`, what each
  request reserves when it starts and, on bedrock-runtime, what it counts when it ends, using the
  output burndown rates in `references/REFERENCE.md`, read from the model cards and the How
  tokens are counted page on 2026-12-12, or the card's rate for a model that file does not list.
- Covers both endpoints: bedrock-runtime (combined token quota, burndown) and bedrock-mantle
  (separate input and output token quotas for models with published quotas, no
  requests-per-minute quota).
- On bedrock-runtime, checks the two limits besides `max_tokens` that AWS names for throttling
  well below a quota: requests per minute and a per-day token quota. For the per-day check it
  reads Cross-Model Max Tokens Per Day and the model's own per-day entry if it has one. It also
  checks whether the quota compared is the entry for on-demand, cross-Region or global calls. On
  bedrock-mantle, it checks whether the model has a published quota.
- Ranks fixes by cost and effort: right-size `max_tokens`, prompt caching, cross-Region
  inference (bedrock-runtime only; for a model already called through a profile, the choice between a geographic and
  a global profile), then a quota increase, with the conditions AWS sets for one, including which
  quota, if any, to request for each verdict on either endpoint and, on bedrock-runtime, the
  lifecycle check that rules out an increase for a Legacy model.
- Builds the evidence AWS asks for in a support case, with the reservation figures added.

## When to use

- `ThrottlingException` keeps firing while `EstimatedTPMQuotaUsage` or a dashboard shows
  tokens-per-minute headroom.
- `max_tokens` is set far above the real output length.
- A requests-per-minute or per-day quota, or a model with no RPM quota, may be the real limit.
- Choosing between right-sizing `max_tokens`, prompt caching, cross-Region inference and a quota
  increase, or gathering evidence for an increase request or a support case.

Each case above applies to throttling while usage looks below the quota. SKILL.md says, under
"When to use, and when another skill fits": "A request with no below-quota throttling to explain
is not for these steps."

Another skill fits better here (quoted words are from that skill's own SKILL.md):
- `opsai-incident-triage`: a live failure with no below-quota question. It is for "a live failure
  or slowdown where a model call is in the failing path", and for "broad status questions too,
  such as "are we being throttled" or "any errors"".
- `opsai-capacity-cost`: spend, including a request to cut it or break it down, headroom figures
  and Provisioned Throughput. It is for a user who wants to "understand or cut Amazon Bedrock
  spend", and covers "quota headroom (per-minute, per-day or bedrock-mantle quotas), throttling
  capacity, token and quota alarms" and "idle, oversized or end-of-life Provisioned Throughput, or
  a request to delete or resize it".
- `bedrock-operation-review`: a "Comprehensive Amazon Bedrock review aligned with the AWS
  Well-Architected Framework and Bedrock best practices."
- `bedrock-adoption-readiness`: a production readiness assessment, including "check my Bedrock
  quotas", and sizing a new workload's quota before launch: it is for a user who wants to
  "prepare for Bedrock production deployment", and its list of when to use it names capacity
  planning.
- `aiml-access-diagnostics`: an "InvokeModel or Converse AccessDeniedException"; it refers
  "throttling or quota errors (ThrottlingException)" elsewhere.
- `aws-performance-efficiency-review`: slowness or a bottleneck across services, including
  "whether slow model calls (Bedrock, SageMaker AI) are the model's fault or a quota".
- `agentcore-ops-review`: a request to "review, audit, or assess Amazon Bedrock AgentCore
  workloads".
- `agentcore-observability-setup`: a request to "check, validate, audit, verify, fix, or set up
  AgentCore observability, tracing, metrics, or logging".
- `service-quota-check`: limits of other AWS services. It files an increase through its "Step 4a:
  Submit Quota Increase Request via API" only when 85% or more of the quota is in use.

## Prerequisites

- Read access to CloudWatch metrics (`cloudwatch:ListMetrics`, `cloudwatch:GetMetricData`),
  Service Quotas values (`servicequotas:ListServiceQuotas`, `servicequotas:GetServiceQuota`)
  and the model's lifecycle status (`bedrock:GetFoundationModel`). The AWS managed policy
  AIDevOpsAgentAccessPolicy (checked against versions 17, 18 and 19; version 19 has been the
  default version since 2026-12-17) includes all five actions.
  `automation/iam-policy.json` grants the same five for a role that does not have that policy.
  A permissions boundary, a service control policy or an explicit deny can still refuse a read;
  the agent then asks the user for the value and says it was not read.
- The `max_tokens` value the client sends. No metric records it, so the agent asks for it or
  reads it from code or configuration the user shares.

## Limitations

- Read-only and recommend-only. It changes no setting and files no quota increase; the user
  files one.
- Throttling (`ThrottlingException`, HTTP 429) only. A `ModelNotReadyException` is not a quota
  case, and a 503 or 529 is a capacity error, not a quota problem: either goes to
  `opsai-incident-triage`.
- Burndown rates come from section (b) of `references/REFERENCE.md`, read from the model cards
  and the How tokens are counted page on 2026-12-12, and the answer gives that date. For a model
  that section does not list, Ops Agent reads the model's card or asks for its rate.
- The per-minute reservation it gives from metrics is an estimate built from the per-request
  rule, since no metric records `max_tokens`.
- The pages it cites give the reservation for an unset `max_tokens` only on bedrock-mantle (the
  model-specific maximum). On bedrock-runtime it asks for the value the client sends.
- bedrock-mantle publishes no throttle metric; throttles there come from the application's own
  HTTP 429 counts.
- No pricing, spend or Provisioned Throughput sizing, and no sizing of a new workload's quota
  before launch.

## Agent Types

`CHAT` and `INCIDENT_RCA`.

## How to Use This Skill

### Chat

- "Our Bedrock app on Claude Sonnet 4.5 keeps getting ThrottlingException, but usage looks below
  its quota. max_tokens is 8,192 and answers are about 300 tokens."
- "EstimatedTPMQuotaUsage peaks at 40 percent of our quota and we still get throttled. Which
  number should we trust?"
- "We are throttled every afternoon on Bedrock although per-minute usage looks fine. What limit
  is it?"
- "We are throttled although usage looks below our Bedrock quota, and want a tokens-per-minute
  increase. What should we check before we file it?"

### Incident RCA

During an investigation of Bedrock throttling where usage looks below the quota, the agent
reads the token and throttle metrics for the affected model, works out the reservation against
the applied quota, checks, on bedrock-runtime, the requests-per-minute and per-day quotas, and
returns the verdict,
the figures and the fix order.

## Uploading to AWS Ops Agent

Upload a zip of `SKILL.md` and `references/`, made from inside this folder so `SKILL.md` sits at
the top of the archive:

```bash
cd skills/bedrock-below-quota-throttling-investigation
zip -r ../bedrock-below-quota-throttling-investigation.zip SKILL.md references
```

The Ops Agent User Guide ("Managing assets") limits a zip upload to 6 MB, and an import from a
GitHub repository directory to 6 MB and at most 100 files. Do not import this folder directly:
it also holds `evals/`, and committed eval results can take it past that limit. To import from a
repository, point the import at a copy that holds only `SKILL.md` and `references/`.

## Non-production disclaimer

This skill is sample code, not intended for production use without additional review and
testing. Users should validate in a non-production environment first.
