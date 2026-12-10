---
name: aws-config-compliance-triage
description: Use this skill when a user asks to review or prioritize AWS Config compliance
  results. Activate on prompts such as "what is non-compliant in AWS Config",
  "triage our Config rule violations", "conformance pack compliance summary",
  "which noncompliant resources matter most", "is AWS Config recording
  everything", "why is a Config rule INSUFFICIENT_DATA", "compliance across
  accounts and regions", or "what changed on this non-compliant resource".
  Checks that Config is recording, summarizes rule and conformance pack
  compliance, ranks violations by security risk, explains configuration history
  for a resource, and recommends fixes for a human to approve. Read-only.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Check AWS Config recording, summarize rule and conformance pack compliance, rank violations by risk, and recommend fixes for human approval.
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION"
  aws-devops-agent-skills.aws-services: "AWS Config"
  aws-devops-agent-skills.technical-domains: "Security, Governance"
---

# AWS Config compliance triage

Make AWS Config compliance results trustworthy and actionable: verify recording, summarize, rank by risk, and explain.

This skill uses **read-only AWS Config APIs**. It never starts remediation, never changes or deletes rules, conformance packs, recorders, or aggregators, and never triggers evaluations. Every fix is a recommendation for a human to approve.

## When to use

- A user asks what is non-compliant, or wants violations triaged
- A user asks for a conformance pack or multi-account compliance summary
- A user asks why a rule shows no data, or whether Config covers a resource type
- A user asks what changed on a resource that became non-compliant

## Hard AWS constraints

1. AWS Config is **regional**. Rules, recorders, and results exist per region. Report the regions reviewed.
2. Compliance results are only as good as **recording**. If the configuration recorder is stopped, or does not record the relevant resource types, results are stale or missing.
3. A rule's result can be `COMPLIANT`, `NON_COMPLIANT`, `NOT_APPLICABLE`, or `INSUFFICIENT_DATA`. `INSUFFICIENT_DATA` is not compliance. It usually means the rule has not evaluated, the recorder does not record the type, or there is nothing to evaluate.
4. Rules evaluate on **configuration changes**, **periodically** (every 1, 3, 6, 12, or 24 hours), or both. A periodic rule can lag the real state by up to its period.
5. An **aggregator** is required to see other accounts and regions from one place. Without one, only the current account and region are visible.
6. Compliance is per rule, per resource. A resource can pass one rule and fail another, and a conformance pack groups rules under one result.
7. Config reports configuration state, not whether traffic or data was abused. A non-compliant result is a configuration finding, not evidence of compromise.
8. An excluded or exempted resource, or a rule scoped to tags, will not appear as non-compliant. Check scope before saying a resource is covered.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- AWS Config enabled in the region, ideally with an aggregator for multi-account views

Load `references/risk-ranking.md` for rule-to-risk mapping and `references/recording-and-scope.md` for recording checks.

## Procedure

### 1. Scope

Record the region(s), the account or aggregator, and any filter the user gives, such as a rule, a pack, a resource type, or a tag. Default to the current account and region and say so.

### 2. Verify recording

Before trusting any result:

1. Read the configuration recorders and their status
2. Check the recorder is recording, records the relevant resource types, and has delivered recently
3. Check that global resource types are recorded in a region that is intended to record them
4. If recording is off or incomplete, report this first. Results below it are provisional

See `references/recording-and-scope.md`.

### 3. Summarize compliance

- List rules and their compliance, and conformance packs and their compliance
- Count `NON_COMPLIANT` by rule, by resource type, and by account and region when an aggregator is used
- List rules with `INSUFFICIENT_DATA` separately, with the likely cause from recording and evaluation mode
- Note rules with no evaluation results yet

### 4. Rank violations

Use `references/risk-ranking.md`:

- Public exposure, root or administrator credentials, and logging disabled → rank highest
- Encryption missing on data stores, and missing multi-factor authentication → high
- Hygiene and tagging rules → low

Use resource context when available: whether the resource is in production, holds data, or is internet facing.

### 5. Explain a violation

For a resource the user asks about, or for the top ranked ones:

1. Read the compliance details for the rule and the resource, including the annotation if present
2. Read the configuration history to find when it changed and which fields changed
3. If CloudTrail is available, name who made the change, or recommend a CloudTrail review of the resource when that evidence is not available

### 6. Check remediation state

Read remediation configurations and their execution status for the rules in scope. Report which rules have automatic remediation, which have manual remediation, and which have none. Never start remediation.

### 7. Recommend

For each ranked group give the rule, count, example resources, likely cause, and the recommended fix. Mark every fix as needing human approval, and note when automatic remediation exists and should be reviewed before enabling or running it.

## Output

1. Scope, regions, and recording status
2. Compliance summary with counts
3. Ranked violation groups with examples
4. Rules with no data and the likely cause
5. Explanation of requested resources, with change history
6. Remediation coverage
7. Gaps: regions or accounts not covered, denied permissions, and provisional results

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not invent rules, resources, counts, or timestamps
- Do not treat `INSUFFICIENT_DATA` as compliant
- Do not start remediation or trigger evaluations
- Say when results are provisional because recording is incomplete
