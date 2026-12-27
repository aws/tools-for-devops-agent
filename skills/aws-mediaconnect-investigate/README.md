# MediaConnect Deep Investigation: AWS Ops Agent Skill

Deep, evidence-first investigation of a single AWS Elemental MediaConnect flow: source connectivity, protocol-aware packet loss (ARQ/FEC layering), TR 101 290 transport stream health, per-output delivery, content quality monitoring, entitlements, bridges/gateways, routers, and EventBridge events. MediaConnect emits no CloudWatch Logs; the skill works from CloudWatch metrics, `describe-flow` error messages, and EventBridge events, and reports explicit DATA GAPs where a signal is not observable.

> **Non-production disclaimer.** This skill is sample code. It is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions it uses against your organization's security policies.

## Agent Types

On-demand (Chat) and Incident RCA investigations. Select the relevant agent types in the Operator Web App at upload time, or **Generic** to make the skill available to all agent types.

## Usage

Upload the skill to your Agent Space through the AWS Ops Agent (formerly AWS DevOps Agent) web app: zip this directory with `SKILL.md` at the root and select the agent types listed above (see [Creating and uploading skills](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html)). The skill triggers on symptom descriptions and questions in its domain. There is no need to name it. Example: "Our MediaConnect flow is showing packet loss and the failover source didn't take over."

## Prerequisites

The skill is read-only by design and never performs write operations. The managed policy [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html) already grants every flow, bridge, entitlement, Router list, MediaLive Link device, CloudWatch metrics, CloudWatch Logs and EventBridge read the skill runs. The four MediaConnect Router `Get` reads (`mediaconnect:GetRouterInput`, `GetRouterOutput`, `GetRouterInputSourceMetadata`, `GetRouterInputThumbnail`) are not in the managed policy; the opt-in `EnableMediaConnectInvestigate` parameter (default `true`) in [`cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml) grants them. Without it the flow steps still run and the Router steps report a permission gap instead of a reading. The template is the authoritative list of actions.

## Reference Files

- `references/eventbridge-events.md`
- `references/flow-health-checklist.md`
- `references/redundancy-patterns.md`
- `references/lookup-tables.md`: metric, status and field tables, loaded by the step that uses them
- `references/secondary-checks.md`: lower frequency checks, loaded on demand

## Evaluation

`evals/evals.json` holds the functional eval definitions and `evals/eval_queries.json` the trigger queries for the skill evaluation tool. Recorded results live under `evals/structure/`, `evals/best-practices/` and `evals/functional/`.

## What this adds over default agent behavior

A baseline agent asked about flow packet loss typically lists generic CloudWatch metrics. This skill knows the transport-layer semantics the metrics encode: that `NotRecoveredPackets` (not `PacketLossPercent` alone) is the signal that loss reached the output, how recovery metrics differ across RTP-FEC, RTT-based, and Zixi protocols, how to verify source-failover and redundancy topology actually engaged, and how to distinguish network-path loss from source-side loss before recommending escalation.
