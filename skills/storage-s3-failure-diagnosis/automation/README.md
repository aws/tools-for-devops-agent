# IAM policy template

Least-privilege, read-only IAM policy for the `storage-s3-failure-diagnosis` skill.
Attach it to the identity (role) the AWS Ops Agent (formerly AWS DevOps Agent)
uses when running this skill.

## What it grants

- **`S3BucketConfigReadOnlyWithinAgentBaseline`** - bucket configuration reads:
  policy, ACL, ownership controls, public access block, encryption, versioning,
  replication, lifecycle, Object Lock, and location, plus `ListAllMyBuckets` for the
  Step 1 bucket discovery when the user names none.
- **`S3AccessPointReadOnlyWithinAgentBaseline`** - `GetAccessPoint` and
  `GetAccessPointPolicy`, which fully inspect a **named** standard access point
  in an account the agent can read. Multi-Region and Object Lambda Access
  Points have their own reads. `AIDevOpsAgentAccessPolicy` grants their
  configuration, policy and policy status reads, not their list calls
  (`s3:ListMultiRegionAccessPoints`, `s3:ListAccessPointsForObjectLambda`). The
  skill calls none of these, so this template leaves them out and the skill asks
  for their configuration and policy.
- **`BeyondAgentBaselineOptional`** - see the next section.
- **`CloudTrailAndCloudWatchReadOnly`** - `cloudtrail:LookupEvents` (to find the
  exact denying call) and CloudWatch reads for S3 request and replication metrics.
- **`ServiceQuotasAndHealthReadOnlyWithinAgentBaseline`** - `servicequotas:GetServiceQuota`
  and `servicequotas:ListServiceQuotas` (Step 2 reads the account's applied S3 quota
  instead of quoting a documentation default) and `health:DescribeEvents` and
  `health:DescribeEventDetails` (Step 4b checks the account's own AWS Health events
  before blaming configuration). The AWS Health API needs an AWS Business Support+,
  Enterprise Support or Unified Operations plan (or an older Business, Enterprise
  On-Ramp or Enterprise plan); an account without one gets
  `SubscriptionRequiredException`, and the skill then reports the service-event check
  as not performed.

Every action outside the `BeyondAgentBaselineOptional` statement was checked
against the AWS-managed `AIDevOpsAgentAccessPolicy` (first against v10, edited
2026-08-12; re-checked against v16, edited 2026-11-14, and v17, edited 2026-11-30,
with the same result) and is granted there, so those statements add no privilege
beyond the default agent role.

## Beyond the agent baseline

Two reads the skill would like are **not** in `AIDevOpsAgentAccessPolicy`, so they
are isolated in their own statement rather than mixed in silently:

| Action | Effect of it being absent |
|---|---|
| `s3:GetBucketRequestPayment` | Requester Pays cannot be read under the default agent role. The skill reports the check as not performed and names the header rule fix in the skill's `references/REFERENCE.md` section (a.5) for the failing request as a candidate remedy rather than a confirmed finding. |
| `s3:ListAccessPoints` | Access points cannot be *enumerated*. Inspecting a named standard access point in an account the agent can read still works, because `GetAccessPoint` and `GetAccessPointPolicy` are granted. The skill asks for the access point name instead of discovering it. |

Attach this template to a role you control and the skill calls both reads when
they apply. When a call is refused, as under the default agent role, the check
degrades as described above: the skill states that the check did not run rather
than implying it passed. Deleting the
`BeyondAgentBaselineOptional` statement is safe and loses only those two checks.

## Scope and safety

- Read-only. Only `Get`, `List`, `Describe`, and `LookupEvents` actions. No `Put`,
  `Delete`, or `Update`, and no S3 data-plane access (no `GetObject`, `PutObject`,
  `ListObjectsV2`, `HeadObject`).
- Matches the API set SKILL.md Steps 2 and 4b constrain themselves to.
- The bucket statement uses `arn:aws:s3:::*`. Scope it to the specific target
  bucket ARN (for example `arn:aws:s3:::amzn-s3-demo-bucket`) for tighter
  privilege. Before you do, move `s3:ListAllMyBuckets` to a statement of its
  own on `*`, because it has no resource type. For aws-cn or aws-us-gov, change
  `arn:aws:s3:::` to `arn:aws-cn:s3:::` or `arn:aws-us-gov:s3:::`. The access
  point, CloudTrail and CloudWatch, Service Quotas and AWS Health statements use
  `*` because those actions are not bucket-scoped. The optional statement uses
  `*` because `s3:ListAccessPoints` has no resource type. The other action in
  it, `s3:GetBucketRequestPayment`, is bucket-scoped: to scope it, give it a
  statement of its own with the bucket ARN.

## Use

Review, then attach as a managed or inline policy. The skill diagnoses and
recommends only; it never applies a change.
