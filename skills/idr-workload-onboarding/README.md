# IDR Workload Onboarding Skill

> **Sample code — not for production use without review.** This skill is sample
> code intended to demonstrate a guided AWS Incident Detection and Response
> onboarding workflow. Validate it in a non-production environment and review it
> against your own security and operational standards before using it with
> production workloads.

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to guide an operator through onboarding
a workload to **AWS Incident Detection and Response (IDR)** — discovering the
workload's resources, assessing CloudWatch alarm coverage, selecting the correct
APM integration path, and generating the exact
[`awsidr` CLI](https://github.com/awslabs/CLI-for-AWS-Incident-Detection-and-Response)
commands the operator runs to finish onboarding.

## Purpose

IDR onboarding traditionally asks the operator to manually discover resources,
choose alarms, wire up any APM integration, and open a support case — a
multi-step project per workload. This skill front-loads the discovery and
analysis and produces ready-to-run CLI configuration, turning that project into
a guided session. The skill **prepares** the CLI; the operator runs it, and the
CLI opens the support case that registers the workload with IDR.

## Key Capabilities

- Discovers a workload's resources via tags, CloudFormation, Config, or explicit ARNs (read-only)
- Assesses existing CloudWatch alarm coverage against best-practice alarm sets and flags gaps
- Selects the correct integration path (CloudWatch direct, EventBridge SaaS partner, webhook, or SNS)
- Generates pre-filled, execution-ordered `awsidr` commands and config files
- Never mutates resources or opens a support case itself — it produces a plan the operator executes

## Prerequisites

- AWS account with **Enterprise Support (with AWS Incident Detection and Response enabled) or Unified Operations**
- Agent read permissions: `tag:GetResources`, `cloudwatch:DescribeAlarms`, and optionally `config:ListDiscoveredResources`, `cloudformation:ListStackResources`
- The operator can install and run the open-source `awsidr` CLI (`pip install awsidr`)

## Limitations

- Produces a plan and CLI configuration only — it does not create alarms, deploy stacks, or open support cases. The operator runs the `awsidr` CLI to do that.
- Alarm thresholds in the reference sets are baselines; they should be tuned to each workload's normal operating range.
- IDR itself requires an eligible AWS Support plan; the skill cannot enable IDR on an ineligible account.

## Agent Types

- **Chat** — conversational, guided workload onboarding.

## Uploading to AWS Ops Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import this skill
directly from the repository: **Settings → Add Skill → Import from repository**,
pointing to the `skills/idr-workload-onboarding` directory.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r idr-workload-onboarding.zip idr-workload-onboarding/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then in the Ops Agent web app: **Skills → Add skill → Upload skill**, drop
the zip, select the **Chat** agent type, and click **Upload**.

## How to Use This Skill

### Chat

- "Onboard my `payments` workload to IDR."
- "We just enabled Unified Operations — walk me through turning on proactive incident detection for our production API."
- "Which CloudWatch alarms do I need for IDR on this RDS + ALB workload, and where are my gaps?"
- "We use Datadog — how do I connect it to IDR?"
- "Generate the `awsidr` commands to register this workload and ingest my existing alarms."

## Related

- [awsidr CLI](https://github.com/awslabs/CLI-for-AWS-Incident-Detection-and-Response) — the open-source CLI this skill pre-fills
