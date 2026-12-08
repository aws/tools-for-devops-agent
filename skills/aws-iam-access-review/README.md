# AWS IAM Access Review Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to review AWS IAM posture and return prioritized, evidence-based findings with least-privilege recommendations.

## Purpose

IAM reviews are easy to do inconsistently: it is simple to miss root checks, trust policies, or escalation paths, and equally simple to over-claim that a principal is unused. This skill gives the agent a repeatable order of checks, a severity scale, and rules about what the data can and cannot prove. It is read-only.

## Key Capabilities

- Check root user MFA and access keys
- Use the credential report for MFA, key age, and inactivity
- Find administrator and wildcard policies and list who holds them
- Identify privilege escalation permissions, including iam:PassRole
- Review role trust policies for open or weak trust
- Report unused access candidates with the evidence window
- Summarize IAM Access Analyzer findings

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- Optional IAM Access Analyzer enabled for external access and unused access findings

## Limitations

- The credential report can be several hours old
- Last-accessed data has a limited tracking period, so unused findings are candidates only
- Service control policies, permission boundaries, and resource policies may change effective access and are only checked where the host identity can read them
- The skill does not change IAM resources or apply any recommendation

## Agent Types

- **Chat tasks** - on-demand IAM questions and reviews
- **Prevention** - recurring least-privilege and credential hygiene reviews

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-iam-access-review` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-iam-access-review.zip aws-iam-access-review/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Review IAM for risky permissions and give me the top findings."
- "Which IAM users have console access without MFA?"
- "Find access keys older than 90 days."
- "Which roles can be assumed by an external account?"
- "Is the root account secured?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
