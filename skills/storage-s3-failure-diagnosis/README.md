# storage-s3-failure-diagnosis

An AWS Ops Agent (formerly AWS DevOps Agent) Skill that diagnoses the most common
Amazon S3 failure modes and produces self-service resolution guidance the user can
apply without opening a support case.

## Purpose

Classifies an S3 problem into one of four failure families, collects the relevant
bucket configuration through control-plane read-only APIs, walks a family-specific
decision tree, assigns a severity, and emits a shareable Markdown diagnosis report.

## Key Capabilities

The four families:

1. **Access-denied (403, plus the 400 public-ACL case)** - reads the error code
   with the message and the enhanced 403 context clause (it names the denying
   policy type) first. For five codes that return 403 Forbidden for a cause other
   than a policy (`InvalidObjectState`, `RequestTimeTooSkewed`,
   `SignatureDoesNotMatch`, `InvalidAccessKeyId` and `AllAccessDisabled`), it
   names the code's own cause instead of walking the tree; for every other access
   error, `AccessDenied` included, it goes straight to the layer that the context
   clause names when the clause matches the clause table in
   `references/access-denied.md` section (a.0) and the caller is not
   cross-account or cross-organization. When the message has no matching clause
   or is absent, or the caller is cross-account or cross-organization (S3 sends
   the message for same-account and same-organization requests only), it checks
   Block Public Access ahead of the policies and walks every layer: the VPC endpoint
   policy, the caller's identity policy, permissions boundary, session policy and
   service control policy (SCP), resource control policies, the bucket owner's
   explicit deny and the resource owner's allow. Covers ACL / Object Ownership, AWS Key Management Service (AWS KMS) by
   operation (full key ARN, not an alias, cross-account), Object Lock, access
   points (all three requirements and the three ARN shapes), Requester Pays,
   **S3 Access Grants** (`s3:GetDataAccess`, not `s3:GetObject`), and the masked
   404. For a directory bucket, see
   `references/lifecycle.md` section (c.2).
2. **Replication failures and stalls** - the V1 vs V2 configuration schema and its
   opposite delete-marker defaults, rule status, AWS Identity and Access Management (IAM) role, destination ownership +
   KMS (including the Bucket-Keys-dependent encryption context), what does and
   does not replicate (lifecycle actions do not; SSE-C does), Object Lock
   replication, S3 Replication Time Control (S3 RTC)'s 15-minute commitment and its carve-outs, and a full **Batch
   Replication** module (two IAM roles, the status filter, the four job errors,
   restore-before-replicate). For a directory bucket, see
   `references/lifecycle.md` section (c.2).
3. **Lifecycle rule conflicts** - the replication-status gate (S3 Lifecycle
   blocks expiration and transition actions on objects with `PENDING` or
   `FAILED` replication status), the directory-bucket model, the six-rule conflict
   precedence where Intelligent-Tiering is favored over other classes aside from
   Glacier Flexible Retrieval and Glacier Deep Archive, the 128 KB transition
   minimum with its override and its edit-any-rule regression trigger, the
   non-linear transition waterfall and minimum durations, versioning
   interplay, and where the evidence actually lives (not CloudTrail, on a
   general purpose bucket; for a directory bucket, see
   `references/lifecycle.md` section (c.2)).
4. **Request-rate throttling (503 SlowDown) and 500 InternalError** - seven
   503 causes and candidates with their remedies (per-prefix limits on a general purpose
   bucket, concurrent requests to the same key, DNS and a single IP address,
   cross-Region copy bandwidth, the AWS KMS request quota, hot object, objects
   with millions of versions), the
   Expedited restore 503 that is not SlowDown, and the published SLA
   thresholds plus the reproducibility rule for judging a 500. For a directory
   bucket, see `references/lifecycle.md` section (c.2).

Plus four cross-family modules: false-signal suppression rules, a service-event
pre-check, hard-stop referrals (where AWS policy prevents anyone from doing it
for the customer), and an escalation-readiness packet.

## Limitations

- **Control-plane only.** The AWS Ops Agent cannot access the S3 data plane, so
  this skill never reads or writes object data. There is no data-plane extension by
  design.
- **Read-only.** Only Get/List/Describe/Lookup calls are used.
- **Recommend, do not execute.** Output is guidance and a report; the skill never
  applies a change.

## Agent Types

CHAT and INCIDENT_RCA, matching `aws-devops-agent-skills.agent-types` in
`SKILL.md`: **Chat tasks** for conversational diagnosis and **Incident RCA** for
root cause analysis during an active incident.

## When to use

Use when a user reports or asks about 403 Access Denied on a bucket/object/access point, a bucket
or IAM policy denial, a Block Public Access surprise, a KMS decrypt failure,
stalled or failing replication, a lifecycle rule not transitioning/expiring
objects, lifecycle rules in conflict, or 503 SlowDown throttling. See `SKILL.md` "When to Use" for the
trigger conditions.

## Relationship to other skills

- **storage-s3-resiliency-expertise** assesses one or many buckets across nine
  dimensions (versioning, replication, object lock, encryption, block public
  access, bucket policy, ownership controls, server access logging and static
  website hosting) and produces a rated report. Use it for an S3 resiliency,
  security or data-protection review; use this skill for an S3 failure, reported or asked about.
- **aiml-access-diagnostics** diagnoses IAM and access failures for Bedrock and
  SageMaker, including an execution role that cannot reach S3, by tracing caller
  identity, `iam:PassRole`, trust policy, role permissions, resource policies
  and SCPs. Use it when a Bedrock or SageMaker call fails on permissions; use
  this skill for the S3 side of a denial from any caller, that role included,
  since that skill does not check Block Public Access, Object Ownership and
  ACLs, or access point and VPC endpoint policies.

## Inputs

- All families: `bucket`, `region`, `accountId`, and the bucket type (general
  purpose or directory bucket).
- access-denied: failing `requesterArn`, `operation`, exact `errorCode`/message,
  same-account vs cross-account, access point / Requester Pays involvement.
- replication: rule ID(s), destination bucket + account, KMS usage.
- lifecycle: rule ID, intended transition/expiration, object age/size, versioning.
- request-rate: prefix(es), approximate rate, read/write mix.

## Control-plane data sources

- **S3:** GetBucketPolicy, GetBucketAcl, GetBucketOwnershipControls,
  GetPublicAccessBlock, GetBucketEncryption, GetBucketVersioning,
  GetBucketReplication, GetBucketLifecycleConfiguration,
  GetObjectLockConfiguration, GetBucketLocation, GetAccessPoint,
  GetAccessPointPolicy. For five of these the IAM action name differs from the API
  name; `references/cross-family-checks.md` section (i) carries the mapping. The skill
  also reads a named Multi-Region or Object Lambda Access Point and its policy,
  which the default agent role grants (not their list calls,
  `ListMultiRegionAccessPoints` and `ListAccessPointsForObjectLambda`, which the
  skill does not call). Where a family section calls for them, it reads the
  request metrics, event notification and inventory configurations
  (`ListBucketMetricsConfigurations`, `GetBucketNotificationConfiguration` and
  `ListBucketInventoryConfigurations`).
- **Amazon CloudFront:** GetDistributionConfig and GetOriginAccessControl, for a
  403 from a CloudFront origin with origin access control
  (`references/access-denied.md` layer 6).
- **IAM, AWS KMS, Amazon EC2 and AWS Organizations:** the policy reads of
  `references/cross-family-checks.md` section (i), all in the default agent role: the
  KMS key policy, key state and grants; an IAM role's or user's policies and
  permissions boundary (a user's policy lists are not in the default role, so
  the skill reads a user's or group's inline policy only by name); VPC endpoint
  policies; and SCPs and resource control policies (RCPs), which AWS Organizations answers only for the
  management account or a delegated administrator. The skill makes these reads
  with the agent's own role when the key, role or endpoint is in an account the
  agent can read. It asks the user for any read that is refused, any policy,
  key, role or access point in an account the agent cannot read, and the reads
  outside the default role. It does not read a cross-account caller's identity
  policy.
  **Not available under the default agent role:** `GetBucketRequestPayment` and
  `ListAccessPoints`, and, on a directory bucket, the reads that
  `references/lifecycle.md` section (c.2) describes. On an access-denied diagnosis the skill calls
  `GetBucketRequestPayment` when Requester Pays could explain the denial, and
  `ListAccessPoints` when access points matter and none is named. When
  `GetBucketRequestPayment` is refused, Requester Pays is undetermined and the
  skill names the header rule fix in `references/access-points-requester-pays-grants.md` section (a.5)
  for the failing request as a candidate fix. When
  `ListAccessPoints` is refused, access points cannot be *enumerated* and the
  skill asks for the access point name (a named standard access point in an
  account the agent can read is still fully inspectable). A
  `ListAccessPoints` result, empty or not, can miss the access point that
  applies; the skill reads it by the ListAccessPoints reading in
  `references/access-points-requester-pays-grants.md` section (a.4). See the runtime-permission table in
  `references/cross-family-checks.md` section (i).
- **CloudTrail:** LookupEvents with one lookup attribute and a time window,
  keeping the events whose errorCode is AccessDenied. LookupEvents returns
  management events, so it shows a denied AWS KMS call but not a denied S3
  object call such as GetObject (`references/access-denied.md` section (a.3)).
  Note that on
  a general purpose bucket **lifecycle actions never appear in CloudTrail** - use
  S3 event notifications or server access logs for lifecycle evidence. For a
  directory bucket, see `references/lifecycle.md` section (c.2).
- **CloudWatch:** 5xxErrors, 4xxErrors, ReplicationLatency,
  BytesPendingReplication, OperationsPendingReplication.
- **Service Quotas:** ListServiceQuotas and GetServiceQuota for the account's applied
  S3 quota when a finding involves a limit (Step 2).
- **AWS Health:** DescribeEvents and DescribeEventDetails for the account's own
  service events before a configuration cause is asserted (Step 4b). The AWS Health
  API needs a Business Support+, Enterprise Support or Unified Operations plan (or an
  older Business, Enterprise On-Ramp or Enterprise plan); without one the skill
  reports the service-event check as not performed.

## Output

A shareable Markdown report named `s3-diagnosis-<bucket>-<YYYY-MM-DD>.md`
containing: summary (bucket, region, bucket type, family, severity), inputs and
config collected, decision-tree path and root cause, suppressed false signals as
INFO observations, the service-event caveat, the specific recommended fix
(review-only), self-service next steps, and, when a finding is High or Critical
or is not self-serviceable, an escalation-readiness packet framed as what AWS
Support will ask for.

## Files

- `SKILL.md` - the skill definition and 5-step procedure (plus Step 4b).
- `references/access-denied.md` - decision tree (a), access-denied (403), sections
  (a.0) to (a.3).
- `references/access-points-requester-pays-grants.md` - the rest of the access-denied tree: access points,
  Requester Pays, S3 Access Grants and the 400 public-ACL case, (a.4) to (a.7).
- `references/replication.md` - decision tree (b), replication and Batch Replication.
- `references/lifecycle.md` - decision tree (c), lifecycle, and the directory bucket
  differences for every family (c.2).
- `references/request-rate-and-500.md` - decision tree (d), 503 SlowDown and 500
  InternalError.
- `references/cross-family-checks.md` - the four cross-family modules: false-signal
  suppression (e), service-event pre-check (f), hard-stop referrals (g),
  escalation-readiness packet (h), and the lookup tables: read permissions and the
  API-to-IAM-action mapping (i), severity definitions (j).
- `references/reference-links.md` - the AWS pages the report links.
- `assets/sample-s3-context.json` - sample context used by the smoke-test eval.
- `evals/evals.json` - smoke test, knowledge-recall and `live-` evals (trigger
  routing is the `should_trigger` flag on each case, not a separate file).
- `evals/fixtures/` - the CloudFormation template, synthetic files and README
  that build the test buckets the `live-` evals run against. The skill upload
  leaves out `evals/`.
- `CHANGELOG.md` - version history.

## Prerequisites

- **IAM permissions:** most reads are covered by the `AIDevOpsAgentAccessPolicy`
  managed policy; the exact least-privilege action list this skill calls ships in
  `automation/iam-policy.json` (apply per `automation/README.md`). The
  runtime-permission table in `references/cross-family-checks.md` section (i) documents the two
  reads the default agent role lacks on a general purpose bucket and how the
  skill degrades without them; for a directory bucket, see `references/lifecycle.md` section (c.2).
- **AWS resources:** One or more Amazon S3 buckets exhibiting the covered failure modes.
  For AccessDenied evidence the skill reads CloudTrail event history through
  LookupEvents (see the CloudTrail bullet above), and "CloudTrail is enabled by
  default for your AWS account and you automatically have access to the
  CloudTrail event history"
  ([Working with CloudTrail event history](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html)).
- **Agent:** AWS Ops Agent with the skill uploaded to your Agent Space
  (Chat tasks and Incident RCA agent types).

## How to Use This Skill

Describe the failure in natural language. You do not need
to name the skill. Pasting an error message verbatim gives the best result.

### Chat

```
"why am I getting 403 Access Denied on my S3 bucket"
"my S3 replication is stalled and objects are not replicating to the destination bucket"
"I keep getting 503 SlowDown errors from S3 during heavy uploads to my bucket app-telemetry-ingest"
```

### Incident RCA

```
"Our uploads to the data-lake bucket started failing with 503 SlowDown at 02:00 - what changed?"
"Correlate these S3 AccessDenied errors with any recent bucket policy or Block Public Access change"
```

## Packaging and Upload

Three ways to deploy this skill to your Agent Space.

**Option A: Upload as a zip file (recommended)**

1. Create the archive from inside the skill directory so `SKILL.md` sits at the
   top level of the zip:

   ```bash
   cd skills/storage-s3-failure-diagnosis
   zip -rD ../storage-s3-failure-diagnosis.zip . \
     -x './README.md' './CHANGELOG.md' './.skilleval.yaml' './evals/*' \
        './automation/README.md'
   ```

   That is the same file set the SDK's `skills upload-skill` sends: `SKILL.md`,
   `references/`, `assets/` and `automation/iam-policy.json`. Verify with
   `unzip -l ../storage-s3-failure-diagnosis.zip`.

   > On the folder prefix inside the zip: the SDK upload stores every file under a
   > folder-name prefix. The functional evals used that upload, and so did two
   > live runs, on 2026-12-02 and 2026-12-03. In both live runs the agent's
   > `read_skill_resource` calls for `references/REFERENCE.md`, then the skill's only
   > reference file, succeeded, so the
   > prefix did not break reference reads on that upload. Neither live run tested
   > a console upload of a hand-made zip. Building the archive from inside the
   > skill directory as above keeps `SKILL.md` at the zip root.

2. In the AWS Ops Agent web app, open the **Knowledge** page, choose the **Skills**
   tab, then **Add skill** -> **Upload skill** and drop the zip (max 6 MB).
3. Select the agent types **Chat tasks** and **Incident RCA**.

**Option B: Import from a repository**

An import takes every file under the directory you point it at, and an imported
directory can hold at most 100 files and 6 MB ([Importing a skill from a
repository](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#importing-a-skill-from-a-repository),
Constraints). This directory holds more than 100 files, most of them under
`evals/`, and more than 6 MB, so pointing the import at `skills/storage-s3-failure-diagnosis` is
refused (tested 2026-12-04, when the import answered "Repository scope contains
280 files, exceeds the import limit"). To import, copy the zip file set above (`SKILL.md`, `references/`,
`assets/` and `automation/iam-policy.json`) into a directory of a repository the
connected GitHub account can read. Then open the **Knowledge** page in the Ops
Agent web app, choose the **Skills** tab, then **Add skill** -> **Import from
repository**, enter that directory's GitHub URL (for example
`https://github.com/<owner>/<repo>/tree/<branch>/<path>`), select the agent types
**Chat tasks** and **Incident RCA**, set the status to **Active**, and choose
**Import skill**. The import needs a [GitHub
connection](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-cicd-pipelines-connecting-github.html)
in your Agent Space.

> You cannot connect the `aws` GitHub organization directly, because the GitHub
> connection setup requires admin rights on the organization. Connect your
> personal GitHub account and select any repository from it during the connection
> setup. Once a connection exists you can import skills from any public
> repository, even if it was not selected during setup.

**Option C: Upload via the Asset API**

For CI/CD, the Asset API manages the same zip upload programmatically; see
"Managing a skill end-to-end" in the AWS Ops Agent User Guide.

The `automation/iam-policy.json` template rides in the zip for reference.
Applying it to the connected-account role is a separate step; see
`automation/README.md`.

## Disclaimer

This skill is sample code, not intended for production use without additional
review and testing. Users should validate in a non-production environment first.

This skill is **control-plane, read-only, recommend-only**. It never reads or
writes object data, never calls a Put/Delete/Update operation, and never applies
a change. Every fix it produces is guidance for a human to review and apply.
Bucket policy, KMS key policy, and lifecycle changes can broaden access or delete
data, so review any recommended change before applying it.
