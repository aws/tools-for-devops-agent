# Incident Triage for AI Workloads
An incident triage skill for [AWS Ops Agent](https://aws.amazon.com/ops-agent/) (formerly AWS DevOps Agent) that works out where a failing or slow model call breaks. It covers Amazon Bedrock, SageMaker endpoints, Bedrock AgentCore and models self-hosted on EC2, ECS, EKS or Lambda. It reads the error, throttle and latency signals and rules whether the fault sits with the provider, your infrastructure or your application before it recommends any fix. Then it names the most likely cause and the next step that would confirm or fix it.

> **Non-production disclaimer.** This skill helps you triage the LLM layer of an incident on AWS.
> Its analysis is **read-only**: it returns a fault-locus ruling with the most likely cause and a
> fix or next step, and it never modifies a resource. It doesn't confirm a root cause beyond the
> evidence it can read. Treat its assessments and remediations as guidance, not guarantees. Before
> you act on a provider-side determination, confirm it with AWS Support and the AWS Health
> Dashboard. This is not an AWS-published commitment, so validate it in a non-production context
> before you rely on it in operations.

## Contents

- [What It Does](#what-it-does)
- [Prerequisites](#prerequisites)
- [Uploading to AWS Ops Agent](#uploading-to-aws-ops-agent)
- [Usage Examples](#usage-examples)
- [What the output contains](#what-the-output-contains)
- [Version History](#version-history)

## What It Does

`opsai-incident-triage` troubleshoots the model layer of a live failure on AWS. It reads the error, throttling and latency signals on the model path and works out whether the fault sits with the model provider, your infrastructure or your application. It backs each conclusion with evidence from your account.

**AWS Ops Agent** loads the skill during an investigation once the evidence shows a model call or agent loop in the failing path. The agent follows the skill's procedure for that path and combines the result with what it already knows about the workload, including its topology and recent changes. It then reports the most likely cause and the next step that confirms or fixes it.

The skill gives the agent five things:

- **A hosting binding, set before anything is measured.** The binding is `bedrock`, `sagemaker`,
  `agentcore`, `self-hosted-alb`, `self-hosted-lambda` or `third-party`. "My agent is broken" does
  not mean AgentCore. An agent loop can run in a Lambda, a container, an EC2 process, or off AWS.
  When the path can't be bound, the skill returns `locus=UNDETERMINED` and names the missing fact
  rather than guessing.
- **The classifier.** Step 0 binds. Six steps follow, in this order: provider health, server-error
  rate, blast radius, onset timing, provider-side exception signatures, and client-vs-server
  dominance. The result is a `locus` (`PROVIDER`, `INFRASTRUCTURE`, `APPLICATION` or
  `UNDETERMINED`) and a `transience` (`TRANSIENT`, `PERSISTENT` or `UNKNOWN`). The ladder rules on
  three abstract signal slots, resolved per binding, so the logic is the same on every hosting even
  though the metric names differ. This keeps the agent from telling a customer to fix their config
  when the cause is regional capacity. It also keeps it from saying "wait and retry" when their IAM
  policy is broken.
- **Request-path triage.** The path has seven stages: caller, ingress, agent loop, model endpoint,
  retrieval, tools and output filter. The skill maps each symptom to the stage to check first, and
  each stage to the skill that owns the deeper checks. Two stages name no skill on purpose. A
  self-hosted agent loop and the compute beneath it belong to the host investigation.
- **Incident signatures.** A lookup table maps each symptom to its first signal, the APIs to call,
  the likely locus and the trap to avoid. It covers `ThrottlingException`, climbing throttles,
  `InternalServerError`/5xx, `ServiceUnavailableException`, `ModelNotReadyException`,
  `ValidationException`, intermittent timeouts, empty agent responses, empty retrieval, unexplained
  latency spikes and `TimeToFirstToken` degradation. Three look-alike failures get their own decision
  trees: request-rate versus token-rate throttling, a guardrail set too tight, and service capacity
  errors versus account quota limits.
- **Telemetry readiness.** The LLM-TEL-001..008 checks decide whether triage is even possible. When
  they fail, the skill reports the missing telemetry as the reason the incident is hard to diagnose.

### When NOT to use it

The first two cases come up most often:

- **Workload discovery.** "Something in production is broken", with no component localized and no
  LLM confirmed in the failing path. That is the host investigation's phase, not a smaller version of
  this skill's job.
- **A failure with no LLM in the failing path**, however the symptom was phrased.
- The **compute beneath a self-hosted model**, such as instances, containers and cluster scheduling.
  That belongs to the host investigation, and this library has no check for it.
- Configuration **posture reviews**. Use `opsai-bedrock-review` and the other `opsai-*` skills.
- **Access-denied** diagnosis (IAM, SCP, marketplace). Use `opsai-bedrock-review`.
- **Quality regressions** and eval gating. Use `opsai-ml-eval-check`.

Related skills are optional. When one is installed, this skill uses it for that part. Otherwise it
runs a short fallback check and recommends installing it.

## Prerequisites

The agent needs read-only IAM permissions in the account and Region under investigation:

- **Bedrock (read):** `bedrock:ListFoundationModels`, `bedrock:GetFoundationModel`,
  `bedrock:GetModelInvocationLoggingConfiguration`, `bedrock:ListInferenceProfiles`,
  `bedrock:GetInferenceProfile`, `bedrock:ListProvisionedModelThroughputs`, `bedrock:GetAgent`,
  `bedrock:GetAgentAlias`, `bedrock:ListAgentAliases`, `bedrock:GetKnowledgeBase`,
  `bedrock:ListIngestionJobs`, `bedrock:GetIngestionJob`, `bedrock:GetGuardrail`,
  `bedrock:GetFoundationModelAvailability`. (`bedrock-agent` is only the CLI client name. The IAM
  prefix is `bedrock:`.)
- **CloudTrail, IAM and Organizations (read):** `cloudtrail:LookupEvents`; the caller's policy reads
  (`iam:GetRole`, `iam:ListAttachedRolePolicies`, `iam:ListRolePolicies`, `iam:GetRolePolicy`,
  `iam:GetPolicy`, `iam:GetPolicyVersion`); `organizations:ListPoliciesForTarget`,
  `organizations:DescribePolicy`.
- **CloudWatch:** `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`,
  `cloudwatch:ListMetrics`, for invocation errors, throttles, latency and `TimeToFirstToken`.
- **CloudWatch Logs:** `logs:StartQuery`, `logs:GetQueryResults`, `logs:FilterLogEvents`,
  `logs:DescribeLogGroups`, for scanning invocation logs for error patterns and `stopReason`.
- **AWS Health:** `health:DescribeEvents`, `health:DescribeAffectedEntities`, for active service
  events in the affected Region and window.

`AIDevOpsAgentAccessPolicy` grants all of these except `bedrock:GetFoundationModelAvailability` and
`bedrock:GetIngestionJob`. To add those two, set the `EnableOpsaiIncidentTriage` parameter of the [skill policies template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)
(default `true`). It also adds the `bedrock-agentcore` runtime and gateway list/get reads that the
AgentCore hand-off uses.

Without that parameter, the skill still works. It judges model access from the error text, the model
lifecycle and CloudTrail, reads ingestion state from the `ListIngestionJobs` summaries, and reports
each denied read as a disclosed gap.

Two calls are never made. `iam:SimulatePrincipalPolicy` is refused by the agent runtime even when
granted, so the skill evaluates the policy documents instead. `bedrock:ApplyGuardrail` is billable,
so the skill reads the guardrail configuration with `bedrock:GetGuardrail`.

The skill needs no write, modify or delete permissions, and uses none.

## Uploading to AWS Ops Agent

Package the skill as a zip with `SKILL.md` at the **archive root**, not nested under a folder. Zip it
from **inside** the skill directory:

```bash
cd skills/opsai-incident-triage && zip -r ../opsai-incident-triage.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

You get `skills/opsai-incident-triage.zip`, with `SKILL.md` and `references/` at the top level and
the repo-management files left out.

> **CRITICAL:** When you upload, select **All agents** as the Agent Type. The custom `opsai-agent`
> can load the skill only if it's published to all agents. If you pick a single built-in agent type,
> the custom agent won't see it.

## Usage Examples

- "We're getting intermittent `InternalServerError` from Bedrock in us-east-1. Please troubleshoot."
  The skill binds `bedrock`, runs the classifier, and checks AWS Health and the
  server-error rate across models. It returns `locus=PROVIDER transience=TRANSIENT`.
- "Throttling is spiking but our config looks right." The signature table matches climbing
  throttles, and Step 6 confirms that client errors dominate. The result is `locus=APPLICATION`,
  with `capacity-and-quota` named as the track that owns quota posture.
- "We keep getting `ThrottlingException` and retries don't help." The skill reads which applied quota
  is nearer its limit, requests per minute or tokens per minute, so the quota increase or the
  `max_tokens` change targets the limit that was hit.
- "Users get refusals but Bedrock shows no errors." The skill reads the guardrail block share against
  its baseline and the guardrail change history, and says whether the configuration is too tight or
  the guardrail is stopping abuse.
- "We get 503 `ServiceUnavailableException`, can we raise our quota?" The skill checks quota headroom
  in the same window. A 503 is service capacity, not an account quota, so it prescribes retry with
  jitter and a cross-Region inference profile instead of an increase.
- "Our agent is returning empty responses." The skill **binds first**. On `agentcore`, it resolves
  the alias to a version and checks the guardrail's `InvocationsIntervened` and `stopReason`. A
  self-hosted loop has no alias, so the loop's own logs are the source.
- "My agent on the production website is not responding." The skill won't assume a hosting. It says
  the component and the serving service have to be established first, and returns nothing
  Bedrock-shaped.
- "Our self-hosted vLLM on EKS is returning 503s." The skill binds `self-hosted-alb` and records
  provider health as `not-applicable`. It returns `locus=INFRASTRUCTURE`, not `PROVIDER`, because
  here the customer is the provider. The serving layer goes to the host investigation.
- "Latency spiked and we didn't change anything." This runs classifier Steps 3 and 4. A broad blast
  radius with an abrupt, uncorrelated onset leans `PROVIDER`.

## What the output contains

Once a model call is in the failing path, each answer has:

- **The `TRIAGE:` line**: binding, `locus`, `transience`, the deciding check-id and the rule that fired.
- **The explanation**: the most likely cause, its evidence, and what was ruled out.
- **The next step**: one action that confirms or fixes the cause.
- **`Findings` rows**: one per signal, each `measured`, `no-datapoints` or `not-queried`, with the
  window, the API, the owner and an AWS documentation link.

### Example output

A chat triage produces an answer along these lines (values illustrative):

```text
TRIAGE: binding=bedrock locus=APPLICATION transience=PERSISTENT — LLM-INV-011 — Step 6 R1: <n> client errors on <model-id>, no server errors or throttles

The calls fail because of how they're made, not because of a Bedrock fault. Since <time> UTC every
call goes to <model-id>, which supports only inference-profile invocation, so Bedrock rejects it
with ValidationException. AWS Health shows no active event.

Next step: change the model ID in the calling code to the inference profile <profile-id>, then send
one test call.

Findings
- LLM-INV-011 — measured <n> InvocationClientErrors, all on <model-id> — <start>–<end> UTC — cloudwatch:GetMetricData — owner:caller — https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
- InvocationServerErrors, InvocationThrottles — no-datapoints — <start>–<end> UTC — cloudwatch:GetMetricData — owner:n/a — https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
- Provider health — measured no active Bedrock event in <region> — <start> UTC onward — health:DescribeEvents — owner:n/a — https://docs.aws.amazon.com/health/latest/APIReference/API_DescribeEvents.html
```

A full report uses `assets/triage-report-template.md`.

## Version History

See the `CHANGELOG.md` file in this directory.
