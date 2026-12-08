# AWS S3 Exposure Review Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to review Amazon S3 bucket exposure and hardening and return prioritized findings without reading any object data.

## Purpose

Whether an S3 bucket is public depends on several layers that interact: account and bucket Block Public Access, the bucket policy, ACLs, ownership controls, and access points. Checking one layer gives a wrong answer. This skill checks each layer, separates real exposure from latent exposure and intended-public buckets, and adds basic encryption and transport checks.

## Key Capabilities

- Read account-level and bucket-level Block Public Access
- Evaluate bucket policy status and anonymous principals
- Detect AllUsers and AuthenticatedUsers ACL grants
- Separate exposed, latent, and intended-public buckets
- Check default encryption, transport security, versioning, and logging
- Match IAM Access Analyzer findings to buckets

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- Optional IAM Access Analyzer for S3 external access findings

## Limitations

- The skill reads configuration only and never lists or reads objects, so it cannot tell whether sensitive data is in a bucket
- Access point policies are only reviewed when access points are listed and readable
- Buckets that are intentionally public need an owner decision, which the skill requests rather than assumes
- The skill does not change any bucket setting

## Agent Types

- **Chat tasks** - on-demand questions about bucket exposure and configuration
- **Prevention** - recurring review of public access and hardening gaps

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-s3-exposure-review` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-s3-exposure-review.zip aws-s3-exposure-review/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Are any of my S3 buckets publicly accessible?"
- "Is Block Public Access turned on for this account?"
- "Which buckets have no default encryption?"
- "Does the policy on bucket example-reports-bucket allow anonymous access?"
- "Which buckets do not enforce HTTPS?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
