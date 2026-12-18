# CloudWatch Alarm Recommendations Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to review which Amazon CloudWatch alarms a workload should have, compare them with the alarms that exist, and return a prioritised coverage report with alarm definitions for an operator to review.

> **Disclaimer:** This skill is sample code, not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the alarm definitions it produces before acting on them.

## Purpose

The skill teaches AWS Ops Agent to review a workload's CloudWatch alarm coverage against the [AWS recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) reference, filtered through the workload's actual architecture, and to return a prioritised coverage report with a deployable definition for every alarm it recommends.

Most alarm coverage gaps are found during an incident, when the thing that broke turns out to have had no alarm on it. This skill closes that loop ahead of time. Given a tag, a CloudFormation stack, or a set of named resources, it discovers the resources, works out how they connect, inventories the alarms that already exist, compares them against AWS's published recommendations, and reports what is missing in order of blast radius: unalarmed production entry points first, then the request path, then async pipelines, then misconfigured alarms, then non-production and unattached resources.

What separates it from a per-resource checklist is that recommendations are filtered through the topology. Several AWS recommendations are conditional, and some AWS explicitly advises *against* in particular configurations. A checklist recommends all of these; the skill suppresses them and names the rule:

| Recommendation a checklist would make | Why the skill suppresses it |
|---|---|
| ECS cluster `CPUReservation` / `MemoryReservation` | AWS does not recommend them when a capacity provider manages scaling |
| RDS `FreeStorageSpace` | Not recommended when storage auto scaling is enabled |
| Site-to-Site VPN `TunnelState` | Always in ALARM on a single-tunnel VPN; recommending it produces a permanently firing alarm |
| API Gateway `Count` traffic-drop alarm | Not recommended for APIs without predictable, consistent traffic |
| DynamoDB provisioned-capacity utilisation | Meaningless on an on-demand table, where the metric sits near zero permanently |

The report is a ten-section document with a fixed structure, so it can be read by an operator or parsed by a script: scope statement, summary, architecture as understood, prioritised gaps, composite alarm recommendations, existing alarms with drift, suppressed recommendations, prerequisites to enable, deployable definitions, and open questions.

## Key Capabilities

- **Scopes the workload before anything else.** Tag key and value, CloudFormation stack, explicit resource names, or an account sweep with the grouping loss called out. Every report opens with what was scanned and what was excluded, so a "no gaps" result cannot be mistaken for account-wide coverage.
- **Maps the topology and classifies each resource by tier.** Load balancer to target group to service to data store, Lambda event sources, API Gateway integrations, CloudFront origins, SNS subscribers, queue dead-letter queues. Entry point, request-path compute, request-path data, async pipeline, shared infrastructure, unattached.
- **Compares against AWS published recommendations** for EC2, Auto Scaling, ECS (base and Container Insights), EKS, Lambda, RDS, Aurora, DynamoDB, ElastiCache, EBS, EFS, S3, API Gateway, CloudFront, ACM, Route 53, NAT Gateway, Site-to-Site VPN, SQS, SNS, EventBridge Scheduler and Kinesis Data Streams, and against each service's own monitoring documentation for ALB, NLB and Step Functions. Existing alarms are matched to resources on dimensions rather than names, so a renamed alarm still counts and an alarm on the wrong dimension case does not.
- **Suppresses with a labelled reason.** AWS-stated suppressions and the skill's own judgment are labelled distinctly, because they carry different authority.
- **Distinguishes a disabled feature from an idle or degraded resource.** An empty ALB target group, a stopped instance fleet, or an Auto Scaling group at zero capacity is reported as the finding, and the alarms that would have detected it are still recommended. Only a genuinely disabled feature (Container Insights off, no S3 request metrics filter) drops the alarm and reports the prerequisite instead.
- **Two-track thresholds.** AWS published values where they exist; otherwise a derived suggestion with its basis shown and marked *confirm before use*. Never an invented number, and never a threshold of 0 under a greater-than-or-equal operator.
- **Expands sub-resources.** Per DynamoDB global secondary index, per ALB target group, per S3 replication rule, per ACM certificate; account-scoped alarms once per Region rather than per resource.
- **Detects drift on existing alarms**, including alarms permanently in `INSUFFICIENT_DATA` that look like coverage and provide none, without flagging a null `DatapointsToAlarm` as drift.
- **Recommends one composite alarm per customer-facing entry point**, so one failure produces one page rather than one per tier, and states which alarms remain diagnostic children.
- **Checks for an outside-in signal** — a Synthetics canary or Route 53 health check — at each entry point, because a workload can pass every infrastructure metric while being unreachable, and every error-rate alarm is silent when there is no traffic.
- **Read-only by design.** It never calls `PutMetricAlarm`, `PutCompositeAlarm`, `DeleteAlarms`, `SetAlarmState`, or `DetectStackDrift` (which starts an operation and is therefore a write). Section 8 gives CloudFormation or CLI definitions for operator review; the skill deploys nothing.
- **Finishes the report before asking anything.** Questions it would otherwise stop on — is this degraded resource parked on purpose, is this idle workload still in service — go into section 9 for the operator's next message, so the review is never lost to a mid-turn question.

## Prerequisites

- An Agent Space in AWS Ops Agent, with the account that runs the workload connected as a cloud source.
- IAM permissions: the skill is read-only and needs no write permission. The AWS managed policy [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html) grants every action in the skill's Prerequisites table except one optional read, so an Agent Space that uses the default role can run a review with no extra policy.
- Optional: `lambda:GetFunctionConcurrency`, which reads a Lambda function's reserved concurrency. The managed policy does not grant it. When the call is denied, the skill recommends the account-wide `ClaimedAccountConcurrency` alarm once per account and Region, states that per-function reserved concurrency could not be read, and reports the per-function `ConcurrentExecutions` alarms as suppressed, not as unresolved. To let the skill read reserved concurrency, add that one action to the Agent Space role. The skill does not use `lambda:GetFunction` for this, because its response includes a presigned URL with temporary credentials.
- If your Agent Space uses a custom, narrower role, grant it the read-only actions in the Prerequisites table of [`SKILL.md`](https://github.com/aws/tools-for-devops-agent/blob/main/skills/cloudwatch-alarm-recommendations/SKILL.md#prerequisites).

If any other call is denied, the skill continues and records which resources it could not inspect. A partial review that states its gaps is useful; a review that silently skips resources is not.

## Limitations

**Ask for coverage, not diagnosis.** The skill answers "what alarms should exist here". It is deliberately scoped away from "why is this alarm firing" and "what is broken right now" — those belong to the agent's incident investigation, and the skill's description tells the agent not to activate for them.

**A review costs more than a question.** Expect several dozen read calls and a few minutes of runtime for a mid-sized workload, because the skill discovers resources, inventories alarms, and reads metric history before reporting. Scope it to the resources you care about rather than sweeping an account.

**One Region per run.** Alarms are Region-scoped, so multi-Region workloads need one run per Region. Route 53 metrics, CloudFront metrics, and CloudFront-attached ACM certificates exist only in `us-east-1`; a run in any other Region reports them as *not assessed* rather than as having no gaps.

**Only API-observable signals.** Anything needing host or in-cluster inspection is out of scope. For an NLB with unhealthy targets, the skill reports that targets are unhealthy but cannot say whether the process is listening on the expected port.

**Namespaces not yet encoded.** AWS publishes recommendations for ECS with Container Insights *with enhanced observability*, Cognito, PrivateLink, and S3 Object Lambda that this version does not encode. The skill flags these and links to the source rather than inventing equivalents.

**Services absent from AWS's list** — ALB, NLB, Step Functions, MSK, OpenSearch, Redshift, Amazon MQ — are covered from each service's own monitoring documentation. That is a weaker form of endorsement and the skill labels it as such.

**Derived thresholds need confirmation.** A threshold derived from 14–30 days of history reflects recent behaviour, not intent, and a workload with no recent traffic yields floors rather than tuned values. Everything derived is marked *confirm before use*.

**Alarm cost is not modelled.** Recommendations do not account for the per-alarm charge, and Container Insights is presented as a cost decision rather than a free configuration change. On large workloads, review the volume before deploying everything suggested.

**Static thresholds only.** CloudWatch metric and composite alarms; no Application Signals SLOs and no anomaly detection bands. For strongly seasonal workloads the skill flags anomaly detection as a better fit rather than recommending bands itself.

**Outside-in coverage is a judgment call.** The canary and health check recommendation is engineering reasoning, not an AWS published recommendation, and a canary carries cost. The skill labels it accordingly.

**Topology inference is best-effort.** Untagged resources, cross-account targets, and integrations pointing outside the tag scope may not resolve. Unresolved edges are reported rather than guessed.

**Runs vary.** The report structure is fixed, but two runs against the same workload can differ in emphasis and in how many derived alarms they carry. Treat the output as a review to be read, not a diff to be automated.

## Agent Types

This skill is used by the following agent types:

- **Chat tasks** (`CHAT`) — on-demand coverage review for a workload, a stack, or named resources
- **Improvement** (`PREVENTION`) — proactive monitoring gap assessment before an incident

Not intended for Incident RCA.

## Uploading to AWS Ops Agent

To deploy this skill to your Agent Space, you can use any of three ways:

**Option A: Import from GitHub (recommended)**

If you have a [GitHub connection configured](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-cicd-pipelines-connecting-github.html) in your Agent Space, you can import this skill directly from the repository. In the AWS Ops Agent web app, go to Settings → Add Skill → Import from repository, then point to the `skills/cloudwatch-alarm-recommendations` directory. See [Importing a skill from a repository](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills) for full instructions.

> **Note:** You cannot connect the `aws` GitHub organization directly because the GitHub connection setup requires admin rights on the organization. Instead, connect your personal GitHub account and select any repository from it during the connection setup. Once a GitHub connection is established, you can import skills from any public repository — including this one — even if it wasn't selected during the connection setup.

**Option B: Upload as a zip file**

1. Zip the `cloudwatch-alarm-recommendations/` directory (only including allowed extensions):

   ```bash
   cd skills
   zip -r cloudwatch-alarm-recommendations.zip cloudwatch-alarm-recommendations/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
   ```

2. In the AWS Ops Agent web app, navigate to the **Skills** page.
3. Click **Add skill** → **Upload skill**.
4. Drag and drop the `cloudwatch-alarm-recommendations.zip` file (max 6 MB).
5. Select the agent types: **Chat tasks** and **Improvement**.
6. Click **Upload**.

**Option C: Upload via the Asset API**

Use the AWS Ops Agent Asset API to programmatically manage skills — useful for CI/CD pipelines or automation workflows. Assign the skill to the `CHAT` and `PREVENTION` agent types. See [Managing a skill end-to-end](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-managing-assets.html#managing-a-skill-end-to-end) for the full API workflow.

For more details, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills) in the AWS Ops Agent User Guide.

## How to Use This Skill

Do not name the skill in your prompt. Describe what you want and let the agent activate it. Below are sample prompts for each use case.

### Coverage review

- "Review the CloudWatch alarm coverage for the workload tagged Application=checkout in us-east-1."
- "What CloudWatch alarms are we missing for our production API?"
- "Does our monitoring for the payments service follow AWS best practices?"
- "Recommend CloudWatch alarms for the resources in the CloudFormation stack checkout-prod."
- "Review the alarm coverage for the Application Load Balancer named web-alb and the Auto Scaling group named web-asg."

### Post-incident

- "We had an outage last night and no alarm fired. What should we have had?"
- "Our RDS instance filled up with no warning. What monitoring would have caught that?"

### Pre-production readiness

- "We're taking this workload to production next month. What alarms should be in place first?"
- "Recommend CloudWatch alarms for our new serverless API before we launch."

### Specific services and existing alarms

- "What should we be alarming on for our DynamoDB tables?"
- "Review alarm coverage for our ECS services behind the public load balancer."
- "Are any of our existing CloudWatch alarms misconfigured or never able to fire?"

## Related

- [msk-operations](../msk-operations/) — CloudWatch alarm design for an Amazon MSK Provisioned cluster on its own. This skill's description excludes that request; an MSK cluster found inside a wider workload review is handled by the procedure for services absent from AWS's list.
- [ecs-operation-review](../ecs-operation-review/), [rds-operation-review](../rds-operation-review/) and [aws-eks-operations-review](../aws-eks-operations-review/) — a full operations review of one service, of which monitoring is one part.
- [storage-ebs-operations](../storage-ebs-operations/) and [aws-elasticache-devops](../aws-elasticache-devops/) — investigating an Amazon EBS or Amazon ElastiCache alarm that has already fired, which this skill does not do.

## References

- [Best practice alarm recommendations for AWS services](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best-Practice-Alarms.html)
- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Using Amazon CloudWatch alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html)
- [Creating a composite alarm](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Create_Composite_Alarm.html)
- [AWS Ops Agent skills documentation](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html)
- [Agent Skills specification](https://agentskills.io/home)
