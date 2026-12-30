# Media Services Cost Optimization: AWS Ops Agent Skill

Cost analysis and savings recommendations for AWS Elemental Media Services pipelines: MediaConnect (flows, Router, reserved outbound bandwidth), MediaLive (input and output rates, reservations, channel class, stop scheduling, input specification right-sizing), MediaPackage v1/v2, MediaTailor (ad insertion, Channel Assembly, log sampling), and CloudFront delivery economics. Rates come from live AWS Price List data; usage is modeled from CloudWatch metrics; every recommendation is gated, carries a confidence level, and names the operator action it would become without executing it.

> **Non-production disclaimer.** This skill is sample code. It is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions it uses against your organization's security policies.

## Agent Types

On-demand (Chat). Select the relevant agent types in the Operator Web App at upload time, or **Generic** to make the skill available to all agent types.

## Usage

Upload the skill to your Agent Space through the AWS Ops Agent (formerly AWS DevOps Agent) web app: zip this directory with `SKILL.md` at the root and select the agent types listed above (see [Creating and uploading skills](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html)). The skill triggers on symptom descriptions and questions in its domain. There is no need to name it. Example: "We run six MediaLive channels around the clock. Where are we overspending and would reservations pay off?"

## Prerequisites

The skill is read-only by design and never performs write operations. The managed policy [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html) already grants the MediaLive, MediaConnect, MediaPackage v1 and v2 and CloudFront inventory, reservation and offering reads the inventory step runs. The opt-in `EnableMediaCostOptimize` parameter (default `true`) in [`cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml) adds what it lacks: `pricing:DescribeServices` and `pricing:GetProducts` (the free Price List Query API; no per-request charge), `mediaconnect:GetRouterInput` and `GetRouterOutput`, and the four MediaTailor inventory reads. Nothing under `ce:*` is granted (Cost Explorer bills per request and cannot be disabled once enabled), and no purchase, update, stop or delete action is granted; the skill maps its recommendations to those operator actions but never performs them. The template is the authoritative list of actions.

## Reference Files

- `references/pricing-data-acquisition.md`
- `references/configuration-cost-map.md`
- `references/data-transfer-map.md`
- `references/medialive-cost-levers.md`
- `references/mediaconnect-cost-levers.md`
- `references/mediapackage-cost-levers.md`
- `references/mediatailor-cost-levers.md`
- `references/cloudfront-cost-levers.md`

## Evaluation

`evals/evals.json` holds the functional eval definitions and `evals/eval_queries.json` the trigger queries for the skill evaluation tool. Recorded results live under `evals/structure/`, `evals/best-practices/` and `evals/functional/`.

## What this adds over default agent behavior

A baseline agent answers a cost question from remembered list prices and a resource count. This skill refuses to quote a rate it has not fetched and validated, knows which configuration fields select a billing tier (MediaLive `InputSpecification`, H.264 `FramerateControl`, MediaConnect protocol family, Router tier, CloudFront cache behavior split), knows which plausible levers are not levers (MediaConnect `MaxBitrate` on TS flows, MediaPackage startover window, DRM), models usage from metric presence with the estimation method stated, applies break-even gates before recommending any commitment, and keeps Cost Explorer out of the loop so the review itself costs the customer nothing.
