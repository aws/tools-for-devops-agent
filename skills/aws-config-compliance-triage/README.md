# AWS Config Compliance Triage Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to verify that AWS Config is recording, summarize rule and conformance pack compliance, and rank violations by security risk.

## Purpose

A Config compliance dashboard is easy to misread: a stopped recorder makes results stale, INSUFFICIENT_DATA looks like a pass, periodic rules lag, and without an aggregator only one account and region are visible. This skill checks recording first, separates violations from not-evaluated rules, ranks by risk, explains what changed, and reports remediation coverage without ever starting remediation.

## Key Capabilities

- Verify the configuration recorder, delivery, and resource type coverage
- Summarize rule and conformance pack compliance, including across accounts with an aggregator
- Separate NON_COMPLIANT from INSUFFICIENT_DATA and NOT_APPLICABLE
- Rank violations by security risk with a managed rule mapping
- Explain configuration history for a resource and attribute the change when CloudTrail is available
- Report remediation coverage

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- AWS Config enabled with a recorder in the region
- Optional aggregator for multi-account and multi-region views

## Limitations

- Results depend on what the recorder covers and when rules last evaluated
- Config describes configuration state, not abuse or compromise
- Without an aggregator only the current account and region are reviewed
- The skill does not start remediation, trigger evaluations, or change rules

## Agent Types

- **Chat tasks** - on-demand compliance questions
- **Prevention** - recurring compliance review and prioritization

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-config-compliance-triage` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-config-compliance-triage.zip aws-config-compliance-triage/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "What is non-compliant in AWS Config right now and what matters most?"
- "Is AWS Config recording everything in us-east-1?"
- "Why does this Config rule show INSUFFICIENT_DATA?"
- "Summarize our conformance pack compliance."
- "What changed on this non-compliant security group?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
