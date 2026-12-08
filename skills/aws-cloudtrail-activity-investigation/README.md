# AWS CloudTrail Activity Investigation Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to reconstruct API activity from AWS CloudTrail and produce a timeline that answers who did what, when, and from where.

## Purpose

Incident and change questions usually reduce to the same task: find the right events, resolve who really acted behind a role session, and say what the data cannot show. This skill encodes the CloudTrail limits that cause wrong conclusions, including the 90-day window, management-only event history, per-region queries, one lookup attribute per call, throttling, and delivery delay.

## Key Capabilities

- Choose between event history, a CloudWatch Logs trail group, and an event data store
- Verify trail coverage and detect logging tampering before trusting an empty result
- Pivot on user, access key, resource, event name, or service
- Resolve AssumeRole chains to the real actor
- Produce a sorted timeline with write events first and failures marked
- Highlight high-risk event patterns

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- At least one logging trail for the period being investigated
- Optional trail delivery to CloudWatch Logs for older or deeper queries

## Limitations

- Event history covers management events for 90 days, per region
- Data events such as S3 object-level activity are not in event history
- Lookup is limited to one attribute per call and about two requests per second
- Events can be delayed by several minutes, so very recent activity may be missing
- The skill does not run Athena or event data store queries

## Agent Types

- **Incident RCA** and **Incident triage** - build the activity timeline behind an incident
- **Chat tasks** - on-demand questions about who changed or deleted something

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-cloudtrail-activity-investigation` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-cloudtrail-activity-investigation.zip aws-cloudtrail-activity-investigation/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Who changed the security group sg-0123456789abcdef0 in the last 24 hours?"
- "What did the access key belonging to the user build-bot do in the last 7 days?"
- "Was CloudTrail logging stopped or modified this week?"
- "Build a timeline of API calls made by the role deploy-pipeline yesterday."
- "Who deleted the S3 bucket named example-reports-bucket?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
