# Serverless Operation Review — Custom Agent

> ⚠️ **Non-Production Notice**: This custom agent is sample code, not intended for production use
> without additional review and testing. Validate in a non-production Agent Space first, and review
> the tool assignments and IAM permissions against your organization's policies.

## What It Does

Runs the [`serverless-operation-review`](../../skills/serverless-operation-review/) skill on a weekly
schedule and reports both the current posture and what changed since the previous run.

The one-off skill answers "what is wrong right now". This agent answers the questions a weekly cadence
makes possible:

- What broke, or got fixed, since last week?
- Which findings have been open for three runs and need an owner decision rather than another reminder?
- Which metrics are trending toward a threshold they have not yet crossed — error rate creeping up,
  `Duration` p99 closing on the timeout, memory utilization growing, concurrency runway shrinking?
- Did a new function arrive already non-compliant?

## Prerequisites

- An Agent Space in AWS Ops Agent (formerly AWS DevOps Agent) with custom agents enabled
- The [serverless-operation-review skill](../../skills/serverless-operation-review/) uploaded to the same Agent Space with "All agents" selected in the "Agent Type" field, so the custom agent can use it. Build the zip with the command in the skill README's upload section
- `AIDevOpsAgentAccessPolicy` covers every action the skill uses except `lambda:GetFunctionConcurrency`, `lambda:GetAccountSettings` and `lambda:GetFunction`. Add them with the `EnableServerlessOperationReview` parameter of the [skill policies template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml). Without them, the skill skips the reserved and account concurrency checks and reports the gap. For a custom, narrower role, see the permission list in the [skill README](https://github.com/aws/tools-for-devops-agent/blob/main/skills/serverless-operation-review/README.md#iam-permissions)
- A delivery destination configured for the report

## Creating the Agent

1. In the AWS Ops Agent web app, go to the "Agents" menu (on the bottom left pane)
2. Click "Create agent" (on the right side), then click "Form" (the left-most option)
3. In the "Name" field, use "serverless-operation-review"
4. Copy the content of `SYSTEM_PROMPT.md` from this directory into the "System prompt" field
5. In the "Skills" drop-down list, select "serverless-operation-review", then click "Create agent"
6. Add the `use_aws` tool: in the new custom agent's window, click "Edit", select "Chat", and type "Add the use_aws tool to this custom agent". When the chat finishes, check that `use_aws` is shown under "Tools" for the agent
7. Set the schedule to `0 7 * * 1` (Mondays at 07:00 UTC). Move it so the report lands before your weekly operations review rather than during it

## Executing the Agent

Run the agent once on demand before trusting the schedule. The first run has no previous report to compare against and says so. After that it runs on the schedule, and you can still run it on demand or from chat with a custom prompt, for example to review one Region or one tagged application. See the [Executing custom agents guide](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-executing-custom-agents.html).

Each run's report is saved on the **Artifacts** page in the AWS Ops Agent web app.

## Configuration

| Setting | Default | Notes |
|---|---|---|
| Schedule | `0 7 * * 1` | weekly; more frequent runs produce noisier deltas without much added signal |
| Scope | all configured Agent Space Regions | narrow it to the Regions that actually hold serverless workloads to cut runtime and API cost |
| Skill | `serverless-operation-review` | required |
| Tools | `use_aws` | the skill calls read-only APIs only |

To scope the agent to one application rather than a whole account, add a line to the system prompt
naming the tag or stack boundary, for example: "Restrict scope to resources tagged
`Application=checkout`."

## Sample Application for Testing

`sample-app/` contains a SAM template that deploys a deliberately misconfigured serverless workload —
one fault per check family — so you can confirm the skill and agent actually detect what they claim
to. See [`sample-app/README.md`](https://github.com/aws/tools-for-devops-agent/blob/main/custom-agents/serverless-operation-review/sample-app/README.md).

**It creates real, billable AWS resources and deliberately insecure configuration.** The two faults
that would create internet-reachable endpoints — an unauthenticated function URL and an API stage with
no authorizer — are gated behind the `SeedPublicExposureFaults` parameter, which defaults to `false`,
so a default deployment exposes nothing anonymously. Deploy only in an isolated non-production
account, and delete the stack when you are done.

## Limitations

- **Trend depth is bounded by report retention.** The agent can only diff against reports it can
  retrieve. If reports are not retained, every run behaves like a first run.
- **A weekly window can miss short incidents.** The agent reviews a 7-day metric window; a two-hour
  outage that resolved itself may not move any weekly aggregate. It complements alarms, it does not
  replace them.
- **Inherits every skill limitation** — configuration and telemetry only, estimated per-resource
  costs, sampled log analysis, no code inspection. See the
  [skill README](https://github.com/aws/tools-for-devops-agent/blob/main/skills/serverless-operation-review/README.md#limitations).
- **Read-only by design.** It will not fix anything, including findings it has reported for months.

## Version History

See [CHANGELOG.md](https://github.com/aws/tools-for-devops-agent/blob/main/custom-agents/serverless-operation-review/CHANGELOG.md).
