# Capacity and Cost Analysis for AI Workloads

A cost and capacity review skill for [AWS Ops Agent](https://aws.amazon.com/ops-agent/) (formerly AWS DevOps Agent) that analyzes Amazon Bedrock spend and quota headroom. It shows what drives cost by model, team or IAM caller, explains billing that doesn't add up, and recommends more cost-efficient models, pricing tiers, prompt caching and right-sized Provisioned Throughput.

The skill is read-only. It never creates, resizes or deletes a resource, and never changes a quota.
When a change is recommended, it gives you the exact command to run.

> **Please note.** This skill is sample code, not an AWS service, and carries no SLA. Figures labelled
> `(billed)` come from AWS Cost Explorer. Figures labelled `(estimated)` are calculated from token
> metrics and published prices, so they aren't your invoice. Severity response times are guidance, not
> AWS commitments. Check each recommendation against current AWS documentation before you act on it in
> a production account.

## Contents

- [Who it is for](#who-it-is-for)
- [How it works](#how-it-works)
- [Checks](#checks)
- [What every answer includes](#what-every-answer-includes)
- [How quota limits are read](#how-quota-limits-are-read)
- [Scope and related skills](#scope-and-related-skills)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Example questions](#example-questions)
- [What the output contains](#what-the-output-contains)
- [Limitations](#limitations)
- [Version history](#version-history)

## Who it is for

It's for platform, FinOps and on-call teams that run production workloads on Amazon Bedrock. These
teams need answers to questions such as "why did the bill rise this month", "is our Provisioned
Throughput idle" or "how much quota headroom do we have before we get throttled". The skill answers
with figures read from the account, so nobody has to estimate them by hand.

## How it works

AWS Ops Agent loads this skill when you ask about Bedrock cost or capacity in chat. The skill reads
data from the connected account through the agent's `use_aws` tool and returns findings with the
evidence behind each one. A full review runs in this order:

1. **Scope.** Confirms the Region, the time window, and the models and inference profiles in use.
   It states its defaults so you can correct them.
2. **Spend.** Reads billed spend per model from Cost Explorer across every service name Bedrock bills
   under, then compares it day by day with CloudWatch token counts. It lists tokens with no billed line,
   billed lines with no tokens, and days billed at $0. It doesn't explain them away.
3. **Cost checks.** Looks for output-token drift, prompt caching that is not paying off, batch
   candidates, model fit and invocation-log retention (the LLM-COST checks below).
4. **Provisioned Throughput.** Compares committed model units with observed throughput, and checks
   the model version against its end-of-life date.
5. **Quota headroom and throttling.** Reads throttles and the peak tokens per minute. When the question
   needs it, it also reads the applied quota for the exact model and the way it's called.
6. **Alarms.** Recommends CloudWatch alarms for token spend, quota use and throttling, with the source
   of each threshold.
7. **Report.** Returns the findings. For a full review, the report follows
   `assets/capacity-cost-report-template.md`.

No step can stall the review. If an API call is denied or a metric has no data, the skill records the
gap, skips only the checks that depend on it, and carries on. A partial review that lists its gaps is
a valid result.

## Checks

Each finding carries a check ID, a severity, the value observed in your account and a link to the AWS
documentation it is based on.

| Check ID | What it finds | Severity |
|---|---|---|
| LLM-PT-001 | Provisioned Throughput that is `InService` but mostly unused | HIGH |
| LLM-PT-002 | On-demand traffic held near its throttle limit with no Provisioned Throughput | MEDIUM |
| LLM-PT-003 | Provisioned Throughput on a model version near or past end of life | MEDIUM |
| LLM-COST-001 | A small number of requests produce most of the output tokens (unbounded `maxTokens`) | MEDIUM |
| LLM-COST-002 | Repeated prompt prefixes with no prompt caching, or cache writes far above cache reads | MEDIUM |
| LLM-COST-003 | Large jobs that can tolerate delay running on-demand instead of batch inference | MEDIUM |
| LLM-COST-004 | A high-cost model used for simple, high-volume tasks | MEDIUM |
| LLM-COST-005 | A cross-Region inference profile whose billed rate has not been confirmed | INFO |
| LLM-COST-006 | Invocation logs stored with no retention policy | MEDIUM |
| LLM-INV-002 | Calls to a model ID directly when a cross-Region inference profile exists for it | HIGH |
| LLM-INV-007 | Sustained throttling with no backoff retry and no inference-profile spreading | MEDIUM |

The skill raises a finding only when the data supports it. If a confirming signal is missing, for
example because invocation logging is off, it reports the finding as `INFO (unconfirmed)` and names
the missing signal.

**Severity guide.** CRITICAL: active impact or large waste, act within 24 to 48 hours. HIGH: serious
risk, act within a week. MEDIUM: gap against best practice, act within 30 days. LOW: hardening.
INFO: informational, or the confirming signal was unavailable.

## What every answer includes

- **Labelled figures.** Every dollar amount is marked `(billed)` or `(estimated)`. Billed figures
  name the Cost Explorer grouping and the service names it read. Estimated figures show the
  calculation.
- **Price sources.** Prices come from you, the AWS Price List API or the Bedrock pricing page, and the
  answer names the source. A figure with no price source is marked "unpriced". It's never guessed.
- **The time window**, with the end date stated as exclusive, so you know which days are included.
- **What wasn't checked**, and why: Regions, denied API calls, metrics with no data.
- **Commands, not changes.** Each recommended change comes as an AWS CLI command or an
  infrastructure-as-code snippet for you to review and run.
- **No account IDs or secret values** in the answer.

## How quota limits are read

Bedrock enforces token-per-minute, request-per-minute and token-per-day quotas per model, and the
applied values differ by account and Region. The Service Quotas API can't search for a quota by name.
Finding one Bedrock quota by listing them all means paging through more than 50 pages of results,
and that takes the agent over ten minutes. So, to keep answers fast and accurate, the skill:

1. **Reads the quota only when it's needed.** That's when you ask for the limit, the headroom, the
   size of an increase or a percent-of-quota alarm, or when your account shows throttles. Otherwise
   the answer says that headroom wasn't computed, and why.
2. **Uses a verified table of quota codes.** `references/quota-codes.md` holds 133 codes for 46 model
   families, each checked against Service Quotas on 2026-11-23. The skill takes the code for your
   model and the way you call it (direct, cross-Region or global inference profile), reads the applied
   value with a single `GetServiceQuota` call, and checks that the returned quota name matches your
   model before using it. Values are always read from your account, never taken from the table or
   from documentation.
3. **Asks you for the code when the model isn't in the table.** The skill answers with your throttle
   data and peak usage first. Then it names the exact quota it needs, for example "Cross-region model
   inference tokens per minute for Anthropic Claude Sonnet 5", and tells you where to find the code.
   You can search for that name in the console under Service Quotas, Amazon Bedrock, or run the AWS
   CLI command it gives you. It lists every quota only if you ask it to.

The skill shows quotas in a table:

| Quota name | Code | Applied value | Adjustable |
|---|---|---|---|
| Cross-region model inference tokens per minute for Anthropic Claude Sonnet 5 | L-D4FBCF4E | `<value in your account>` | `<Yes or No>` |

Utilization is your peak `EstimatedTPMQuotaUsage` divided by the applied quota. Remaining headroom is
the applied quota minus that peak, or 1 minus utilization as a percentage. The answer states the
statistic, period and window it used.

## Scope and related skills

This skill covers Bedrock spend, Provisioned Throughput, quotas, throttling capacity and the cost of
invocation-log storage. Questions outside that scope belong to these skills. Related skills are optional: when one is installed this skill uses it for that part, otherwise it runs a short fallback check and recommends installing it.

| Question | Skill |
|---|---|
| Bedrock configuration, invocation logging setup, IAM scope of `InvokeModel`, knowledge bases and RAG | `opsai-bedrock-review` |
| Guardrails configuration (Guardrail spend stays with this skill) | `opsai-bedrock-security` |
| Bedrock Agents and AgentCore | `opsai-bedrock-agentcore` |
| SageMaker endpoints, batch and endpoint cost | `opsai-sagemaker-inference` |
| SageMaker training and model registry | `opsai-sagemaker-training` |
| Throttling or errors happening right now | `opsai-incident-triage` |
| Model quality after a model change | `opsai-ml-eval-check` |
| Price quotes for future usage | [AWS Pricing Calculator](https://calculator.aws/) |

## Prerequisites

**Account setup**

- An Agent Space in AWS Ops Agent with the `use_aws` tool enabled.
- AWS Cost Explorer enabled in the account. If you enabled it recently, allow up to 24 hours before
  cost data shows up. Without Cost Explorer the skill still runs, and reports spend as
  `(estimated)` from token metrics.
- Optional: Bedrock model invocation logging. When it's on, the skill uses the log data to confirm
  LLM-COST-001 and LLM-COST-002. When it's off, it reports those checks as unconfirmed.

**IAM permissions**

The agent role needs these read-only actions in each account and Region you want reviewed:

| Service | Actions | Used for |
|---|---|---|
| Amazon Bedrock | `bedrock:ListFoundationModels`, `bedrock:GetFoundationModel`, `bedrock:ListInferenceProfiles`, `bedrock:GetInferenceProfile`, `bedrock:ListProvisionedModelThroughputs`, `bedrock:GetProvisionedModelThroughput`, `bedrock:GetModelInvocationLoggingConfiguration` | Models, profiles, Provisioned Throughput, log destination |
| AWS Cost Explorer | `ce:GetCostAndUsage`, `ce:GetDimensionValues` | Billed spend per model |
| AWS Price List | `pricing:GetProducts` | Per-token prices for estimates |
| Service Quotas | `servicequotas:GetServiceQuota`, `servicequotas:ListServiceQuotas`, `servicequotas:ListRequestedServiceQuotaChangeHistory` | Applied quotas and headroom |
| Amazon CloudWatch | `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`, `cloudwatch:ListMetrics` | Token counts, throttles, quota usage |
| Amazon CloudWatch Logs | `logs:DescribeLogGroups`, `logs:StartQuery`, `logs:GetQueryResults` | Log retention, output-token and cache analysis |
| Amazon S3 | `s3:GetLifecycleConfiguration` | Retention of an S3 log destination, if one is configured |

The default AWS Ops Agent policy, `AIDevOpsAgentAccessPolicy`, grants every action above except
`pricing:GetProducts`. The `EnableOpsaiCapacityCost` parameter of the
[`devops-agent-skill-policies`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/README.md)
CloudFormation template adds it. It's a metadata read: the Price List API returns published prices,
not account data. The parameter also adds the `bedrock-agentcore` runtime and gateway list/get reads,
which only the AgentCore hand-off uses. Without it, the skill reads prices from the Bedrock pricing
page. If it can't read that page either, it marks the affected figures "unpriced:
pricing:GetProducts denied". Every other check runs unchanged.

The skill needs no write permissions. If a call is denied, the skill names the API, skips only the checks
that need it and lists the gap in the answer.

## Installation

Build the archive so that `SKILL.md` sits at the root of the zip:

```bash
cd skills/opsai-capacity-cost && zip -r ../opsai-capacity-cost.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

The archive contains `SKILL.md`, `references/` and `assets/`. In the Agent Space console, open
**Skills**, choose **Import skill** and upload the archive.

> **Set the Agent Type to "All agents".** A custom agent such as `opsai-agent` can load a skill only
> when it's registered for all agents. Register it under any narrower type and the custom agent can't
> see it.

Don't upload with `devops-agent skills upload-skill`. That command creates a new asset on every run
instead of a new version, and you end up with two active copies of the same skill.

## Example questions

- "Why is our Bedrock bill so high this month, and which model is driving it?" Billed spend per model,
  compared day by day with token counts.
- "Some tokens show in CloudWatch but cost $0 in Cost Explorer. Why?" The days and quantities
  affected, and where to confirm the reason in the billing console.
- "We bought Provisioned Throughput. Is it being used?" Committed model units against observed
  throughput (LLM-PT-001), and the steps to stop paying for an idle commitment.
- "Should this nightly summarization job move to batch inference?" A batch against on-demand
  comparison (LLM-COST-003).
- "Can a smaller model handle our classification traffic?" A what-if cost comparison (LLM-COST-004),
  with a quality evaluation required before switching.
- "Is prompt caching paying off?" Cache reads against cache writes per model (LLM-COST-002).
- "What is our tokens-per-minute limit for Claude Sonnet 5, and how close are we to it?" The applied
  quota, your peak usage and the headroom.
- "Our invocation logs keep growing. What does that cost us?" The log group's retention setting
  (LLM-COST-006) and the command to set one.
- "How should we alarm on token spend and quota?" Recommended alarms with their thresholds and the
  source of each.

## What the output contains

A quota-headroom answer has:

- **The quota table**: quota name, code, applied value and whether it's adjustable.
- **Peak utilization**: the peak `EstimatedTPMQuotaUsage`, with its timestamp, divided by the quota.
- **Remaining headroom**: the quota minus the peak, in tokens per minute and as a percentage.
- **Caveats**: the metric is an approximation, and what wasn't checked.

### Example output

A quota-headroom question produces an answer along these lines (values illustrative):

```text
Your applied quota is <quota> tokens per minute. Your 15-day peak used <utilization>% of it, leaving
<remaining> tokens per minute (<100 − utilization>%) of headroom.

| Quota name                                                 | Code         | Applied value | Adjustable |
|------------------------------------------------------------|--------------|---------------|------------|
| Cross-region model inference tokens per minute for <model> | <quota-code> | <quota>       | <Yes/No>   |

Peak: <peak> tokens per minute at <timestamp> UTC (EstimatedTPMQuotaUsage, Sum, 60 seconds).
Utilization: <peak> ÷ <quota> = <utilization>%. Remaining headroom: <quota> − <peak> = <remaining>.

Caveats: EstimatedTPMQuotaUsage is an approximation and leaves out the up-front reservation of
input tokens plus max_tokens. Not checked: <for example, throttle counts>.
```

A full review uses `assets/capacity-cost-report-template.md`.

## Limitations

- **Connected account only.** The skill reads the account and Regions the Agent Space is connected
  to. Cost Explorer is account-wide. Metrics, quotas and Provisioned Throughput are read per Region.
- **Billing lag.** Cost Explorer data can lag by up to 24 hours. The skill reports the current day as "not
  billed yet", and the previous day may be incomplete.
- **Cross-Region inference.** Traffic sent through a `us.`, `eu.` or `global.` inference profile is
  billed and metered in the Region the request was sent from, not where it was served.
- **Quota usage is approximate.** `EstimatedTPMQuotaUsage` is an estimate published by Bedrock.
  For some models, output tokens count against the quota at a higher weight than input tokens. The
  skill reports the weight it measures.
- **Per-team spend.** Billing splits spend by team, application or caller only when you use
  application inference profiles with cost allocation tags, or IAM principal attribution in the Cost
  and Usage Report. Without them, the split is an estimate, and the skill labels it as one.
- **Newer models.** If your model isn't in the quota code table yet, you supply the quota code
  (see "How quota limits are read").

## Version History

See the `CHANGELOG.md` file in this directory.
