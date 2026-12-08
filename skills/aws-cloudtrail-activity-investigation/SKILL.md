---
name: aws-cloudtrail-activity-investigation
description: Use this skill when a user or an investigation needs to reconstruct who did
  what in an AWS account from CloudTrail. Activate on prompts such as "who
  deleted this resource", "who changed this security group", "what did this
  access key do", "show activity from this IP address", "what happened to this
  role in the last 24 hours", "was CloudTrail logging stopped", "build a
  timeline of API calls", or "trace this AssumeRole chain". Builds an evidence-
  based timeline of API activity for a principal, access key, resource, or
  source IP, flags high-risk events, and states the limits of the data source
  used.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Build an evidence-based CloudTrail timeline for a principal, access key, resource, or source IP and flag high-risk API activity.
  aws-devops-agent-skills.agent-types: "INCIDENT_RCA, INCIDENT_TRIAGE, CHAT"
  aws-devops-agent-skills.aws-services: "AWS CloudTrail, AWS IAM, Amazon CloudWatch"
  aws-devops-agent-skills.technical-domains: "Security, Operations, Governance"
---

# AWS CloudTrail activity investigation

Reconstruct who did what, when, from where, and with which credentials, using CloudTrail.

This skill uses **read-only CloudTrail, IAM, and CloudWatch Logs APIs**. It never creates, updates, stops, or deletes trails, event data stores, or log groups.

## When to use

- A user asks who made a change or deleted a resource
- An investigation needs the activity of a principal, access key, role session, resource, or source IP
- A user asks whether CloudTrail was tampered with or whether logging has gaps
- A user needs a time-ordered list of API calls around an incident

## Hard AWS constraints

1. `LookupEvents` returns **management events only**, for the **last 90 days**, from **one region per call**. S3 object-level events, Lambda invocation events, and other data events are not returned.
2. `LookupEvents` accepts **one lookup attribute per call**: `EventId`, `EventName`, `ReadOnly`, `Username`, `ResourceType`, `ResourceName`, `EventSource`, or `AccessKeyId`. Pivot on one attribute, then filter the results yourself.
3. `LookupEvents` is rate limited to about **two requests per second per account per region**. Page with the returned token, pace requests, and back off on throttling.
4. Events can arrive minutes after the call. An empty result for the last few minutes does not prove no activity.
5. Global service events, such as IAM and the global STS endpoint, are recorded in `us-east-1`. Query `us-east-1` for IAM changes even when the workload is elsewhere. Regional STS endpoints record in their own region.
6. For events older than 90 days, or for data events, the evidence must come from a trail delivering to S3 or CloudWatch Logs, or from an event data store. Use those only if they exist, and say which source was used.
7. `userIdentity.type` tells you who acted: `Root`, `IAMUser`, `AssumedRole`, `FederatedUser`, `AWSService`, and others. For an `AssumedRole`, the real actor is behind the session issuer and any source identity.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`
- Optional: a trail or event data store that covers the time range and event types you need

Load `references/event-patterns.md` for the high-risk event list and `references/lookup-recipes.md` for how to pivot.

## Procedure

### 1. Frame the question

Record the question, the subject (principal, access key, resource, or IP), the time window in UTC, and the regions in scope. If the window is older than 90 days or the subject needs data events, go to step 2 and choose a different source.

### 2. Choose the data source

- Window within 90 days and management events are enough → `LookupEvents`
- Window older than 90 days, or data events needed → look for a trail or event data store with `DescribeTrails` and, if present, query its CloudWatch Logs group with Logs Insights. If none exists, report the gap and stop
- Neither source can answer → say so and name the missing source

### 3. Verify logging coverage first

Before you rely on an empty result:

- Describe the trails and check that at least one is logging, is multi-region, and includes management events
- Look for `StopLogging`, `DeleteTrail`, `UpdateTrail`, or `PutEventSelectors` events in the window
- If coverage is missing for the window, state the gap in the output

### 4. Pivot and collect

Pick the attribute that best matches the subject:

- Person or IAM user → `Username`
- Access key → `AccessKeyId`
- Resource → `ResourceName`
- Action → `EventName`
- Service → `EventSource`
- Source IP → no direct attribute, so pivot on the principal or time window, then filter `sourceIPAddress`

Collect every page in the window. Record `eventTime`, `eventName`, `eventSource`, `awsRegion`, `userIdentity`, `sourceIPAddress`, `userAgent`, `errorCode`, and the key request parameters.

### 5. Resolve who really acted

- For `AssumedRole`, record the session issuer role and the session name
- Find the `AssumeRole`, `AssumeRoleWithSAML`, or `AssumeRoleWithWebIdentity` event that created the session and record the caller and source IP
- Repeat until you reach an IAM user, a federated identity, a service, or an external principal
- Do not stop at the role name when asked who did it

### 6. Build the timeline

- Sort by `eventTime` ascending
- List write events first, then read events, because write events change state
- Mark failed calls with `errorCode` such as `AccessDenied`. A burst of denials followed by a success is a signal worth stating
- Flag events from `references/event-patterns.md`

### 7. Conclude

State what the evidence shows, what it does not show, and which questions remain. Separate observed facts from inference.

## Output

1. Question, subject, window, regions, and data source used
2. Logging coverage result
3. Who acted, including the resolved role chain
4. Timeline table: time, actor, event, resource, source IP, result
5. High-risk events highlighted
6. Gaps and limits
7. Suggested next evidence to collect

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not invent events, principals, IP addresses, or timestamps
- Mask any secret-looking value in request or response fields
- Do not claim absence of activity from an empty result without stating coverage and delivery delay
