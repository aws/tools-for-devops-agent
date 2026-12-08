# AWS GuardDuty Finding Triage Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to triage Amazon GuardDuty findings and return a verdict, supporting evidence, and an ordered containment recommendation.

## Purpose

GuardDuty findings arrive with a severity number but no judgment about whether they matter in a specific account. This skill walks the agent through classifying the finding by affected resource, correlating it with CloudTrail and recent changes, and deciding between likely true positive, likely benign, and needs more data. It is read-only and never archives findings or changes resources.

## Key Capabilities

- Read GuardDuty findings in a named region, or list high-severity open findings
- Classify findings into credential, workload, data-store, and other classes
- Correlate with CloudTrail management events, IAM key details, EC2 and network configuration
- Detect sample and archived findings before escalating
- Return a verdict with confidence, evidence for and against, and gaps
- Recommend an ordered containment plan that requires human approval

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- Amazon GuardDuty enabled in the region of the finding
- Optional CloudTrail to CloudWatch Logs delivery and VPC flow logs for deeper correlation

## Limitations

- GuardDuty is regional, so each region must be checked separately
- CloudTrail event history covers management events for 90 days and excludes data events
- The skill does not archive, suppress, or update findings and does not execute containment
- A verdict is a recommendation based on available evidence, not a forensic conclusion

## Agent Types

- **Incident triage** and **Incident RCA** - validate a GuardDuty lead during an investigation
- **Chat tasks** - on-demand questions about a finding or the open high-severity list

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-guardduty-finding-triage` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-guardduty-finding-triage.zip aws-guardduty-finding-triage/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Triage GuardDuty finding abc123 in us-east-1 and tell me if it is a real compromise."
- "What are the open high severity GuardDuty findings in this account today?"
- "We got an InstanceCredentialExfiltration.OutsideAWS finding. What should we contain first?"
- "Is this CryptoCurrency finding on one of our EC2 instances a false positive?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
