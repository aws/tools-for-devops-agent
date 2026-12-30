# MediaPackage Deep Investigation (v1 and v2): AWS Ops Agent Skill

Deep investigation of AWS Elemental MediaPackage. Auto-detects v1 vs v2, then branches into version-specific diagnosis: ingest health (WebDAV credentials vs SigV4), egress error breakdown with the correct per-version dimensions, latency, CDN authorization, ForceEndpointError awareness, MQCS content quality, harvest jobs, stuck-endpoint reset assessment, and access log analysis via CloudWatch Logs Insights.

> **Non-production disclaimer.** This skill is sample code. It is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions it uses against your organization's security policies.

## Agent Types

On-demand (Chat) and Incident RCA investigations. Select the relevant agent types in the Operator Web App at upload time, or **Generic** to make the skill available to all agent types.

## Usage

Upload the skill to your Agent Space through the AWS Ops Agent (formerly AWS DevOps Agent) web app: zip this directory with `SKILL.md` at the root and select the agent types listed above (see [Creating and uploading skills](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html)). The skill triggers on symptom descriptions and questions in its domain. There is no need to name it. Example: "Players are getting 404s from our MediaPackage endpoint but ingest looks healthy."

## Prerequisites

The skill is read-only by design and never performs write operations. The managed policy [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html) already grants every MediaPackage v1 and v2 channel, endpoint, policy and harvest job read the skill runs except `mediapackagev2:GetHarvestJob` (Step 9, v2 harvest job detail); the opt-in `EnableMediaPackageInvestigate` parameter (default `true`) in [`cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml) grants that one. The template is the authoritative list of actions.

The v1 `describe-channel` response carries the ingest credentials. Every command in the skill projects that response to endpoint ids, URLs and log group names, and the agent never selects, reads or reproduces the credentials; a credential problem is diagnosed from the MediaLive side.

## Reference Files

- `references/access-log-analysis.md`
- `references/v1-health-checklist.md`
- `references/v2-health-checklist.md`
- `references/lookup-tables.md`: metric, status and field tables, loaded by the step that uses them
- `references/secondary-checks.md`: lower frequency checks, loaded on demand

## Evaluation

`evals/evals.json` holds the functional eval definitions and `evals/eval_queries.json` the trigger queries for the skill evaluation tool. Recorded results live under `evals/structure/`, `evals/best-practices/` and `evals/functional/`.

## What this adds over default agent behavior

A baseline agent conflates the two MediaPackage APIs and misreads its most common dimension trap. This skill works both v1 and v2 surfaces explicitly, knows that `StatusCodeRange` (v1) and `StatusCode` (v2) are differently named dimensions, both with range values, that silently return empty results when swapped, isolates ingest-side from egress-side failure using `IngressBytes`/`EgressRequestCount` before assigning blame, reads the `x-amzn-mediapackage-active-input` header for input failover state, and detects v2 stuck state (recommending, never performing, a customer-run reset, verified afterward via `ResetAt`).
