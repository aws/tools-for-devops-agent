# S3 Failure Diagnosis - Cross-Family Checks, Read Permissions and Severity

## (e) False-signal suppression rules (do NOT flag these)

Signals that look like findings but are expected behavior. Suppressing one is as
valuable as raising a real finding, because each suppression prevents an
unnecessary case. Record a suppression as an INFO observation with its reason.

**Lifecycle:**

- **Lifecycle latency is normal.** Published guidance says lifecycle actions may
  take **days or even weeks** depending on object count. Do not commit to a
  tighter window, and treat "eligible but not yet processed" as expected. Only
  investigate after several days have passed with a confirmed-correct
  configuration.
- **The lifecycle clock is the last modified date, and for a noncurrent
  version the time the version becomes noncurrent.** For a current version,
  "The value that you specify is the number of days since object creation",
  and "Amazon S3 maintains only the last modified date for each object." The
  page goes on: "If you replace the object, the date changes accordingly.
  Therefore, the creation date is synonymous with the Last modified date." For a noncurrent version it
  counts "from when the version of the object becomes noncurrent"
  ([intro-lifecycle-rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html)).
  So re-uploading an object, or copying it onto itself (this skill's reading: a
  copy onto the same key replaces the object, including a copy that only
  updates metadata), resets eligibility. A customer who "refreshed" objects has
  reset every timer and nothing about the rule is wrong.
- **Object count goes UP, not down, after enabling expiration on a versioned
  bucket.** Expiring a current version deletes nothing: it makes the existing
  version non-current and adds a delete marker, so one object becomes two. The
  remedy is a companion rule with expired-object delete-marker cleanup plus
  non-current-version expiration. Presented as "lifecycle made it worse", this
  is expected behavior with a concrete fix.
- **Billing changes when the rule is satisfied, not when the physical action
  lands** (except for Intelligent-Tiering). "My bill shows the new class but the
  object still shows the old one" is expected, and minimum-duration charges
  still apply.
- **Restore a version by copying it, not by deleting the delete marker.**
  Deleting the marker races a non-current-version expiration rule that may
  remove the very version being recovered.
- **On a general purpose bucket, an empty CloudTrail result is not evidence of
  no lifecycle activity** (c.8 in lifecycle.md). For a directory bucket, see (c.2 in lifecycle.md).

**Replication:**

- **SSE-C objects replicate** (b.2 in replication.md). Do not report encryption type as the cause.
- **Objects predating the rule not replicating** is expected, not a fault (b.2 in replication.md).
- **A destination whose objects never transition or expire** is a missing
  destination lifecycle configuration, not a replication defect (b.2 in replication.md).
- **S3 Replication Time Control (S3 RTC) "misses" while the source exceeds the S3 request-rate guidelines or the
  1 Gbps replication quota** are outside the RTC commitment by definition (b.3 in replication.md).

**Access-denied:**

- **A 403 where the key does not exist** and the caller lacks `s3:ListBucket` is,
  on a general purpose bucket, a masked 404 (a.3 step 13 in access-denied.md; directory bucket: c.2 in lifecycle.md),
  not necessarily a policy problem.
- **An ACL-based grant not applying under `BucketOwnerEnforced`** is by design.

**Request-rate:**

- **A 500 below the SLA threshold and not reproducible** is expected; retry with
  backoff (d.1 in request-rate-and-500.md).
- **503 responses while S3 scales for a new request rate**, on a general
  purpose bucket, are temporary: apply the ramp and backoff that (d.3 in request-rate-and-500.md) quotes
  before recommending a prefix redesign (directory bucket: c.2 in lifecycle.md).

---

## (f) Service-event pre-check

Before reporting a configuration root cause, state whether an **active service
event** could explain the symptom, and check the AWS Health Dashboard plus the
account's own AWS Health events. For **replication**, check **both the source
and the destination region** explicitly.

If the service-event check was not performed, present the configuration finding
as a **caveated** conclusion rather than a certainty, and say which region's
event status is unknown.

---

## (g) Hard-stop referrals: where nobody at AWS will do it for the customer

The recommend-only posture of this skill is a self-imposed limit. For at least
one high-volume case it is also a **policy** limit, and saying so is the useful
answer.

- **Locked out of a bucket by its own bucket policy.** When the request cannot
  meet the bucket policy's conditions, as with a deny-all bucket policy,
  administrative access isn't sufficient to delete the bucket policy
  conditions that cause the lockout, and **AWS Support can't access a bucket
  policy on the customer's behalf**. The page states: "For security and privacy
  reasons, AWS Support doesn't have access to customer data and can't access a
  bucket policy on your behalf" and "Administrative access isn't sufficient to
  delete bucket policy conditions"
  ([s3-accidentally-denied-access](https://repost.aws/knowledge-center/s3-accidentally-denied-access)).
  The customer-facing paths, in the page's order: when the request can meet the
  bucket policy's conditions, meet them and then fix the policy; otherwise, for
  a member account in AWS Organizations, use **centralized root access** with
  **Privileged root actions in member accounts** enabled, from the management
  account or the delegated administrator for AWS Identity and Access Management (IAM); otherwise the **account root
  user**. The IAM pages state: "Select **Privileged root actions in member
  accounts** to allow the management account and the delegated administrator
  for IAM to perform certain tasks that require root user credentials"
  ([id_root-enable-root-access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-enable-root-access.html))
  and "Once you launch a privileged session, you can delete a misconfigured
  Amazon S3 bucket policy"
  ([id_root-user-privileged-task](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user-privileged-task.html)).
  Name that capability, not **Root credentials management**, which the first
  page describes as allowing "the management account and the delegated
  administrator for IAM to delete root user credentials for member accounts".
  A member account whose root user credentials were deleted needs **Privileged
  root actions in member accounts** enabled to recover them: "You must enable
  Privileged root actions in member accounts to allow member accounts to
  recover their root user credentials after they have been deleted"
  ([id_root-enable-root-access](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-enable-root-access.html)).
  For a Deny statement with no condition block, the page's table pairs the
  condition type "Condition block in Deny statement is missing" with the action
  "Use root user access." Naming this turns a case that would otherwise
  round-trip several times into one answer.
- **S3 Access Grants control-plane behavior** is owned separately from the S3
  data path. This matters only for setting expectations on response time, not
  for the referral text.

Also, when the tree is **ambiguous** after the walk: name the top two candidates
with the single next read-only check that disambiguates each, **and state which
of `s3:GetBucketRequestPayment` and `s3:ListAccessPoints` was refused, if either
was**. Staying silent about an unperformed read implies coverage the diagnosis
did not have.

---

## (h) Escalation-readiness packet

When the diagnosis cannot be self-served, end the report with this bundle,
framed as **"what AWS Support will ask for if you open a case"**, so the
customer's first reply is complete.

**All families:** bucket name and region; AWS account id; a time window in
**UTC** with the timezone stated; the exact error code and message; the
operation; whether the issue is new or a regression; and what changed.

**Access-denied:** several example request identifiers (not one); the requesting
principal ARN; the access method (console, CLI, SDK, or presigned URL); whether
the caller is same-account, cross-account, or cross-organization; and the full
set of relevant policies - identity policy, bucket policy, VPC endpoint policy,
service control policy (SCP), permissions boundary, session policy, and the AWS Key Management Service (AWS KMS) key policy.

**Replication:** source and destination bucket and region; the replication
configuration; example keys not replicating **with their replication status**;
the replication role ARN and its policy; the destination bucket policy for
cross-account; the replication metrics; and **when the objects were uploaded
relative to when the rule was created**.

**Lifecycle:** the complete lifecycle configuration; example keys; per-object
last-modified, storage class, and size; when the objects became eligible; and an
S3 Inventory report if one exists.

**Request-rate:** the prefixes involved; observed request rate; read and write
mix; error frequency and duration; whether retry with backoff and jitter is
implemented; and the key naming scheme.

---

## (i) Read permissions: API call to IAM action, and reads the default role lacks

For five of the Step 2 reads the IAM action name is **not** the API name.
Writing a policy from the API name silently grants nothing, which produces a
policy that looks correct and denies anyway, the exact failure mode this skill
diagnoses. Use the right-hand column in policies:

| API call | IAM action to grant |
|---|---|
| `GetBucketPolicy` | `s3:GetBucketPolicy` |
| `GetBucketAcl` | `s3:GetBucketAcl` |
| `GetBucketOwnershipControls` | `s3:GetBucketOwnershipControls` |
| `GetPublicAccessBlock` | **`s3:GetBucketPublicAccessBlock`** |
| `GetBucketEncryption` | **`s3:GetEncryptionConfiguration`** |
| `GetBucketVersioning` | `s3:GetBucketVersioning` |
| `GetBucketReplication` | **`s3:GetReplicationConfiguration`** |
| `GetBucketLifecycleConfiguration` | **`s3:GetLifecycleConfiguration`** |
| `GetObjectLockConfiguration` | **`s3:GetBucketObjectLockConfiguration`** |
| `GetBucketLocation` | `s3:GetBucketLocation` |
| `GetAccessPoint` | `s3:GetAccessPoint` |
| `GetAccessPointPolicy` | `s3:GetAccessPointPolicy` |

On a general purpose bucket, all twelve IAM actions above are granted by
`AIDevOpsAgentAccessPolicy`. For a directory bucket, see (c.2 in lifecycle.md).

**Two optional reads are not granted under the default agent role.** Checked
against `AIDevOpsAgentAccessPolicy` (versions 17 and 19; version 19 has been the
default version since 2026-12-17), the managed policy that the CLI onboarding
guide of AWS Ops Agent (formerly AWS DevOps Agent) attaches to the Agent Space
role it creates, `DevOpsAgentRole-AgentSpace`. A deployment can grant both from the
`BeyondAgentBaselineOptional` statement of `automation/iam-policy.json`, so call
each when it applies and use the fallback only when the call is refused:

| Read | Call it when | If the call is refused |
|---|---|---|
| `s3:GetBucketRequestPayment` | Requester Pays could explain an access-denied failure. When the call succeeds, apply the Payer reading in (a.5 in access-points-requester-pays-grants.md). | Requester Pays cannot be read. Do not report it as checked. Treat it as undetermined and fall back to the error signal: name the header rule fix in (a.5 in access-points-requester-pays-grants.md) for the failing request as a candidate rather than a confirmed finding. |
| `s3:ListAccessPoints` | Access points matter to an access-denied failure and none is named. Read the result, empty or not, by the ListAccessPoints reading in (a.4 in access-points-requester-pays-grants.md). | Access points cannot be *enumerated*, so ask for the access point name rather than discovering it. `s3:GetAccessPoint` and `s3:GetAccessPointPolicy` **are** granted, so a named standard access point (from the user, or from the ARN in the error or CloudTrail event) is then read or asked for by the access point owner rule in (a.4 in access-points-requester-pays-grants.md), and a named Multi-Region or Object Lambda Access Point as (a.4 in access-points-requester-pays-grants.md) says. |

When either call is refused, state that the check was not performed instead of
implying it passed.

**Policy reads the default role allows.** Checked against
`AIDevOpsAgentAccessPolicy` version 19, the default version that IAM returned on
2026-12-22. Make these reads with the agent's own role when the key, role or
endpoint is in an account the agent can read:

| Row | Read (IAM action) | What it returns, and its limit |
|---|---|---|
| KMS | `DescribeKey` (`kms:DescribeKey`), `GetKeyPolicy` (`kms:GetKeyPolicy`), `ListGrants` (`kms:ListGrants`) | `KeyMetadata.KeyState` is "The current status of the KMS key." ([KeyMetadata](https://docs.aws.amazon.com/kms/latest/APIReference/API_KeyMetadata.html)). `GetKeyPolicy` and `ListGrants` take a `KeyId`: "Specify the key ID or key ARN of the KMS key." ([GetKeyPolicy](https://docs.aws.amazon.com/kms/latest/APIReference/API_GetKeyPolicy.html)), so call `DescribeKey` first when you have only an alias: it takes "key ID, key ARN, alias name, or alias ARN" ([DescribeKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_DescribeKey.html)). |
| Role | `GetRole` (`iam:GetRole`), `ListRolePolicies` and `GetRolePolicy`, `ListAttachedRolePolicies`, then `GetPolicy` and `GetPolicyVersion` (`iam:` actions of the same names) | For the caller's role, the replication role, the Batch Operations role and an Access Grants location's role. The role object holds `AssumeRolePolicyDocument` and `PermissionsBoundary`, "The ARN of the policy used to set the permissions boundary for the role." ([Role](https://docs.aws.amazon.com/IAM/latest/APIReference/API_Role.html)). |
| User | `GetUser` (`iam:GetUser`), `GetUserPolicy` (`iam:GetUserPolicy`), `GetGroupPolicy` (`iam:GetGroupPolicy`) | The user object holds `PermissionsBoundary` ([User](https://docs.aws.amazon.com/IAM/latest/APIReference/API_User.html)). Version 19 does not allow `iam:ListUserPolicies`, `iam:ListAttachedUserPolicies`, `iam:ListGroupsForUser`, `iam:ListGroupPolicies` or `iam:ListAttachedGroupPolicies`, so read a user's or group's inline policy only when the user names it, and ask for the rest. |
| VPC endpoint | `DescribeVpcEndpoints` (`ec2:DescribeVpcEndpoints`) | "The default is to describe all your VPC endpoints." ([DescribeVpcEndpoints](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_DescribeVpcEndpoints.html)); `PolicyDocument` is "The policy document associated with the endpoint, if applicable." ([VpcEndpoint](https://docs.aws.amazon.com/AWSEC2/latest/APIReference/API_VpcEndpoint.html)). Read the policy of each S3 endpoint the request could use. |
| Organizations | `ListPoliciesForTarget` and `DescribePolicy` (`organizations:` actions of the same names) | "You can only call this operation from the management account or a member account that is a delegated administrator." ([DescribePolicy](https://docs.aws.amazon.com/organizations/latest/APIReference/API_DescribePolicy.html)). From any other account, ask the Organizations administrator for the SCPs and resource control policies (RCPs). |

Version 19 does not allow these reads, so ask the user for what they show:
`s3:GetAccountPublicAccessBlock` (the account-level Block Public Access
settings), `iam:SimulatePrincipalPolicy`, `s3:GetAccessPointPolicyStatus`,
`s3:GetBucketPolicyStatus`, `s3:ListAccessGrants` and
`s3:ListAccessGrantsLocations`, `s3:DescribeJob` and `s3:ListJobs` (Batch
Replication job status), `s3:ListBucketVersions`, `s3:GetObject` (so no
`HeadObject`: the agent cannot see an object's replication status or its
encryption key), `s3:GetObjectTagging` (object tags), and `s3:ListBucket` outside the `AWSLogs` prefixes
that version 19 scopes it to. A session policy is passed in the call that
creates the session: "You can pass inline or managed session policies to this
operation" ([AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html)),
and none of the reads above returns it, so ask for it too.

---

## (j) Severity definitions

| Severity | Meaning | Example |
|---|---|---|
| **Critical** | Data exposure risk or total loss of a protected access path; act now. | Bucket policy grants public `s3:GetObject` while Block Public Access (BPA) is off; or all replication stopped with growing `BytesPendingReplication` on a DR-critical bucket; or a reproducible 500 InternalError on a production read path. |
| **High** | Primary workflow broken for a whole principal or account; no data-loss risk. | Cross-account role fully denied by missing `kms:Decrypt`; replication rule `Disabled` so no new objects replicate; 500 error rate sustained above the applicable SLA threshold (0.1% or 1% by storage class); a large lifecycle backlog blocked by `FAILED` replication and accruing storage cost. |
| **Medium** | Partial or intermittent failure with a workaround. | 503 SlowDown on one hot prefix while other prefixes succeed; some objects skip a lifecycle transition due to the 128 KB minimum; a moderate blocked-lifecycle backlog behind a replication stall; a directory bucket whose lifecycle cannot expire objects because the S3 Lifecycle service principal lacks the `s3express:CreateSession` ReadWrite grant (c.2 in lifecycle.md). |
| **Low** | Cosmetic, expected behavior, or config drift with no current impact. | Lifecycle rule "not expiring" because objects have not yet reached the configured age, or because lifecycle latency of days is normal; existing objects not replicated because Batch Replication was never run; 500 InternalError below the SLA threshold and not reproducible (retry with backoff); object count rising after enabling versioned-bucket expiration. |
