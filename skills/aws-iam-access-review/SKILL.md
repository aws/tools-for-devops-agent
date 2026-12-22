---
name: aws-iam-access-review
description: Use this skill when a user asks for a review of AWS IAM access, credential
  hygiene, or least privilege. Activate on prompts such as "review IAM for risky
  permissions", "which users have no MFA", "find old access keys", "who has
  administrator access", "is the root account secured", "find roles anyone can
  assume", "unused IAM roles and users", "privilege escalation paths",
  "iam:PassRole risk", or "IAM Access Analyzer findings". Reviews account
  settings, credential report, policies, role trust, last-used data, and Access
  Analyzer findings, and returns prioritized findings with least-privilege
  recommendations. Read-only.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Review IAM account settings, credentials, policies, role trust, and last-used data and return prioritized least-privilege findings.
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION"
  aws-devops-agent-skills.aws-services: "AWS IAM"
  aws-devops-agent-skills.technical-domains: "Security, Governance"
---

# AWS IAM access review

Review AWS IAM for credential hygiene, excessive permissions, risky trust, and unused access, and return prioritized findings.

This skill uses **read-only IAM and IAM Access Analyzer APIs**. It never creates, updates, attaches, detaches, rotates, deactivates, or deletes any IAM resource. Every fix is a recommendation for a human to approve.

## When to use

- A user asks for an IAM security or least-privilege review
- A user asks about MFA coverage, key age, root account state, or administrator access
- A user asks which roles can be assumed from outside the account
- A user asks which IAM users, roles, or permissions are unused
- A security or audit task needs an IAM posture summary

## Hard AWS constraints

1. IAM is **global**. Query it once, not per region. IAM Access Analyzer is **regional**, so list analyzers in each region you report on.
2. The **credential report** is generated on request and cached. A new one is generated at most about every four hours. It may be a few minutes old and it only covers the account where it runs.
3. The root user appears as `<root_account>` in the credential report. Root activity is always notable.
4. **Last accessed** information has a limited tracking period. A principal with no recent access recorded is not proof it never used a service, so label unused findings as candidates.
5. An IAM policy is evaluated with identity policies, resource policies, permission boundaries, session policies, and service control policies together. A policy that looks broad may be limited elsewhere, and one that looks narrow may be widened elsewhere. State this when you rate a policy.
6. Access keys are **long-term credentials**. Many security baselines expect keys to be rotated within 90 days and root access keys not to exist.
7. `GetAccountAuthorizationDetails` can return very large output. Page through it, and in a large account focus on the highest-risk principals first.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- Optional: IAM Access Analyzer enabled for external access, and for unused access if the account uses it

Load `references/risk-patterns.md` for policy and trust patterns, and `references/review-checklist.md` for thresholds and severity.

## Procedure

### 1. Account level

1. Read the account summary and the account password policy
2. Check root: MFA active, access keys present, last used
3. Report any root access key as critical, and root without MFA as critical

### 2. Credential hygiene

Generate or read the credential report, then for each user:

- Console password enabled without MFA → flag
- Active access key older than the rotation threshold → flag
- Two active keys on one user → flag
- Access key never used, or password never used, on a user older than the inactivity threshold → unused candidate

### 3. Policies

Find high-risk policies and group them by who holds them:

- Administrator access or `Action: *` with `Resource: *` → critical
- Service-wide wildcards such as `iam:*`, `s3:*`, `ec2:*` on `Resource: *` → high
- Permissions that allow privilege escalation, per `references/risk-patterns.md` → high
- Inline policies on users instead of groups or roles → low, governance finding
- For each finding, list the principals that hold the policy using the entity listing

Use the policy simulator to answer a specific question such as whether a principal can perform an action. Do not use it to make changes.

### 4. Role trust

For each role, read the trust policy:

- `Principal` of `*`, or a whole other account without conditions, → high, and critical if the role has broad permissions
- A third-party account without an external ID condition → high
- An OIDC or SAML provider with no audience or subject condition → high
- Service principals → informational

### 5. Unused access

- Use last-used data on roles and access keys, and service last-accessed data for permissions
- Report candidates for removal with the evidence window, and do not call them unused with certainty

### 6. External and unused access findings

- If an analyzer exists, list active findings and summarize by resource type and external principal
- If none exists, say that no analyzer was found in the region and recommend enabling one as a prevention step

### 7. Prioritize and recommend

Order findings critical to low using `references/review-checklist.md`. For each, give the principal, evidence, risk, and a least-privilege recommendation such as a narrower policy outline or a group-based assignment. Mark each as needing human approval.

## Output

1. Executive summary: counts by severity and the top three risks
2. Findings table: severity, principal or policy, evidence, recommendation
3. Unused access candidates with the evidence window
4. Gaps: what could not be checked, such as no analyzer or denied permissions
5. Suggested next review scope

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not print access key secrets or password hashes. Access key IDs may be shown in a masked form
- Do not invent principals, policies, or dates
- Do not claim a principal is unused with certainty
- Report denied permissions and continue with what is available
