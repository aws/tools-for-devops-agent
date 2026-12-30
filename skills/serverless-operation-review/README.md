# Serverless Operational Review (AWS Ops Agent Skill)

> ⚠️ **Non-Production Notice**: This skill is sample code, not intended for production use without additional review and testing. Validate in a non-production environment first, and review the IAM permissions below against your organization's policies before granting them.

## What It Does

Teaches AWS Ops Agent (formerly AWS DevOps Agent) to run a structured operational review of an AWS serverless workload, aligned with the AWS Well-Architected Framework and its [Serverless Applications Lens](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html), the [Lambda best practices guide](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html), and the [CloudWatch recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html) reference.

The review covers five resource families:

| Family | Resources |
|---|---|
| Compute | Lambda functions, versions, aliases, function URLs |
| Event sources | SQS, SNS, EventBridge, EventBridge Scheduler, DynamoDB Streams, Kinesis |
| API | API Gateway REST, HTTP, and WebSocket APIs and stages |
| Orchestration | Step Functions state machines |
| Data | DynamoDB tables and global secondary indexes |

It produces a shareable markdown report with findings grouped by Well-Architected pillar, each carrying a severity, the observed value as evidence, a remediation snippet, and its AWS documentation citation.

## Key Capabilities

- **Finds silent failure modes.** Asynchronous events dropped with no dead-letter queue or `OnFailure` destination, SQS visibility timeouts below the consuming function's timeout (which causes duplicate processing), poison-pill records blocking a stream shard, and stream `IteratorAge` approaching the retention window.
- **Quantifies headroom.** `Duration` p99 against the configured timeout, account concurrency against the Region quota, memory utilization from `Max Memory Used`, and DynamoDB capacity against the documented 80% threshold.
- **Turns alarm gaps into a plan.** Every missing alarm is reported with the recommended statistic, threshold, period and datapoints, plus a ready-to-run `put-metric-alarm` command.
- **Checks runtime currency against verified dates,** including which runtimes sit on Amazon Linux 2 after its end of life.
- **Reviews the invocation path, not just the function.** API Gateway stage settings, Step Functions retry, catch and timeout coverage in the state machine definition, and DynamoDB backup and capacity posture.
- **Quantifies cost waste.** Never-expire log retention, x86 functions on Graviton-eligible runtimes, over-provisioned memory, idle provisioned concurrency, and unused functions and indexes.
- **Delivers the review in one reply.** Findings are table rows with check id, severity, observed value, source API and threshold source. Delegated collection carries the check catalog, and a tool outage is reported as "nothing checked".
- **Troubleshoots one function from a symptom.** For "why is this function erroring, throttling or timing out", read-only runbooks walk errors, throttling, timeouts, VPC and network errors, cold starts and stream lag, and cite the same check ids as a full review.
- **Read-only and evidence-based.** Every finding names the value it is based on and carries a check id. Environment variables are reported by key name only, never by value.

## Prerequisites

- AWS Ops Agent with an active Agent Space.

**If your Agent Space uses the default role**, the AWS managed policy [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html) grants every action the skill uses except three Lambda reads. To add them, deploy the [skill policies template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml) with `EnableServerlessOperationReview` set to `'true'` (the default). Without them, the skill skips these checks:

| Action | What is skipped without it |
|---|---|
| `lambda:GetFunctionConcurrency` | Reserved concurrency checks (`SLS-LMB-024`, `SLS-LMB-025`, `SLS-LMB-026`) |
| `lambda:GetAccountSettings` | Account concurrency quota and code storage headroom |
| `lambda:GetFunction` | Function-level detail beyond `GetFunctionConfiguration` |

The policy also scopes `apigateway:GET` to resource paths that exclude `/usageplans` and `/account`, so the usage-plan checks and the account-level API Gateway settings (such as the CloudWatch logging role) are skipped. Every other action, including the IAM read actions and `ce:GetCostAndUsage`, is covered. When a call is denied, the skill skips that check and lists it in the report's Scope Covered section rather than failing.

**If your Agent Space uses a custom, narrower role**, grant it the actions listed below.

A denied call is not always a permissions problem. An Agent Space can return `NO_ELEVATED_ROLE_FOR_ACCOUNT` on a call the role is allowed to make. That is a platform restriction, not an IAM gap, and the skill distinguishes the two.

### IAM permissions

Lambda and event sources:

```
lambda:ListFunctions              lambda:GetFunction
lambda:GetFunctionConfiguration   lambda:GetFunctionConcurrency
lambda:GetFunctionEventInvokeConfig
lambda:GetFunctionUrlConfig       lambda:ListFunctionUrlConfigs
lambda:ListEventSourceMappings    lambda:ListProvisionedConcurrencyConfigs
lambda:ListAliases                lambda:ListVersionsByFunction
lambda:GetPolicy                  lambda:ListTags
lambda:GetAccountSettings         lambda:GetCodeSigningConfig
sqs:GetQueueAttributes            sqs:ListQueues
sns:GetTopicAttributes            sns:ListSubscriptionsByTopic
sns:GetSubscriptionAttributes
events:ListRules                  events:ListRuleNamesByTarget
events:ListTargetsByRule          events:DescribeRule
scheduler:ListSchedules           scheduler:GetSchedule
kinesis:DescribeStreamSummary     kinesis:ListStreams
```

API Gateway, Step Functions, DynamoDB:

```
apigateway:GET
states:ListStateMachines          states:DescribeStateMachine
states:ListExecutions
dynamodb:ListTables               dynamodb:DescribeTable
dynamodb:DescribeContinuousBackups
dynamodb:DescribeTimeToLive       dynamodb:ListTagsOfResource
application-autoscaling:DescribeScalableTargets
wafv2:GetWebACLForResource
```

Observability, IAM inspection, quotas, and cost:

```
cloudwatch:GetMetricData          cloudwatch:GetMetricStatistics
cloudwatch:ListMetrics            cloudwatch:DescribeAlarms
cloudwatch:DescribeAlarmsForMetric
logs:DescribeLogGroups            logs:FilterLogEvents
logs:GetLogEvents
iam:GetRole                       iam:ListAttachedRolePolicies
iam:ListRolePolicies              iam:GetRolePolicy
iam:GetPolicy                     iam:GetPolicyVersion
servicequotas:GetServiceQuota     servicequotas:ListServiceQuotas
ce:GetCostAndUsage
```

Every action is read-only. The skill never calls a mutating API.

## Limitations

**Ask for a review, not a single question.** Prompts containing "review", "audit", "assess", or "how healthy is" activate the skill. The agent already answers narrow questions like "are any runtimes deprecated?" well without it, so the skill adds least value there and most when you want the whole picture.

**A review costs more than a question.** Expect roughly two to three times the runtime and spend of asking the agent directly, because the skill collects configuration, metrics, logs, alarms, IAM and cost data before reporting. Scope it to the resources you care about, and let the budget caps apply on wide scopes.

**Configuration and telemetry only.** The skill cannot read function code, so it cannot verify idempotency, input validation, or error handling. Those appear as advisory findings naming what a human must confirm.

**Cost figures are estimates.** Cost Explorer does not break Lambda spend down per function, so per-resource costs are a proportional split and are labelled (estimated).

**Log analysis is sampled.** REPORT-line extraction uses 200 to 500 lines across the window. Enough to size memory, not an exhaustive scan.

**A 7-day window can miss** monthly batch jobs, seasonal peaks, and rare failures. Ask for a wider window when the workload is periodic.

**Runtime deprecation dates change.** The reference table is verified as of 2026-09-10. AWS states these forecast dates are subject to change, so re-check before acting on a date.

**No remediation.** The skill reports findings and provides the commands to fix them. It never changes a resource.

**Security-scoped prompts can be cut short.** A review scoped only to IAM or security posture is sometimes blocked by the hosted agent's content safety filter, which ends the response and loses the report. Run a general review instead: it includes the same security findings.

## Agent Types

| Agent type | Use |
|---|---|
| On-demand | on-demand review, targeted or account-wide, and posture reports |

For a scheduled weekly review, use the [serverless-operation-review custom agent](https://github.com/aws/tools-for-devops-agent/tree/main/custom-agents/serverless-operation-review). A custom agent can use the skill only if you select **Generic** when you upload it; see Option B below.

## Uploading to AWS Ops Agent

Grant the IAM permissions in [Prerequisites](#prerequisites) first, or add the skill as **Inactive** until it's done. You can add this skill in two ways:

| Option | Agent type | Can you edit it? | Updates |
|---|---|---|---|
| A. Skills Catalog (recommended) | **On-demand** (`CHAT`), set by the skill | No | **Sync** on the skill's row |
| B. Zip upload | You choose at upload; **On-demand** recommended | Yes: files and agent types | Re-upload a new zip |

This skill runs operational reviews when you ask for them, so target **On-demand** only. **Generic** would load it for every agent type, incident triage and RCA included, and add context those agents don't need.

The [serverless-operation-review custom agent](https://github.com/aws/tools-for-devops-agent/tree/main/custom-agents/serverless-operation-review) loads only skills that target **Generic**. To run the scheduled review, use Option B and keep **Generic** selected.

### Option A: Add from the Skills Catalog (recommended)

You don't need a GitHub account or a zip file. The catalog copy keeps the published name, description, files, and agent type.

1. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
2. Next to **Add skill**, choose **Browse catalog**.
3. In **Find skills**, enter `serverless-operation-review`, or filter by AWS service **AWS Lambda**.
4. Choose **Details** and check that the agent type is **On-demand**.
5. Optional: to add the skill without activating it, choose the dropdown arrow next to **Add to agent space** and set **Status** to **Inactive**.
6. Choose **Add to agent space**. When the button shows **Installed**, choose **View in Skills**.

Catalog skills don't update automatically. To get a newer version, choose **Sync** on the skill's row. Your operator role needs the `AIDevOpsOperatorAppAccessPolicy` AWS managed policy, or the catalog and asset actions listed in [Skills Catalog](https://docs.aws.amazon.com/devopsagent/latest/userguide/devops-agent-skills-skills-catalog.html).

### Option B: Upload as a zip file (customizable)

Use this option to change the skill, for example to change the alarm thresholds in `references/cloudwatch-alarm-reference.md`, or to choose different agent types.

1. Clone the repository, make your changes under `skills/serverless-operation-review/`, and build the zip from `skills/`. Delete any old archive first so removed files don't linger in it:

   ```bash
   git clone https://github.com/aws/tools-for-devops-agent.git
   cd tools-for-devops-agent/skills
   rm -f serverless-operation-review.zip
   zip -r serverless-operation-review.zip serverless-operation-review/ \
     -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' \
        '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' \
     -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' \
        '*/CHANGELOG.md' '*/evals/*'
   unzip -l serverless-operation-review.zip | tail -1   # expect 15 files
   ```

2. Check that the zip has this structure:

   ```text
   serverless-operation-review.zip
   └── serverless-operation-review/
       ├── SKILL.md                          # required: frontmatter with name and description
       └── references/
           ├── api-quirks.md
           ├── budget-and-cost-tables.md
           ├── checks-apigateway.md
           ├── checks-dynamodb.md
           ├── checks-event-sources.md
           ├── checks-lambda.md
           ├── checks-stepfunctions.md
           ├── cloudwatch-alarm-reference.md
           ├── collection-reference.md
           ├── delegation-and-output-shape.md
           ├── lambda-runtime-deprecations.md
           ├── lambda-troubleshooting-runbooks.md
           ├── metrics-and-logs.md
           └── report-template.md
   ```

   The zip leaves out `evals/`, `.skilleval.yaml`, `CHANGELOG.md`, and `README.md`.

3. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
4. Choose **Add skill**, and then choose **Upload skill**.
5. Drag and drop `serverless-operation-review.zip`, or browse to it.
6. For **Agent Type**, clear **Generic** and select **On-demand**.
7. Review the validation results, and then choose **Upload**.

If you also added the catalog copy, delete one of them. Agents might use only one of two skills that share a name. For more information, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#uploading-a-skill).

## How to Use This Skill

### On-demand

```
"Run a serverless operational review for us-east-1"
"Review the checkout-processor Lambda function"
"How healthy is my serverless workload?"
"Audit my Lambda functions against serverless best practices"
"Review everything tagged Application=checkout"
"Are any of my Lambda functions on deprecated runtimes?"
"Review my API Gateway APIs and Step Functions state machines in eu-west-1"
```

### Diagnostic prompts that also activate it

```
"Why are my SQS messages being processed twice?"
"My Lambda function keeps timing out, what should I check?"
"Where are my asynchronous Lambda events going?"
"My DynamoDB stream consumer is falling behind"
"Why am I seeing Lambda throttling?"
"Where is my serverless cost going?"
```

### Posture reports

```
"Assess serverless operational readiness for the payments workload"
"Produce a serverless posture report for this account"
```

## Version History

See [CHANGELOG.md](https://github.com/aws/tools-for-devops-agent/blob/main/skills/serverless-operation-review/CHANGELOG.md).
