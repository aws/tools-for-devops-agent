# AWS Network Exposure Review Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to find resources reachable from the internet and to separate real exposure from rules that look open but are not reachable.

## Purpose

A security group rule that allows the world is not the same as an exposed resource, and a closed-looking group can still protect a public resource badly. Reachability needs a public address, an internet route, a permitting security group, and a permitting network ACL. This skill applies all four checks, covers databases, load balancers, and instance metadata settings, and keeps severity tied to reachability.

## Key Capabilities

- Find security group rules open to IPv4 and IPv6 anywhere
- Rate sensitive administration and database ports
- Map groups to the network interfaces and resources they protect
- Decide reachability using address, route, security group, and network ACL
- Review public databases and internet-facing load balancers
- Report IMDSv2 gaps, default group usage, and unused groups

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`

## Limitations

- The skill reviews only the regions it is asked to or reaches by confirmation
- It does not test connectivity or scan ports
- Controls outside the account, such as a network firewall or a managed edge service in front of the resource, are only included when they appear in the describe results
- The skill does not change any rule, route, or instance setting

## Agent Types

- **Chat tasks** - on-demand exposure questions
- **Prevention** - recurring network exposure review
- **Incident triage** - confirm real exposure behind a port probe or similar alert

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-network-exposure-review` directory. Select the agent types listed above.

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-network-exposure-review.zip aws-network-exposure-review/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Which security groups allow SSH from anywhere?"
- "Which of my instances are actually reachable from the internet?"
- "Are any RDS databases publicly accessible?"
- "Is IMDSv2 required on all my instances?"
- "Find unused security groups in us-east-1."

## Disclaimer

This skill is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
