---
name: aws-credential-exposure-response
description: Use this skill when an AWS access key, secret, or session credential may have
  been exposed or misused. Activate on prompts such as "an access key was
  committed to GitHub", "AWS notified us of exposed credentials",
  "AWS_RISK_CREDENTIALS_EXPOSED event", "AWSCompromisedKeyQuarantine policy was
  attached", "we leaked a key in a public repo or log", "what did this leaked
  key do", "how do I rotate a compromised key safely", or "we think a role
  session was stolen". Scopes the exposure, determines what the credential did,
  and gives an ordered containment, review, rotation, and cleanup plan for a
  human to approve. Investigates read-only and never changes IAM itself.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Scope an exposed AWS credential, determine what it did from CloudTrail, and give an ordered containment, rotation, and cleanup plan for human approval.
  aws-devops-agent-skills.agent-types: "INCIDENT_MITIGATION, INCIDENT_TRIAGE, CHAT"
  aws-devops-agent-skills.aws-services: "AWS IAM, AWS CloudTrail, AWS Health"
  aws-devops-agent-skills.technical-domains: "Security, Operations"
---

# AWS credential exposure response

Respond to a leaked or misused AWS credential: scope it, determine what it did, and plan containment, rotation, and cleanup.

This skill investigates with **read-only IAM, CloudTrail, and AWS Health APIs**. It never deactivates, deletes, creates, or rotates keys, never attaches or detaches policies, and never deletes resources. Every change in the plan is a recommendation for a human to approve and run.

## When to use

- A key, secret, or token was found in a repository, log, ticket, chat, image, or package
- AWS sent an exposed-credentials notice, or a quarantine policy appeared on a user
- A user suspects a role session or temporary credential was stolen
- A user asks what an exposed key did, or how to rotate safely

## Hard AWS constraints

1. Deleting the leaked code or history does **not** make the credential safe. Assume anyone who could read it has a copy until the credential is made unusable.
2. Do **deactivate** before **delete** for an access key. Deactivation stops use and is reversible, so the evidence and the key record stay available for the investigation.
3. Temporary credentials from an assumed role or an instance profile keep working until they expire. Disabling the long-term key that created a session does not end that session. Use the role's revoke-sessions mechanism, which denies sessions issued before a time.
4. CloudTrail `LookupEvents` covers management events for the last 90 days, per region, and not data events. IAM and global STS activity is recorded in `us-east-1`. Query each region where the credential could have acted.
5. Events can arrive minutes late, so recheck near the end of the investigation.
6. An AWS-applied quarantine policy on a user limits some actions but does not reverse what already happened. Do not treat it as containment complete.
7. Root user credentials exposed is the highest severity. Root access keys should not exist, and root must have MFA.
8. Look for **persistence**. An attacker with a key often creates new users, keys, roles, or trust policy changes so that rotating the original key does not remove access.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`

Load `references/response-order.md` for the ordered plan and `references/activity-review.md` for what to look for in CloudTrail.

## Procedure

### 1. Identify the credential and owner

- Get the access key ID from the user. If only a username is known, list the user's keys
- Read whether the key is active, its creation date, and its last-used time, service, and region
- Identify the owner: person, workload, or vendor. Ask the user if the owner is not clear
- If the credential is a session or role, identify the role and the session issuer instead

Mask the key ID in your output except for the last four characters. Never ask for or print the secret.

### 2. Decide urgency

- Root credential, or a key with administrator access → critical
- Key last used after the suspected exposure time, or from an unfamiliar location → treat as active compromise
- Key unused since before exposure and inactive → lower, but still proceed with rotation

### 3. Check for AWS notices

Look for AWS Health events about exposed credentials for the account, and check whether a quarantine policy is attached to the user. Report both as context. Do not treat either as complete containment.

### 4. Review what the credential did

Follow `references/activity-review.md`:

1. Query CloudTrail by the access key ID from the key's creation or the earliest suspected exposure, whichever is later, to now
2. Query each region with activity, plus `us-east-1` for IAM
3. List write events first, then reads. Flag persistence, logging tampering, data access, and compute creation
4. Record each source IP and user agent and compare with the owner's normal pattern

### 5. Look for persistence and spread

- Users, access keys, login profiles, roles, and trust policy changes created in the window
- Policies attached, versions created, or permission boundaries removed
- New resources in unfamiliar regions, especially compute
- Other credentials used from the same source IP

Report each item found, or state that none was found with the coverage you had.

### 6. Produce the ordered plan

Use `references/response-order.md`. The default order is:

1. Contain: deactivate the key, revoke role sessions where relevant
2. Preserve: keep CloudTrail evidence, record the timeline
3. Eradicate: remove persistence and unauthorized resources
4. Recover: create a replacement credential and update consumers, then delete the old key
5. Prevent: move the workload to roles or short-lived credentials, add secret scanning, and enable detection

Mark each step as needing human approval, and note the owner who must act.

### 7. Report

Summarize what is known, what is unknown, and what must be done in the next hour, the next day, and the next week.

## Output

1. Credential summary with masked ID, owner, state, and last use
2. Urgency and reason
3. AWS notices and quarantine state
4. Activity timeline and highlighted events
5. Persistence and spread findings
6. Ordered plan with owners, all marked as needing human approval
7. Gaps: regions and data events not covered, and delay in event delivery

## Constraints

- Read-only
- Do not ask the user for AWS access keys or for the secret value
- Do not print any secret value or full access key ID
- Do not invent events, principals, IP addresses, or timestamps
- Do not claim containment is complete because code was removed or a quarantine policy was attached
- Do not claim any change was made
