# AWS WAFv2 Daily Report — Custom Agent

## Purpose

This custom agent generates a daily AWS WAFv2 posture report (executive + detailed) for the previous 24 hours. It is intended for Ops Agent / DevOps Agent spaces where the host already has AWS access.

## Key Capabilities

- Inventories CloudFront and regional Web ACLs
- Collects 24-hour AWS/WAFV2 CloudWatch metrics
- Pulls recent sampled requests within the three-hour retention window
- Checks logging readiness for `aws-waf-logs-*` destinations
- Persists a structured report artifact

## Prerequisites

- An AWS Ops Agent (formerly AWS DevOps Agent) space
- Host AWS identity with the read-only permissions in [`skills/aws-waf-daily-report/references/iam-readonly.json`](../../skills/aws-waf-daily-report/references/iam-readonly.json)
- The [aws-waf-daily-report skill](../../skills/aws-waf-daily-report/) uploaded to your Agent Space. Important: for the skill to be used by the custom agent, choose **All agents** in the Agent Type field when importing the skill

## Creating the Agent

1. In the Ops Agent web app, go to the Agents menu
2. Click Create agent → Form
3. Name the agent `aws-waf-daily-report`
4. Paste `SYSTEM_PROMPT.md` into the System prompt field
5. Select the `aws-waf-daily-report` skill and create the agent
6. Edit the agent and add the `use_aws` tool via chat if it is not already present

## Executing the Agent

Run on demand, on a 24-hour schedule, or from chat. Follow the [Executing custom agents guide](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-executing-custom-agents.html).

Suggested schedule: once every 24 hours (for example 13:00 UTC).

## Related

- [aws-waf-daily-report skill](../../skills/aws-waf-daily-report/)

## Disclaimer

This is sample code and is not intended for production use without additional review and testing. Validate it in a non-production environment first, and review the permissions granted to the agent space against your own security requirements.
