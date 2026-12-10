# AWS Systems Manager

> **Note:** This skill is sample code. It isn't intended for production use without additional review and testing. Validate it in a non-production environment first.

## Purpose

One skill for AWS Systems Manager tasks in AWS Ops Agent (formerly AWS DevOps Agent). A short description selects the skill; `SKILL.md` routes each request to one task chapter and sets the safety rules every chapter follows; the agent loads only the chapter it needs. New Systems Manager capabilities are added as chapters under `references/<capability>/`, so they share one entry point and one safety contract instead of competing as separate skills.

The skill currently covers **Automation**, and failure investigation across Automation, **Run Command** and **State Manager**:

| Chapter | What it does |
|---|---|
| [Runbook discovery](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/runbook-discovery.md) | Finds an AWS-owned runbook for a symptom, resource type or finding from a catalog of the 485 AWS-owned Automation runbooks (description, required parameters and risk tier for each), confirms it in the target Region, and falls back to the account's own runbooks |
| [Execution](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/execution.md) | Prepares start commands with rate control (`MaxConcurrency`, `MaxErrors`) and an alarm that stops the run, including multi-account runs, and diagnoses executions that failed, timed out, were cancelled or are waiting for approval |
| [Hardening](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/hardening.md) | Reviews a runbook's content for command injection, secret handling, parameter validation and structure problems, with each check backed by public documentation, and returns a hardened version |
| [Execution-failure investigation](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/execution-failure-investigation/investigation.md) | Investigates a Run Command command, a State Manager association or an Automation execution that failed or reported Success without doing its work, read-only and down to each node: output cut at the API limit, a partly-run tagged fleet, a child runbook behind a parent's failure, assume-role trust and permission denials (with the principal and policy type the denial names). Ends with the fix for a person to apply, with rollback and verification |

## Key Capabilities

- Routes Systems Manager requests to one task chapter, with explicit handoffs between chapters
- Applies one safety contract: read-only investigation first, facts separated from hypotheses, a plan with rollback and verification before any change, explicit approval, and verification of the result
- Finds Automation runbooks by symptom or resource type, and reports each one's risk tier and the approval it needs
- Builds rate-controlled, alarm-protected start commands for a person to run, and explains execution results from their step details
- Reviews runbook content and returns a hardened document
- Walks a failed or falsely green command, association or execution to each node and classifies every cause, labelling each proven or hypothesis; declines a wider change (an administrator policy, a higher `MaxErrors`) even when asked

## Prerequisites

- The skill reads with `ssm:DescribeDocument`, `ssm:GetDocument`, `ssm:ListDocuments`, `ssm:DescribeAutomationExecutions`, `ssm:DescribeAutomationStepExecutions`, `tag:GetResources`, `cloudwatch:DescribeAlarms` and `iam:GetRole`, and, for the execution-failure investigation, `ssm:ListCommands`, `ssm:ListCommandInvocations`, `ssm:GetCommandInvocation`, `ssm:DescribeAssociation`, `ssm:DescribeAssociationExecutions`, `ssm:DescribeAssociationExecutionTargets`, `ssm:ListDocumentVersions`, `ssm:DescribeParameters`, `ssm:DescribeInstanceInformation`, `ec2:DescribeInstances`, `ec2:DescribeRouteTables`, `ec2:DescribeVpcEndpoints`, `ec2:DescribeVpcAttribute`, `ec2:DescribeDhcpOptions`, `iam:GetRolePolicy`, `iam:ListAttachedRolePolicies`, `iam:GetPolicy`, `iam:GetPolicyVersion`, `iam:GetInstanceProfile`, `iam:GetUser`, `logs:DescribeLogStreams`, `logs:GetLogEvents`, `logs:FilterLogEvents` and `cloudtrail:LookupEvents`, which the [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html) managed policy grants. No additional permissions are needed for the skill itself. The [companion review agent](https://github.com/aws/tools-for-devops-agent/tree/main/custom-agents/aws-systems-manager) optionally uses one more read-only action, `ssm:GetAutomationExecution` (not in the managed policy; grant it with the `EnableSsmAutomationExecutionRead` parameter of the [skill-policies CloudFormation template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)), to inspect the per-location settings of multi-account executions; without it those checks are reported as Not checked.
- The person who runs the prepared commands needs `ssm:StartAutomationExecution`, `ssm:StopAutomationExecution` and `ssm:SendAutomationSignal`, and `iam:PassRole` for the runbook's assume role.
- Multi-account runs need the `AWS-SystemsManager-AutomationAdministrationRole` and `AWS-SystemsManager-AutomationExecutionRole` roles; see [Running automations in multiple AWS Regions and accounts](https://docs.aws.amazon.com/systems-manager/latest/userguide/running-automations-multiple-accounts-regions.html).

## Limitations

- Automation is covered, and Run Command and State Manager for failure investigation only. For other Systems Manager capabilities, the skill says so and falls back to the public documentation.
- The execution-failure investigation can't read in-guest state (agent log, proxy, local DNS) or command output kept only in S3; it reports them as not observable and gives the operator the commands to fetch them.
- When a State Manager association runs an old `$DEFAULT` document version, the investigation can take the node-level error that version produces as the cause and propose a fix on the node (for example creating a missing directory) instead of the version. In earlier testing of this investigation as a standalone skill, it found the version cause in 1 of 3 runs in one round and 0 of 3 in another. Check the association's `DocumentVersion` against the document's `DefaultVersion` and `LatestVersion` before acting on a node-level fix.
- The agent doesn't start, stop or signal executions; it prepares the commands for a person to run.
- The runbook catalog reflects the AWS-owned runbooks published on 2026-11-04. Availability and versions differ by Region, so the skill confirms every runbook with a live call.
- Risk tiers come from static analysis of each runbook's steps, including the code embedded in `aws:createStack` templates. A runbook whose script lives in an attachment outside the document, or that runs shell or PowerShell commands on an instance, can't be fully inspected and is rated at least `mutating-reversible`, never `read-only`.
- The hardening review is static: it doesn't run the runbook or review the assume role's IAM policy.
- The multi-account guidance follows the Systems Manager documentation; single-account behaviour was verified in a test account.

## Agent Types

This skill is used by the following agent types:

- **Chat tasks** (`CHAT`) — find runbooks, prepare commands, explain executions, review runbooks
- **Incident triage** (`INCIDENT_TRIAGE`) and **Incident RCA** (`INCIDENT_RCA`) — find diagnostic runbooks and diagnose failed executions
- **Incident mitigation** (`INCIDENT_MITIGATION`) — prepare a safe run of a remediation runbook
- **Prevention** (`PREVENTION`) — recommend remediation runbooks and review account-owned runbooks
- **Release readiness review** (`RELEASE_READINESS_REVIEW`) — review runbooks that ship with a release

## Uploading to AWS Ops Agent

To deploy this skill to your Agent Space, you can use any of three ways:

**Option A: Import from GitHub (recommended)**

If you have a [GitHub connection configured](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-cicd-pipelines-connecting-github.html) in your Agent Space, you can import this skill directly from the repository. In the Ops Agent web app, go to Settings → Add Skill → Import from repository, then point to the `skills/aws-systems-manager` directory. See [Importing a skill from a repository](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills) for full instructions.

**Option B: Upload as a zip file**

1. Zip the skill directory (only including allowed extensions):

   ```bash
   cd skills
   zip -r aws-systems-manager.zip aws-systems-manager/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
   ```

2. In the AWS Ops Agent web app, navigate to the **Skills** page.
3. Click **Add skill** → **Upload skill**.
4. Drag and drop the zip file.
5. Select the agent types: **Chat tasks**, **Incident triage**, **Incident RCA**, **Incident mitigation**, **Prevention** and **Release readiness review**.
6. Click **Upload**.

**Option C: Upload via the Asset API**

Use the AWS Ops Agent Asset API to manage the skill programmatically. Assign it to the `CHAT`, `INCIDENT_TRIAGE`, `INCIDENT_RCA`, `INCIDENT_MITIGATION`, `PREVENTION` and `RELEASE_READINESS_REVIEW` agent types. See [Managing a skill end-to-end](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-managing-assets.html#managing-a-skill-end-to-end).

## How to Use This Skill

### Demo videos

- [Demo 1: diagnosing an SSH connection timeout with an Automation runbook (3 min)](https://github.com/user-attachments/assets/c6498fe3-7811-4b54-afc5-6e3fb837352e)
- [Demo 2: reviewing and hardening an Automation runbook (3 min)](https://github.com/user-attachments/assets/dfdeaeb1-5c69-4fc9-9ab9-1bfb9bb62aae)

### Find a runbook

- "Is there an AWS runbook that can fix SSH access to my EC2 instance?"
- "Which Automation runbook should I use to block public access on an S3 bucket in us-west-2?"
- "Do we have any runbooks of our own for rotating database credentials?"

### Run and diagnose

- "Give me the command to run AWS-RestartEC2Instance on every instance tagged app=web, one at a time, stopping if the web-5xx alarm fires"
- "Why did automation execution 00000001-0000-4000-8000-000000000000 fail?"
- "My execution is stuck in Waiting. What does it need?"

### Investigate a failed command or association

- "Run Command 00000001-0000-4000-8000-000000000000 reports Success on both web nodes, but the app is still on the old build. Why?"
- "The State Manager association 00000001-0000-4000-8000-000000000000 should run our audit runbook every 30 minutes, but it never runs. Why?"
- "The Run Command command was meant for every node tagged Fleet=web, but most nodes don't have the release. What happened?"

### Review a runbook

- "Review our runbook MyOrg-RestartAppService for security issues before we share it"
- "Harden this runbook: (paste YAML)"

## Adding a chapter

To add another Systems Manager capability:

1. Add its chapters under `references/<capability>/`, each with its own checklist, self-check and report format, following the safety contract in `SKILL.md`.
2. Add one row per chapter to the routing table in `SKILL.md`, so each intent has one primary route.
3. If the description must change to select the new capability, keep it short and rerun the trigger evals, including the negative cases.
4. Add eval cases for the new chapters to `evals/evals.json`, bump the version, and add a CHANGELOG entry.

## Related

- [aws-systems-manager custom agent](https://github.com/aws/tools-for-devops-agent/tree/main/custom-agents/aws-systems-manager) — scheduled read-only review that uses this skill
- [AWS Systems Manager Automation](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-automation.html)
- [Systems Manager Automation runbook reference](https://docs.aws.amazon.com/systems-manager-automation-runbooks/latest/userguide/automation-runbook-reference.html)
- [Security best practices for Systems Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/security-best-practices.html)
