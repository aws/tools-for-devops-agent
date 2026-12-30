---
name: storage-s3-failure-diagnosis
description: "Run a live diagnostic on an Amazon S3 failure from the bucket's actual configuration (control-plane, read-only APIs; no posture review or audit steps) and produce a Markdown diagnosis report with self-service fixes. Use this skill instead of answering from general S3 knowledge whenever a user reports or asks about an S3 problem: 403 Access Denied (including an enhanced error clause naming a permissions boundary or another policy type), Block Public Access, KMS decrypt, S3 Access Grants, access point or Requester Pays denials; replication stalled or FAILED, delete markers not propagating, Batch Replication failures; a lifecycle rule not transitioning or expiring, or rules in conflict; 503 SlowDown or 500 InternalError. Four families: access-denied, replication, lifecycle, request-rate. For an S3 posture, resiliency, security, or data-protection review use storage-s3-resiliency-expertise; even if it is not installed, do not load this skill unless the question is about one of these failures. Recommend-only."
metadata:
  version: "1.0.0"
  author: vgaglia-aws
  summary: "Diagnose an Amazon S3 failure (403, replication, lifecycle, 503 or 500) from the bucket's real configuration and hand back a self-service fix."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon S3"
  aws-devops-agent-skills.technical-domains: "Storage"
---

# S3 Failure Diagnosis

Diagnose the most common Amazon S3 failure modes and hand the user precise,
self-service guidance, so they can fix it themselves without opening a
support case.
This skill covers four families of S3 failures:

1. Access-denied (403, plus the 400 public-ACL case)
2. Replication failures and stalls, including Batch Replication jobs
3. Lifecycle rule conflicts and non-firing rules
4. Request-rate throttling (503 SlowDown) and 500 InternalError

**Operating constraints (read this first):**

- **Control-plane only.** The AWS Ops Agent (formerly AWS DevOps Agent) cannot
  reach the S3 data plane, so this skill never reads or writes object data (no GetObject, PutObject,
  ListObjectsV2, HeadObject). Where a diagnosis needs object-level state, emit a
  **customer-run command** in the recommendation instead.
- **Read-only.** Only Get/List/Describe/Lookup calls. Never call any Put/Delete/Update S3 or AWS Identity and Access Management (IAM) operation.
- **Recommend, do not execute.** The report tells the user exactly what to change; the skill does not make the change.

## When to Use

Use this skill when a user reports or asks about an S3 failure in one of the four
families: a 403 (or the enhanced error clause naming the denying policy type), a
Block Public Access, AWS Key Management Service (AWS KMS), Access Grants, access point or Requester Pays denial;
replication stalled or FAILED, existing objects not replicated, delete markers not
propagating, or a failed Batch Replication job; a lifecycle rule not
transitioning or expiring, rules in conflict, or object count rising after expiration; 503
SlowDown or 500 InternalError.

Do NOT use this skill for: S3 data-plane content questions (what is inside an
object), non-S3 services, billing questions, or requests to apply a fix.

For a Bedrock or SageMaker call that fails on permissions, including an execution
role that cannot reach S3, use `aiml-access-diagnostics` for the authorization
chain: it traces caller identity, `iam:PassRole`, trust policy, role permissions,
resource policies and service control policies (SCPs). Use this skill for the S3 side of a denial from any
caller, that role included: that skill does not check Block Public Access, Object
Ownership and ACLs, or access point and VPC endpoint policies.

## Reference map

The decision trees and lookup tables live in seven files under `references/`. Load only the
file and section the current step needs:

- Load [references/access-denied.md](references/access-denied.md) section (a) Access-Denied when the family is access-denied; read (a.0) first when the user quotes an error message.
- Load [references/access-points-requester-pays-grants.md](references/access-points-requester-pays-grants.md) sections (a.4) to (a.7) when the access-denied walk reaches access points, Requester Pays or S3 Access Grants, or the error is a 400 with a public ACL.
- Load [references/replication.md](references/replication.md) section (b) Replication when the family is replication; read (b.5) when a Batch Replication job failed.
- Load [references/lifecycle.md](references/lifecycle.md) section (c) Lifecycle when the family is lifecycle; read (c.5) when objects under 128 KB stop transitioning and (c.6) when a transition never fires or minimum storage durations matter. Read its (c.2) for any family when the bucket is a directory bucket.
- Load [references/request-rate-and-500.md](references/request-rate-and-500.md) section (d) Request-Rate when the family is request-rate; read (d.1) for a 500 or an Expedited restore 503, (d.2) for other 503s.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (e) False-signal suppression before recording any finding.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (f) Service-event pre-check before asserting a configuration root cause.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (g) Hard-stop referrals when a principal is locked out by the bucket's own policy or the tree stays ambiguous.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (h) Escalation-readiness packet when any finding is High or Critical or the fix is not self-serviceable.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (i) Read permissions when writing or checking the IAM policy for the Step 2 reads, or when a Step 2 read is denied.
- Load [references/cross-family-checks.md](references/cross-family-checks.md) section (j) Severity definitions when the severity is not clear from the summary in Step 3.
- Load [references/reference-links.md](references/reference-links.md) when writing the reference links of the Step 5 report.

## Workflow

Work through this checklist in order; each step depends on the one before it.

- [ ] Step 1: Classify the failure family and gather inputs. When: a user reports or asks about an S3 failure. Output: exactly one family plus its minimum inputs.
- [ ] Step 2: Collect the bucket configuration through read-only control-plane APIs. When: the family is known. Output: the configuration per read, with "not configured" and unreadable reads recorded.
- [ ] Step 3: Walk the family decision tree, suppress false signals, and assign severity. When: the configuration is collected. Output: the root cause (or the top two candidates), the suppressed signals, a severity.
- [ ] Step 4: Produce the specific fix and self-service guidance. When: a root cause or candidate is named. Output: a review-only change naming the exact policy, rule, or setting.
- [ ] Step 4b: Run the service-event pre-check. When: before asserting a configuration cause. Output: service-event status per region, or a caveat naming the unchecked region.
- [ ] Step 5: Validate, then deliver the Markdown report. When: Steps 1 to 4b are done. Output: `s3-diagnosis-<bucket>-<YYYY-MM-DD>.md`, with no change applied.

### Step 1: Classify the failure family and gather inputs

Read the user's message and any attached context, then route to exactly one
family. Load [assets/sample-s3-context.json](assets/sample-s3-context.json) only
when the user attaches context or the input fields are unclear; it shows the
context shape.

- **access-denied:** 403, AccessDenied, "denied", policy, ACL, Block Public Access, KMS decrypt, Access Grants, `s3:GetDataAccess`, access point, Requester Pays; also a **400** carrying a public-ACL header or grant (`x-amz-acl: public-read`) while Block Public Access (BPA) rejects public ACLs.
- **replication:** replica, "not replicating", stalled, pending, FAILED, ReplicationLatency, delete marker not propagating, Batch Replication job failed.
- **lifecycle:** transition, expiration, Standard-IA, Glacier, Intelligent-Tiering, "not moving/expiring", conflict, object count went up.
- **request-rate:** 503, SlowDown, "reduce your request rate", throttle, hot prefix; and **500 InternalError**, judged against the SLA in Step 3 before calling it transient.

**For access-denied, the FIRST action is to read the error message.** S3
emits an enhanced 403 whose `because <context>` clause names the
denying policy type: `no <policy type> allows the <action> action` is an
implicit deny at that layer, and `with an explicit deny in a <policy type>` is
an explicit deny. Match it against the thirteen-clause table in section (a.0 in access-denied.md)
and branch straight to that layer instead of walking all thirteen layers. Record whether the
message was present. The message is emitted for **same-account and
same-organization requests only**, so a cross-account or cross-organization
caller still needs the full walk, and **absence of the message is not absence
of a layer**.

Gather the minimum inputs for the chosen family:

- **All families:** bucket, region, account, and the **bucket type** (general
  purpose or **S3 Express One Zone directory bucket**, c.2 in lifecycle.md).
- **access-denied:** requester ARN, operation, the exact error message
  **verbatim**, same-account, same-org or cross-account, any permissions
  boundary or session policy, and any access point, Access Grants, or Requester
  Pays path.
- **replication:** rule IDs, destination bucket and account, KMS and Bucket
  Keys on either side, and upload time relative to rule creation.
- **lifecycle:** rule ID, intended action, object age and size, versioning,
  whether replication is configured, and any recent edit to any rule.
- **request-rate:** prefixes, request rate, read and write mix, **sustained or
  bursty**, repeated same-key requests, SSE-KMS.

If an input is missing, DISCOVER it with the read-only control plane first (for
example `ListBuckets` plus `GetBucketLocation` when no bucket is named, then
confirm the candidates). Ask only for what the control plane cannot enumerate
(requester ARN, observed rates, the error message); never guess.

### Step 2: Collect bucket configuration via control-plane APIs

Call only read-only APIs, collecting the subset relevant to the family; when in
doubt, collect the full access-denied set:

- **S3** (directory bucket: c.2 in lifecycle.md): `GetBucketPolicy`, `GetBucketAcl`, `GetBucketOwnershipControls`,
  `GetPublicAccessBlock`, `GetBucketEncryption`, `GetBucketVersioning`,
  `GetBucketReplication`, `GetBucketLifecycleConfiguration`,
  `GetObjectLockConfiguration`, `GetBucketLocation`, `GetAccessPoint`,
  `GetAccessPointPolicy`. Some IAM action names differ from the API names: load
  section (i) in cross-family-checks.md before writing or checking a policy.
- **Policy reads.** Read the KMS key policy, key state and grants, the
  caller's, replication role's and Batch Operations role's policies and
  boundary, the VPC endpoint policy, and SCPs and resource control policies (RCPs) where allowed, by the
  policy reads of (i) in cross-family-checks.md; the end of
  (a.3) in access-denied.md says what to ask for instead.
- **Optional reads.** On a general purpose bucket, `GetBucketRequestPayment` and
  `ListAccessPoints` are not granted under the default agent role. On an
  access-denied diagnosis, call each when the "Call it when" column of (i) in cross-family-checks.md says,
  and when a call is refused apply its "If the call is refused" column.
  State that each unread or refused check was not performed instead of
  implying it passed.
- **Replication schema version.** A rule with a top-level `Prefix` is **V1**; a rule with a `Filter` is **V2**. The two have opposite delete-marker defaults (b.1 in replication.md).
- **CloudTrail:** `LookupEvents` (one lookup attribute, a time window) returns
  management events, not S3 object calls (a.3 in access-denied.md); keep
  `errorCode` `AccessDenied` events. On a general purpose bucket **lifecycle actions do NOT appear in
  CloudTrail**, so an empty result is never evidence of "no lifecycle activity";
  recommend S3 event notifications or server access logs instead (c.8 in lifecycle.md; for a
  directory bucket, c.2).
- **CloudWatch:** `5xxErrors`, `4xxErrors`, `ReplicationLatency`,
  `BytesPendingReplication`, `OperationsPendingReplication`, and the
  failed-replication metric to size a blocked backlog.
- **Service Quotas:** when a finding involves an S3 limit, read the applied quota (`list-service-quotas --service-code s3`, then `get-service-quota`) and report the applied value, the default, and whether it is adjustable.

Record which calls succeeded, which returned "not configured", and which the
agent's role could not read. A "NoSuchBucketPolicy" or empty PublicAccessBlock is
itself a finding.

### Step 3: Walk the family decision tree and assign severity

Load the family's section from the reference map and walk it end to end before
writing any finding. Every branch, threshold and quoted figure comes from that
section, not from memory. On a directory bucket, (c.2 in lifecycle.md) says which rules of each
tree do not hold. Any single explicit deny wins, and any missing allow across
the chain is an implicit deny.

- **access-denied:** walk (a.0 in access-denied.md) to (a.3), then
  (a.4 in access-points-requester-pays-grants.md) to (a.7), in order: the enhanced error clause
  first, then Block Public Access ahead of the policies (it can surface as a
  resource-based-policy clause) and the policy steps (a.1), the
  same-account rule, the layer walk (a.3) and the masked 404.
- **replication:** record the configuration schema version (b.1 in replication.md) before judging
  delete markers; then what replicates and what does not (b.2), the branch walk
  (b.3), the lifecycle consequence of a backlog (b.4) and, for a failed job,
  Batch Replication (b.5).
- **lifecycle:** the replication gate (c.1 in lifecycle.md) first, then
  (c.2) to (c.8) in order: bucket type, filter match, conflict precedence, the 128 KB
  minimum and its override, transitions and minimum durations, versioning,
  evidence.
- **request-rate:** separate 500 InternalError from 503 SlowDown (d.1 in request-rate-and-500.md) and quote
  that section's two SLA rows in every 500 verdict; for a 503 other than an
  Expedited restore 503, rule each (d.2) cause in or out by name and, on a
  general purpose bucket, quote the per-prefix request-rate pair; read (d.3)
  before recommending a prefix redesign.

**Check every finding against the false-signal rules in section (e) in cross-family-checks.md** before
recording it. Suppressing a false signal is itself a reportable INFO observation:
say what was suppressed and why.

**Assign a severity** (Critical, High, Medium or Low) with the definitions and
examples in section (j) in cross-family-checks.md, and state the evidence that places the finding there.

### Step 4: Produce the specific fix and self-service guidance

Translate the decision-tree outcome into a concrete, minimal recommendation the
user can act on:

- Name the exact policy, statement, key policy, rule, or setting that is the root
  cause (for example: "bucket policy statement `DenyUnencrypted` blocks this
  because the request lacks `s3:x-amz-server-side-encryption`").
- Give the precise change (for example add `kms:Decrypt` for the role on the CMK
  by full key ARN; set `DeleteMarkerReplication: Enabled` on the V2 rule; run S3
  Batch Replication with `ObjectReplicationStatuses: NONE` for the pre-existing
  backlog; add `ObjectSizeGreaterThan` to override the 128 KB minimum).
- Present the change as guidance or a snippet to review, never as an executed action.
- For every **lifecycle** finding, state the two timing facts even when the user did not ask: actions can take days or even weeks, and the clock is the last modified date (for a noncurrent version, (e) in cross-family-checks.md).
- Where the diagnosis needs object-level state the skill cannot read, hand back a **customer-run command** rather than omitting the step.
- If the root cause is ambiguous after the tree, list the top 2 candidates with the single next read-only check that disambiguates each, **and state which of `s3:GetBucketRequestPayment` and `s3:ListAccessPoints` was refused, if either was**.
- If the case is a **hard stop**, notably a principal locked out by the bucket's
  own policy, say that AWS Support doesn't have access to customer data and can't
  access a bucket policy on the customer's behalf, so a support case will **not**
  remove it, and, when the request cannot meet the bucket policy's conditions,
  that administrative access isn't sufficient to delete the bucket policy
  conditions that cause the lockout. Give the self-service paths in this
  order: when the request can meet the bucket policy's conditions, meet them and
  then fix the policy; otherwise, for a member account in AWS Organizations,
  use centralized root access with **Privileged root actions in member
  accounts** enabled, from the management account or the delegated
  administrator for IAM, whose privileged session can delete a misconfigured
  S3 bucket policy; otherwise the account root user (section (g) in cross-family-checks.md).

### Step 4b: Service-event pre-check before asserting a configuration cause

Before reporting a configuration root cause, state whether an **active service
event** could explain the symptom (AWS Health Dashboard plus the account's own
AWS Health events). For **replication**, check **both the source and the
destination region**. If the check was not performed, present the configuration
finding as a **caveated** conclusion rather than a certainty, and name which
region's event status is unknown (section (f) in cross-family-checks.md).

### Step 5: Validate, then deliver the Markdown report

Emit a Markdown report named `s3-diagnosis-<bucket>-<YYYY-MM-DD>.md` containing:

1. Summary line: bucket, region, bucket type, classified family, severity, and a
   bold posture statement: this diagnosis is **control-plane and read-only**; it
   inspected configuration only, changed nothing, and touched no object data.
2. Inputs gathered (Step 1) and configuration collected (Step 2), including which
   APIs returned "not configured" or were unreadable, and whether the enhanced
   403 context string was present and which layer it named (it outranks every
   control-plane read).
3. The decision-tree path taken and the root cause. On a general purpose
   bucket (directory bucket: c.2 in lifecycle.md), whenever the requester and bucket are in
   different accounts, state that access requires an allow on BOTH sides
   (the requester's identity policy AND the bucket's resource policy) and that a missing allow on either side is an implicit deny. Include
   the **suppressed false signals** as INFO observations with their reason, and
   the service-event caveat from Step 4b.
4. The specific recommended fix (Step 4), as review-only guidance.
5. Self-service next steps, plus the **escalation-readiness packet** from
   section (h) in cross-family-checks.md whenever any finding is High or Critical or the fix is not
   self-serviceable, framed as "what AWS Support will ask for if you open a
   case" and pre-filled with everything the diagnosis knows. **All
   families:** bucket name and region, AWS account id, a time window in **UTC**
   with the timezone stated, the exact error code and message, the operation,
   whether the issue is new or a regression, and what changed. Then add the
   family-specific set from (h), for example the example keys with their
   replication status, or the prefixes and observed request rate.
6. The reference links from the Reference Links section of
   [references/reference-links.md](references/reference-links.md).

Before delivering, check the draft report:

- [ ] The severity matches the evidence and the definitions in Step 3.
- [ ] Every suppressed false signal is listed as an INFO observation with its reason.
- [ ] Each fix addresses the root cause the decision tree reached, and every unperformed read is named.

If a check fails, correct the report before delivering it. Deliver the report to
the user. Do not apply any change.
