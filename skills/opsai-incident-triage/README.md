# Incident Triage for AI Workloads
An incident triage skill for [AWS Ops Agent](https://aws.amazon.com/devops-agent/) (formerly AWS DevOps Agent) that works out where a failing or slow model call breaks. It covers Amazon Bedrock, SageMaker endpoints, Bedrock AgentCore and models self-hosted on EC2, ECS, EKS or Lambda, reads the error, throttle and latency signals, and rules whether the fault sits with the provider, your infrastructure or your application before any fix is recommended. It then names the most likely cause and the next step that would confirm or fix it.

> **Non-production disclaimer.** This skill is an operational aid for triaging the LLM layer of an
> incident on AWS. It performs **read-only** analysis and returns a fault-locus ruling with the most
> likely cause and a fix or next step. It does not modify any resource, and it does not confirm a root
> cause beyond the evidence it can read. Assessments and remediations are guidance,
> not guarantees — confirm with AWS Support and the AWS Health Dashboard before acting on a
> provider-side determination. Not an AWS-published commitment. Validate in a non-production context
> before relying on it operationally.

## What It Does

`opsai-incident-triage` triages the **LLM layer** of a live failure on AWS and answers the question
customers ask during an incident — **"is this an AWS problem or mine?"** — with evidence instead of a
guess.

**It covers one layer of the investigation.** The Ops Agent's investigation discovers the workload
and holds the topology and change history. This skill is loaded once an LLM call or agent loop is
**confirmed from evidence** in the failing path, and it is the procedure the agent follows for the
model path. The agent weighs the `TRIAGE:` line with everything else it found, then concludes with
the most likely cause and the single next step that would confirm or fix it.

It provides:

- **A hosting binding, established before anything is measured.** `bedrock`, `sagemaker`,
  `agentcore`, `self-hosted-alb`, `self-hosted-lambda` or `third-party`. "My agent is broken" does
  not mean AgentCore: an agent loop runs in a Lambda, a container, an EC2 process, or off AWS. An
  unbindable path returns `locus=UNDETERMINED` and names the missing fact rather than guessing.
- **The classifier.** Step 0 binds, then a six-step decision procedure (provider health →
  server-error rate → blast radius → onset timing → provider-side exception signatures →
  client-vs-server dominance) returning `locus` — `PROVIDER`, `INFRASTRUCTURE`, `APPLICATION` or
  `UNDETERMINED` — and `transience` — `TRANSIENT`, `PERSISTENT` or `UNKNOWN`. The ladder rules on
  three abstract signal slots resolved per binding, so the logic is identical across hostings while
  the metric names are not. It stops the agent from telling a customer to fix their config when the
  cause is regional capacity, and from telling them to "wait and retry" when their IAM policy is
  broken.
- **Request-path triage.** Seven stages — caller, ingress, agent loop, model endpoint, retrieval,
  tools, output filter — with symptom → first stage, and stage → the skill that owns depth. Two
  stages deliberately name no skill here: a self-hosted agent loop and the compute beneath it are
  the host investigation's.
- **Incident signatures.** A symptom → first-signal → APIs → likely-locus → trap lookup table
  covering `ThrottlingException`, climbing throttles, `InternalServerError`/5xx,
  `ServiceUnavailableException`, `ModelNotReadyException`, `ValidationException`, intermittent
  timeouts, empty agent responses, empty retrieval, unexplained latency spikes, and
  `TimeToFirstToken` degradation.
- **Telemetry readiness.** The LLM-TEL-001..008 checks that determine whether triage is even possible.
  When they fail, their absence is reported as the reason the incident is hard to diagnose.

Every finding carries an AWS-documented `check-id`, a severity, and a citation. The skill never invents
a threshold and never mutates a resource.

### When NOT to use it

The first two fire most often:

- **Workload discovery.** "Something in production is broken", with no component localized and no
  LLM confirmed in the failing path. That is the host investigation's phase, not a smaller version of
  this skill's job.
- **A failure with no LLM in the failing path**, however the symptom was phrased.
- The **compute beneath a self-hosted model** — instances, containers, cluster scheduling → the host
  investigation. This library has no check for it.
- Configuration **posture reviews** → `opsai-bedrock-review` (+ the other `opsai-*` skills).
- **Access-denied** diagnosis (IAM/SCP/marketplace) → `opsai-bedrock-review`.
- **Quality regressions** / eval gating → `opsai-ml-eval-check`.

Related skills are optional: when one is installed this skill uses it for that part, otherwise it runs a short fallback check and recommends installing it.

## Prerequisites

Read-only IAM permissions in the account/region under investigation:

- **Bedrock (read):** `bedrock:ListFoundationModels`, `bedrock:GetFoundationModel`,
  `bedrock:GetModelInvocationLoggingConfiguration`, `bedrock:ListInferenceProfiles`,
  `bedrock:GetInferenceProfile`, `bedrock:ListProvisionedModelThroughputs`, `bedrock:GetAgent`,
  `bedrock:GetAgentAlias`, `bedrock:ListAgentAliases`, `bedrock:GetKnowledgeBase`,
  `bedrock:ListIngestionJobs`, `bedrock:GetIngestionJob`, `bedrock:GetGuardrail`,
  `bedrock:GetFoundationModelAvailability` (`bedrock-agent` is only the CLI client name; the IAM
  prefix is `bedrock:`).
- **CloudTrail, IAM and Organizations (read):** `cloudtrail:LookupEvents`; the caller's policy reads
  (`iam:GetRole`, `iam:ListAttachedRolePolicies`, `iam:ListRolePolicies`, `iam:GetRolePolicy`,
  `iam:GetPolicy`, `iam:GetPolicyVersion`); `organizations:ListPoliciesForTarget`,
  `organizations:DescribePolicy`.
- **CloudWatch:** `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics`,
  `cloudwatch:ListMetrics` (invocation errors, throttles, latency, `TimeToFirstToken`).
- **CloudWatch Logs:** `logs:StartQuery`, `logs:GetQueryResults`, `logs:FilterLogEvents`,
  `logs:DescribeLogGroups` (invocation-log error-pattern and `stopReason` scans).
- **AWS Health:** `health:DescribeEvents`, `health:DescribeAffectedEntities` (active service events
  in the affected region/window).

`AIDevOpsAgentAccessPolicy` grants all of these except `bedrock:GetFoundationModelAvailability` and
`bedrock:GetIngestionJob`. Set the `EnableOpsaiIncidentTriage` parameter of the [skill policies template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)
(default `true`) to add them, plus the `bedrock-agentcore` runtime and gateway list/get reads used for
the AgentCore hand-off. Without it the skill judges model access from the error text, model lifecycle
and CloudTrail, reads ingestion state from the `ListIngestionJobs` summaries, and reports each denied
read as a disclosed gap. It never calls `iam:SimulatePrincipalPolicy` (the agent runtime refuses it
even when granted; it evaluates the policy documents instead) or `bedrock:ApplyGuardrail` (billable;
it reads the guardrail configuration with `bedrock:GetGuardrail`).

No write, modify, or delete permissions are needed or used.

## Uploading to AWS Ops Agent

Package the skill as a zip with `SKILL.md` at the **archive root** (not nested under a folder). Zip
from **inside** the skill directory:

```bash
cd skills/opsai-incident-triage && zip -r ../opsai-incident-triage.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

This produces `skills/opsai-incident-triage.zip` containing `SKILL.md` and `references/` at the top level, with
the repo-management files excluded.

> **CRITICAL:** When uploading, select **All agents** as the Agent Type. The custom `opsai-agent` can
> only load the skill if it is published to all agents — selecting a single built-in agent type will
> prevent the custom agent from seeing it.

## Usage Examples

- "We're getting intermittent `InternalServerError` from Bedrock in us-east-1 — is this an AWS issue
  or ours?" → binds `bedrock`, runs the classifier, checks AWS Health + server-error rate across
  models, returns `locus=PROVIDER transience=TRANSIENT`.
- "Throttling is spiking but our config looks right." → signature match on climbing throttles,
  Step 6 confirms client-error dominance → `locus=APPLICATION`, names `capacity-and-quota` as the
  quota-posture owner track.
- "Our agent is returning empty responses." → **binds first.** On `agentcore`: resolve alias→version,
  check guardrail `InvocationsIntervened` and `stopReason`. On a self-hosted loop there is no alias,
  and the loop's own logs are the source.
- "My agent on the production website is not responding." → declines to assume a hosting, says the
  component and the serving service must be established first, and returns nothing Bedrock-shaped.
- "Our self-hosted vLLM on EKS is returning 503s." → binds `self-hosted-alb`, records provider health
  as `not-applicable`, returns `locus=INFRASTRUCTURE` — not `PROVIDER`, because the customer is the
  provider — and hands the serving layer to the host investigation.
- "Can I even see what my agent is doing?" → telemetry-readiness check (LLM-TEL-001, LLM-TEL-003).
- "Latency spiked and we didn't change anything." → classifier Steps 3–4; broad blast radius + abrupt
  uncorrelated onset leans `PROVIDER`.

## Example output
This is a real answer from a functional evaluation run against a connected test account, shortened
where marked. The prompt was: "Our Bedrock calls in us-east-1 are getting intermittent
ThrottlingException errors, but our quota and retry config both look correct. Are we being throttled
by our own quota or by something on the service side?" Every answer opens with the `TRIAGE:` line,
then the prose, then a `Findings` block with one line per signal.
```text
TRIAGE: binding=bedrock locus=APPLICATION transience=PERSISTENT — LLM-INV-007 (INFO) — Step 6/R1:
36 client errors, no InvocationThrottles datapoints and no server errors in this account's us-east-1
Direct answer: I can't confirm throttling in this account, from your quota or from the service side.
This account has recorded no Bedrock throttles in us-east-1.
- No throttle metric exists at all. InvocationThrottles has no datapoints and no metric stream in
  us-east-1 over the last 14 days. Every other AWS/Bedrock metric does have data.
- No ThrottlingException in the invocation logs. Invocation logging is on. The last 3 days of the
  log group hold 52 error records and none are throttles. They are ValidationException (47, across
  several models) and AccessDeniedException (10, us.amazon.nova-lite-v1:0). Those are errors in how
  your requests are built or permitted, not capacity errors.
- No sign of a service-side problem. InvocationServerErrors has no datapoints for 14 days. Health
  shows no open Bedrock event for us-east-1.
- Your quota is not under visible pressure. [...]
What this means: the ThrottlingException errors your callers see are not coming from this account's
us-east-1 Bedrock traffic. The most likely explanations are a different layer or a different place.
They could be calls from another account or Region, a different service in the path, or Bedrock
control-plane calls such as list or describe operations.
Next step: take one failing request's request ID, timestamp and caller account from your
application logs. The error message and the API name (bedrock-runtime or bedrock) show whether it's
a model-invocation throttle or a control-plane throttle. They also show which account and Region it
came from. If it came from another account, I can run the same checks there.
Findings
LLM-INV-007 (INFO) — no-datapoints (InvocationThrottles; ThrottlingException count in logs = 0) —
  2026-11-11 → 2026-11-25 (metric); last 3 days (logs) — cloudwatch:GetMetricData,
  cloudwatch:ListMetrics, logs:StartQuery — owner:capacity-and-quota —
  https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
LLM-INV-007 (INFO) — no-datapoints (InvocationServerErrors) — 2026-11-11 → 2026-11-25 —
  cloudwatch:GetMetricData — owner:host-investigation —
  https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
LLM-INV-011 (INFO) — measured 36 InvocationClientErrors in the 05:38 UTC hour; 47 ValidationException
  log records — cloudwatch:GetMetricData, logs:StartQuery — owner:caller —
  https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
LLM-INV-004 (INFO) — measured 10 AccessDeniedException on us.amazon.nova-lite-v1:0 — last 3 days —
  logs:StartQuery — owner:bedrock-configuration —
  https://docs.aws.amazon.com/bedrock/latest/userguide/monitoring-runtime-metrics.html
[...]
Boundary row (INFO) — not-queried — callers in other accounts or Regions, and non-Bedrock layers in
  the request path — owner:the application team, who hold the failing request's logs and request ID
Scope not covered: I didn't query CloudTrail for Bedrock control-plane changes. [...] I looked only
at this account's us-east-1.
```
A full report follows `assets/triage-report-template.md`.
## Version History

See the `CHANGELOG.md` file in this directory.
