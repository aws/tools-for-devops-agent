# AWS Systems Manager

> **Note:** This skill is sample code. It isn't intended for production use without additional review and testing. Validate it in a non-production environment first.

## Purpose

One skill for AWS Systems Manager tasks in AWS Ops Agent (formerly AWS DevOps Agent). A short description selects the skill; `SKILL.md` routes each request to one task chapter and sets the safety rules every chapter follows; the agent loads only the chapter it needs. New Systems Manager capabilities are added as chapters under `references/<capability>/`, so they share one entry point and one safety contract instead of competing as separate skills.

The skill currently covers **Automation**:

| Chapter | What it does |
|---|---|
| [Runbook discovery](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/runbook-discovery.md) | Finds an AWS-owned runbook for a symptom, resource type or finding from a catalog of the 485 AWS-owned Automation runbooks (description, required parameters and risk tier for each), confirms it in the target Region, and falls back to the account's own runbooks |
| [Execution](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/execution.md) | Prepares start commands with rate control (`MaxConcurrency`, `MaxErrors`) and an alarm that stops the run, including multi-account runs, and diagnoses executions that failed, timed out, were cancelled or are waiting for approval |
| [Hardening](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-systems-manager/references/automation/hardening.md) | Reviews a runbook's content for command injection, secret handling, parameter validation and structure problems, with each check backed by public documentation, and returns a hardened version |

## Key Capabilities

- Routes Systems Manager requests to one task chapter, with explicit handoffs between chapters
- Applies one safety contract: read-only investigation first, facts separated from hypotheses, a plan with rollback and verification before any change, explicit approval, and verification of the result
- Finds Automation runbooks by symptom or resource type, and reports each one's risk tier and the approval it needs
- Builds rate-controlled, alarm-protected start commands for a person to run, and explains execution results from their step details
- Reviews runbook content and returns a hardened document

## Prerequisites

- The skill reads with `ssm:DescribeDocument`, `ssm:GetDocument`, `ssm:ListDocuments`, `ssm:DescribeAutomationExecutions`, `ssm:DescribeAutomationStepExecutions`, `tag:GetResources`, `cloudwatch:DescribeAlarms` and `iam:GetRole`, which the [`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html) managed policy grants. No additional permissions are needed for the skill itself. The [companion review agent](https://github.com/aws/tools-for-devops-agent/tree/main/custom-agents/aws-systems-manager) optionally uses one more read-only action, `ssm:GetAutomationExecution` (not in the managed policy; grant it with the `EnableSsmAutomationExecutionRead` parameter of the [skill-policies CloudFormation template](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)), to inspect the per-location settings of multi-account executions; without it those checks are reported as Not checked.
- The person who runs the prepared commands needs `ssm:StartAutomationExecution`, `ssm:StopAutomationExecution` and `ssm:SendAutomationSignal`, and `iam:PassRole` for the runbook's assume role.
- Multi-account runs need the `AWS-SystemsManager-AutomationAdministrationRole` and `AWS-SystemsManager-AutomationExecutionRole` roles; see [Running automations in multiple AWS Regions and accounts](https://docs.aws.amazon.com/systems-manager/latest/userguide/running-automations-multiple-accounts-regions.html).

## Limitations

- Only Automation is covered today. For other Systems Manager capabilities, the skill says so and falls back to the public documentation.
- The agent doesn't start, stop or signal executions; it prepares the commands for a person to run.
- The runbook catalog reflects the AWS-owned runbooks published on 2026-11-04. Availability and versions differ by Region, so the skill confirms every runbook with a live call.
- Risk tiers come from static analysis of each runbook's steps, including the code embedded in `aws:createStack` templates. A runbook whose script lives in an attachment outside the document, or that runs shell or PowerShell commands on an instance, can't be fully inspected and is rated at least `mutating-reversible`, never `read-only`.
- The hardening review is static: it doesn't run the runbook or review the assume role's IAM policy.
- The multi-account guidance follows the Systems Manager documentation; single-account behaviour was verified in a test account.

## Agent Types

This skill is used by the following agent types:

- **On-demand** (`CHAT`) — find runbooks, prepare commands, explain executions, review runbooks
- **Incident Triage** (`INCIDENT_TRIAGE`) and **Incident RCA** (`INCIDENT_RCA`) — find diagnostic runbooks and diagnose failed executions
- **Incident Mitigation** (`INCIDENT_MITIGATION`) — prepare a safe run of a remediation runbook
- **Evaluation** (`PREVENTION`) — recommend remediation runbooks and review account-owned runbooks
- **Code Change Risk Analysis** (`RELEASE_READINESS_REVIEW`) — review runbooks that ship with a release

## Uploading to AWS Ops Agent

The skill itself needs only the `AIDevOpsAgentAccessPolicy` managed policy; see [Prerequisites](#prerequisites) for what the person who runs the prepared commands needs. You can add this skill in two ways:

| Option | Agent type | Can you edit it? | Updates |
|---|---|---|---|
| A. Skills Catalog (recommended) | **On-demand** (`CHAT`), **Incident Triage** (`INCIDENT_TRIAGE`), **Incident RCA** (`INCIDENT_RCA`), **Incident Mitigation** (`INCIDENT_MITIGATION`), **Evaluation** (`PREVENTION`), and **Code Change Risk Analysis** (`RELEASE_READINESS_REVIEW`), set by the skill | No | **Sync** on the skill's row |
| B. Zip upload | You choose at upload; **On-demand**, **Incident Triage**, **Incident RCA**, **Incident Mitigation**, **Evaluation**, and **Code Change Risk Analysis** recommended | Yes: files and agent types | Re-upload a new zip |

This skill finds, prepares, and reviews runbooks across the incident lifecycle, evaluations, and change reviews, so it targets the six agent types listed in [Agent Types](#agent-types). **Generic** would also load it for **Incident UI**, which writes the investigation summary and doesn't need it.

### Option A: Add from the Skills Catalog (recommended)

You don't need a GitHub account or a zip file. The catalog copy keeps the published name, description, files, and agent types.

1. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
2. Next to **Add skill**, choose **Browse catalog**.
3. In **Find skills**, enter `aws-systems-manager`, or filter by AWS service **AWS Systems Manager**.
4. Choose **Details** and check that the agent types listed are **On-demand**, **Incident Triage**, **Incident RCA**, **Incident Mitigation**, **Evaluation**, and **Code Change Risk Analysis**.
5. Optional: to add the skill without activating it, choose the dropdown arrow next to **Add to agent space** and set **Status** to **Inactive**.
6. Choose **Add to agent space**. When the button shows **Installed**, choose **View in Skills**.

Catalog skills don't update automatically. To get a newer version, choose **Sync** on the skill's row. Your operator role needs the `AIDevOpsOperatorAppAccessPolicy` AWS managed policy, or the catalog and asset actions listed in [Skills Catalog](https://docs.aws.amazon.com/devopsagent/latest/userguide/devops-agent-skills-skills-catalog.html).

### Option B: Upload as a zip file (customizable)

Use this option to change the skill, for example to add your organization's runbooks to `references/automation/catalog/runbook-catalog.md`, or to choose different agent types.

1. Clone the repository, make your changes under `skills/aws-systems-manager/`, and build the zip from `skills/`. Delete any old archive first so removed files don't linger in it:

   ```bash
   git clone https://github.com/aws/tools-for-devops-agent.git
   cd tools-for-devops-agent/skills
   rm -f aws-systems-manager.zip
   zip -r aws-systems-manager.zip aws-systems-manager/ \
     -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' \
        '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' \
     -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' \
        '*/CHANGELOG.md' '*/evals/*'
   unzip -l aws-systems-manager.zip | tail -1   # expect 32 files
   ```

2. Check that the zip has this structure:

   ```text
   aws-systems-manager.zip
   └── aws-systems-manager/
       ├── SKILL.md                          # required: frontmatter with name and description
       └── references/
           └── automation/
               ├── execution-multi-account.md
               ├── execution-results.md
               ├── execution.md
               ├── hardening-detection-rules.md
               ├── hardening-fix-patterns.md
               ├── hardening-report-template.md
               ├── hardening.md
               ├── runbook-discovery.md
               └── catalog/
                   └── ... 23 files
   ```

   The zip leaves out `evals/`, `.skilleval.yaml`, `CHANGELOG.md`, and `README.md`.

3. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
4. Choose **Add skill**, and then choose **Upload skill**.
5. Drag and drop `aws-systems-manager.zip`, or browse to it.
6. For **Agent Type**, clear **Generic** and select **On-demand**, **Incident Triage**, **Incident RCA**, **Incident Mitigation**, **Evaluation**, and **Code Change Risk Analysis**.
7. Review the validation results, and then choose **Upload**.

If you also added the catalog copy, delete one of them. Agents might use only one of two skills that share a name. For more information, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#uploading-a-skill).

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
