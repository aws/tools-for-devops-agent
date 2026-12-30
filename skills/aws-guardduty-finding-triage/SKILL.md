---
name: aws-guardduty-finding-triage
description: Use this skill when a user or an investigation needs an Amazon GuardDuty
  finding triaged. Activate on prompts such as "triage this GuardDuty finding",
  "is this GuardDuty alert a real compromise", "UnauthorizedAccess:IAMUser
  finding", "InstanceCredentialExfiltration", "CryptoCurrency or Backdoor
  finding on an EC2 instance", "Policy:S3 BucketPublicAccessGranted", "high
  severity GuardDuty findings today", or "what should I contain first".
  Classifies the finding by affected resource, correlates it with CloudTrail and
  recent changes, returns a verdict of likely true positive, likely benign, or
  needs more data, and recommends a containment order for a human to approve.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Triage Amazon GuardDuty findings into likely true positive, likely benign, or needs more data with an ordered containment recommendation.
  aws-devops-agent-skills.agent-types: "INCIDENT_TRIAGE, INCIDENT_RCA, CHAT"
  aws-devops-agent-skills.aws-services: "Amazon GuardDuty, AWS CloudTrail, AWS IAM, Amazon EC2"
  aws-devops-agent-skills.technical-domains: "Security, Operations"
---

# Amazon GuardDuty finding triage

Triage one or more GuardDuty findings and return an evidence-based verdict with a containment order.

This skill uses **read-only GuardDuty, CloudTrail, IAM, EC2, and CloudWatch Logs APIs**. It never archives, suppresses, or updates findings, never creates sample findings, never changes detectors or filters, and never modifies IAM, EC2, or network resources. Containment steps are recommendations for a human to approve and run.

## When to use

- A user pastes a GuardDuty finding ID, finding type, or alert text and asks if it is real
- A user asks for the most important open findings in an account or region
- An investigation lists a GuardDuty finding as a lead and needs it validated
- A user asks what to contain first for a suspected credential or instance compromise

## Hard AWS constraints

1. GuardDuty is **regional**. A detector and its findings exist per region, so query the region named in the finding or alert, and say which regions were not checked.
2. In a multi-account setup, member-account findings are visible from the **delegated administrator** account. A member account may only see its own findings.
3. Findings use the format `ThreatPurpose:ResourceTypeAffected/ThreatFamilyName.DetectionMechanism!Artifact`. Parse the type before judging severity.
4. Severity bands: Low 1.0-3.9, Medium 4.0-6.9, High 7.0-8.9, Critical 9.0-10.0. Severity reflects the finding type, not proof of compromise.
5. A finding can be **sample** data created for testing. Check whether the finding is marked as a sample before treating it as an incident.
6. A finding can be **archived** or matched by a suppression filter. Report archived state and the filter that matched, and do not assume an archived finding is benign.
7. CloudTrail `LookupEvents` covers management events for the last 90 days only, per region, and does not include S3 object-level or Lambda invoke data events. Say so when the evidence you need is a data event.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- GuardDuty enabled in the region of the finding
- Optional: CloudTrail trail delivering to CloudWatch Logs, and VPC flow logs, for deeper correlation

Load `references/finding-types.md` to map a finding type to an affected-resource class, and `references/evidence-correlation.md` for the evidence to collect per class.

## Procedure

### 1. Scope the request

- If the user gave a finding ID or type, record the detector ID, region, and finding ID
- If the user did not, list findings in the named region(s) that are not archived and have severity 7.0 or higher, newest first, and ask which to triage only when more than five are returned
- Never run the procedure against a region where GuardDuty is not enabled. Report that instead

### 2. Read the finding

Read the full finding and record: type, severity, resource type, resource identifiers, actor or remote IP details, action type, first seen, last seen, count, archived state, and sample state.

### 3. Decide whether to stop early

- Finding is a sample → report that it is test data, show its type, and stop
- Finding is archived → report who or what archived it if visible, then continue only if the user asks to re-validate
- Finding resource no longer exists → continue with CloudTrail evidence only, and say the resource is gone

### 4. Classify the affected resource

Use `references/finding-types.md` and branch on the resource class:

- **IAM user, role, or access key** → credential evidence path
- **EC2 instance or container** → workload evidence path
- **S3 bucket** → data-store path
- **Other or unknown** → report the type, collect CloudTrail evidence for the resource identifier, and mark confidence low

### 5. Correlate evidence

Follow `references/evidence-correlation.md` for the matching class. At minimum:

1. Query CloudTrail for the principal, access key ID, or resource identifier in a window from 24 hours before first seen to now
2. Check for changes that explain the behavior: recent deployments, new roles, new instances, security group edits, new access keys
3. Compare the remote IP, user agent, and region against the account's normal pattern visible in the same CloudTrail window

### 6. Choose a verdict

- **Likely true positive** → unknown actor, first-time geography or user agent, privilege or persistence changes, data access outside normal pattern, or the same indicator on more than one resource
- **Likely benign** → the activity maps to a known automation role, a documented change, a security scanner, or an expected test, and nothing else in the window is unusual
- **Needs more data** → evidence is missing or contradictory. List exactly which evidence is missing and which API or log source would supply it

State the confidence and the strongest evidence for and against the verdict.

### 7. Recommend containment

Recommend, in order, steps for a human to approve. Never run them.

- Credential suspected → deactivate or revoke the access key or session first, then review CloudTrail for what it did, then rotate and clean up
- Instance suspected → restrict the network path first, preserve a snapshot for forensics, then replace rather than repair
- Public data exposure suspected → restore block public access first, then review access logs and object-level activity

Load `references/evidence-correlation.md` for the full ordering rationale.

## Output

1. Verdict and confidence
2. Finding summary: type, severity, resource, region, first and last seen, count
3. Evidence for and evidence against
4. Gaps: what could not be checked and why
5. Ordered containment recommendation, marked as requiring human approval
6. Follow-up questions, only if the verdict is needs more data

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not invent IP addresses, principals, timestamps, or finding details; say when an API returns nothing
- Do not archive, suppress, or update findings
- Do not call the sample-findings API
- Mask any secret-looking value that appears in event details
