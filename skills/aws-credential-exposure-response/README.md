# AWS Credential Exposure Response Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to support the response to a leaked or misused AWS credential by scoping the exposure, reviewing what the credential did, and giving an ordered plan for a human to approve.

## Purpose

The usual mistakes in a leaked-key response are deleting the evidence, rotating before finding persistence, forgetting that role sessions outlive the key that created them, and declaring an incident closed from an incomplete CloudTrail search. This skill orders the work to avoid these, keeps the investigation read-only, and ends with an explicit statement of what was and was not covered.

## Key Capabilities

- Identify the credential, owner, state, and last use with the key ID masked
- Check for AWS exposed-credential notices and quarantine policies as context
- Review activity by access key across regions and flag persistence, privilege changes, evasion, data access, and compute
- Plan containment, preservation, eradication, recovery, and prevention in order
- Handle role sessions and instance credentials separately from long-term keys
- State coverage and delay with every conclusion

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- Optional AWS Health access for exposed-credential events

## Limitations

- The skill investigates and plans only and does not deactivate, rotate, or delete anything
- CloudTrail event history covers management events for 90 days and excludes data events
- Attribution of a source address is not attempted
- A clean search is only as good as the coverage it states

## Agent Types

- **Incident mitigation** and **Incident triage** - handle an active or suspected credential exposure
- **Chat tasks** - on-demand questions about leaked keys and safe rotation

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-credential-exposure-response` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-credential-exposure-response.zip aws-credential-exposure-response/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "An access key for the user build-bot was committed to a public repository. What do we do?"
- "AWS sent an exposed credentials notice for our account. What did the key do?"
- "How do I rotate a compromised access key safely?"
- "We think a role session from our CI role was stolen. How do we contain it?"
- "What should we check for persistence after a leaked key?"

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
