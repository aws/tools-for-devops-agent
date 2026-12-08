# AWS WAFv2 Daily Report Skill

This skill enables AWS Ops Agent (formerly AWS DevOps Agent) to inventory WAFv2 Web ACLs and produce executive plus detailed reports from 24-hour CloudWatch metrics, recent sampled requests, and logging readiness checks.

## Purpose

Operations and security teams need a recurring WAFv2 posture view: what was allowed or blocked, which Web ACLs matter, whether logging is on, and what to fix next. Sampled requests alone cannot cover a full day, so this skill uses `AWS/WAFV2` metrics for the 24-hour window and treats samples as recent examples only.

## Key Capabilities

- Inventory CloudFront and regional WAFv2 Web ACLs
- Collect 24-hour allow/block/count/captcha/challenge metrics from CloudWatch
- Pull recent sampled requests (last ~3 hours) for active rules
- Check logging configuration and `aws-waf-logs-*` log groups
- Produce executive and detailed report artifacts

## Prerequisites

- An AWS Ops Agent space with host AWS identity (no static access keys required by this skill)
- IAM permissions in `references/iam-readonly.json`
- CloudWatch metrics enabled on Web ACLs and rules of interest
- Optional WAF logging to `aws-waf-logs-*` for full-day forensics

## Limitations

- `GetSampledRequests` retains about three hours of samples
- Empty Web ACLs on ALB may publish neither metrics nor samples
- CloudFront-scoped APIs must use `us-east-1`

## Agent Types

- **Chat tasks** — on-demand WAF reports and questions
- **Prevention** — recurring posture and observability gap reviews

When attaching this skill to the `aws-waf-daily-report` custom agent, choose **All agents** during import so the scheduled agent can load it.

## Uploading to AWS DevOps Agent

**Option A: Import from GitHub (recommended)**

If you have a GitHub connection configured in your Agent Space, import from the `skills/aws-waf-daily-report` directory. Select agent types **Chat tasks** and **Prevention** (or **All agents** for custom-agent use).

**Option B: Upload as a zip file**

```bash
cd skills
zip -r aws-waf-daily-report.zip aws-waf-daily-report/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
```

Then upload in the Skills page of the Ops Agent web app.

## Sample prompts

- "Generate the AWS WAFv2 daily report for the last 24 hours."
- "Give me an executive WAF summary and a detailed operator appendix."
- "Which Web ACL blocked the most traffic yesterday?"
- "Are WAF logs enabled for my CloudFront Web ACLs?"
- "Show recent sampled blocks for the edge-protect Web ACL."

## Related

- Custom agent: [`custom-agents/aws-waf-daily-report`](../../custom-agents/aws-waf-daily-report/)

## Disclaimer

This is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the IAM permissions in `references/iam-readonly.json` against your own security requirements before granting them.
