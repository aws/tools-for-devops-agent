# S3 Failure Diagnosis - Access-Denied (403)

## (a) Access-Denied (403) Decision Tree

S3 authorization is a layered evaluation. The mental model:

- **Any explicit `Deny` anywhere wins immediately.** The policies AWS
  checks for a deny "include AWS Organizations SCPs and RCPs, resource-based
  policies, identity-based policies, IAM permissions boundaries, and session
  policies", and "If the enforcement
  code finds even one explicit deny that applies, the enforcement code returns a
  final decision of Deny."
  ([policy-eval-denyallow](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-denyallow.html))
- **Absent an explicit deny, the principal needs an explicit `Allow`** from an
  applicable policy; if none applies, the result is an **implicit deny**: "By
  default, all requests are implicitly denied"
  ([policy-eval-denyallow](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-denyallow.html)).

This tree is written for general purpose buckets; for a directory bucket, (c.2 in lifecycle.md)
says which of its rules do not hold.

### (a.0) Read the error message FIRST: enhanced context strings

Read the error code with the message: the [S3 error code list](https://docs.aws.amazon.com/AmazonS3/latest/API/API_Error.html)
gives HTTP 403 Forbidden for `InvalidObjectState`, `RequestTimeTooSkewed` ("The
difference between the request time and the server's time is too large."),
`SignatureDoesNotMatch`, `InvalidAccessKeyId` and `AllAccessDisabled` ("All
access to this Amazon S3 resource has been disabled. Contact AWS Support for
further assistance."), and its description of each names a cause other than a
policy. For `InvalidObjectState`
on a `GetObject`, [GetObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)
says of an archived object "before you can retrieve the object you must first
restore a copy using RestoreObject. Otherwise, this operation returns an
InvalidObjectState error." The agent cannot read an object's storage class (no
`HeadObject`, (i) in cross-family-checks.md), so ask the user for it. For these
five codes, name the code's own cause from that list instead of walking this
tree; walk it for every other access error, `AccessDenied` included.

S3 emits an enhanced 403 message whose context "includes the type of policy
that denied access, the reason for denial, and information about the IAM user
or role that requested access to the resource" ([troubleshoot-403-errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)). This skill
ranks it above any control-plane read. Full message shape:

```
User <user-arn> is not authorized to perform <action> on "<resource-arn>"
because <context>
```

Match the `<context>` clause against this table, built from that page's
examples, and branch straight to that layer instead of walking all thirteen
layers:

| Context clause in the customer's error | Layer, and deny type |
|---|---|
| `no service control policy allows the <action> action` | Organizations service control policy (SCP), implicit |
| `with an explicit deny in a service control policy` | Organizations SCP, explicit |
| `with an explicit deny in a resource control policy, with policy ARN: ...` | Organizations resource control policy (RCP), explicit. No implicit RCP clause is documented. |
| `no VPC endpoint policy allows the <action> action` | VPC endpoint policy, implicit |
| `with an explicit deny in a VPC endpoint policy` | VPC endpoint policy, explicit |
| `no permissions boundary allows the <action> action` | Permissions boundary, implicit |
| `with an explicit deny in a permissions boundary` | Permissions boundary, explicit |
| `no session policy allows the <action> action` | Session policy, implicit |
| `with an explicit deny in a session policy` | Session policy, explicit |
| `no resource-based policy allows the <action> action` | Bucket or access point policy, implicit |
| `with an explicit deny in a resource-based policy` | Bucket or access point policy, explicit |
| `no identity-based policy allows the <action> action` | AWS Identity and Access Management (IAM) identity policy, implicit |
| `with an explicit deny in an identity-based policy` | IAM identity policy, explicit |

Two clauses are their own shape rather than a policy type: a `BlockedEncryptionTypes`
SSE-C block, and the Block Public Access settings. `BlockPublicAcls` and
`BlockPublicPolicy` print their own text (for example "because public ACLs are
prevented by the BlockPublicAcls setting in S3 Block Public Access"). For `no
resource-based policy allows ...` the page says "Also check whether the
IgnorePublicAcls S3 Block Public Access setting is applied", and for `with an
explicit deny in a resource-based policy`, "Also check whether the
RestrictPublicBuckets S3 Block Public Access setting is applied", so a
resource-based-policy clause does not prove the bucket policy is at fault.

The same page types two of these settings: "Any denial resulting from the
IgnorePublicAcls setting is implicit." and "Any denial resulting from the
RestrictPublicBuckets setting is explicit." ([troubleshoot-403-errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)).
So a RestrictPublicBuckets denial is an explicit deny produced by that setting,
not by a Deny statement in a policy: read the bucket's Block Public Access
(and, for a request through an access point, the access point's, by layer 1 of
(a.3)), and ask for the account's, before you name a bucket policy statement.

Behaviors to encode:

- These messages are emitted for **same-account and same-organization requests
  only**: "Cross-account requests outside of the same organization return a
  generic Access Denied message." For such a caller the full tree walk below
  is still required.
- **Absence of the message is not absence of a layer** (this skill's rule).
  Never conclude "no SCP involved" from a message that does not mention one.
- Two cases where the message is absent even for a same-account or
  same-organization request: a denial by a **VPC endpoint policy** on a
  same-organization request ("Enhanced access denied messages aren't returned
  if a denial occurs because of a virtual private cloud (VPC) endpoint
  policy."), and a request to a **directory bucket** ("Directory bucket
  requests return a generic Access Denied message."). For the
  first, walk the full tree; for a directory bucket, walk it with the
  differences in (c.2 in lifecycle.md).

Record in Step 1 whether the enhanced message was present, and state in the
Step 5 report which layer it named.

### (a.1) Evaluation order, and the pre-check that runs ahead of the chain

**Block Public Access (BPA) first.** "S3 Block Public Access settings override
these policies, permissions, and ACLs." ([troubleshoot-403-errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)). Settings live on
the access point, the bucket and the account, and "S3 applies the most
restrictive combination across all applicable levels"
([access-control-block-public-access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)).
Checking BPA before the policies is this skill's order. Two of the four
settings point at policy clauses rather than their own text (a.0), so do not
conclude from a resource-based-policy clause that the bucket policy is at fault.

**Then the policies.** The S3 page lists the steps S3 takes "in order": the
user context, where "Amazon S3 evaluates a subset of policies owned by the
parent account"; the bucket context, where it "evaluates policies owned by the
AWS account that owns the bucket"; and, for an object, the object context
([how-s3-evaluates-access-control](https://docs.aws.amazon.com/AmazonS3/latest/userguide/how-s3-evaluates-access-control.html)).
The saved pages give no step for the VPC endpoint policy, the permissions
boundary, the session policy, SCPs or RCPs. Walk every layer in (a.3) and do
not rule one out by where it sits in an order.

### (a.2) Same-account is not a plain OR

The same-account rule on a general purpose bucket (for a directory bucket, see
(c.2 in lifecycle.md)), for a bucket policy allow that names the IAM role ARN,
is:

```
(identity policy OR bucket policy)
  AND permissions boundary (if attached)
  AND session policy (if present)
  AND NOT explicitly denied anywhere
```

The OR: "If either the identity-based policy or the resource-based policy
within the same account allows the request and the other doesn't, the request
is still allowed."
([policy-eval-basics](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic_policy-eval-basics.html)). A permissions boundary adds an **AND**:
"The effective permissions are the intersection of both policy types."
([access_policies_boundaries](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)),
said there of an identity policy and a boundary. For a resource-based policy the
same page depends on the principal it names: "resource-based policies that
grant permissions to an IAM role ARN are limited by an implicit deny in a
permissions boundary or session policy", but within the same account a grant
to "an IAM user ARN (that is not an AWS STS federated user principal session)"
is "not limited by an implicit deny in an identity-based policy or permissions
boundary". Also within the same account, "resource-based policies that grant
permissions to an IAM role session ARN grant permissions directly to the
assumed role session. Permissions granted directly to a session are not
limited by an implicit deny in an identity-based policy, a permissions
boundary, or session policy." So read the bucket policy's principal (the role
ARN, the role session ARN or a user ARN) before applying the AND. Unless the bucket policy's allow
names a user ARN or the role session ARN, a same-account 403 whose identity policy looks correct can come from
the permissions boundary or the session policy, so check both before
concluding the bucket policy is at fault. An explicit deny in either still
applies to every principal (the first rule of (a)). A session policy applies when the session was created with one:
"You can pass inline or managed session policies to this operation"
([AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html)).

### (a.3) The layer walk

On a general purpose bucket (for a directory bucket, see (c.2 in lifecycle.md)), use
`GetBucketPolicy`, `GetBucketAcl`, `GetBucketOwnershipControls`,
`GetPublicAccessBlock`, `GetBucketEncryption`, `GetAccessPoint` /
`GetAccessPointPolicy`, and CloudTrail `LookupEvents` (one lookup attribute
per call, then the events whose errorCode is AccessDenied) to source each
check. `LookupEvents` "Looks up management events or CloudTrail Insights
events that are captured by CloudTrail."
([LookupEvents](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html)).
An S3 object call such as `GetObject` or `PutObject` is a data event, and "The
CloudTrail Event history doesn't record data events."
([cloudtrail-logging-s3-info](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)),
so `LookupEvents` cannot show a denied object call. It can show a denied AWS
Key Management Service (AWS KMS) call such as `Decrypt`: "You cannot exclude AWS KMS or Amazon RDS Data API
events from event history"
([view-cloudtrail-events](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html)).
Two optional reads also source checks: on an
access-denied diagnosis, `GetBucketRequestPayment` when Requester Pays could
explain the denial (layer 11), and `ListAccessPoints` when access points matter
and none is named (layer 10). If either call is refused, use the fallback in
section (i) in cross-family-checks.md. Walk in the order of (a.1):

1. **Block Public Access (pre-check)** - `GetPublicAccessBlock`.
   "The IgnorePublicAcls setting causes Amazon S3 to ignore all public ACLs on
   a bucket and any objects that it contains" (troubleshoot-403-errors).
   `RestrictPublicBuckets` "restricts access to an access point or bucket with
   a public policy to only AWS service principals and authorized users within
   the bucket owner's account and access point owner's account"
   (access-control-block-public-access). For a request through an access point,
   read its setting too: the [GetAccessPoint](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetAccessPoint.html)
   response carries its `PublicAccessBlockConfiguration`; read it or ask for it
   by the access point owner rule (a.4 in access-points-requester-pays-grants.md). The account setting is not readable
   under the default role (see the read-or-ask block at the end of this
   section).
2. **VPC endpoint policy** - the endpoint policy must allow the action and the
   resource: the 403 page has its own clause for it, `no VPC endpoint policy
   allows the <action> action`. Read it by the VPC endpoint row of (i) in cross-family-checks.md;
   when no endpoint can be read, take it from the enhanced message or ask the
   user for the endpoint policy.
3. **Caller-account policies together** - the identity policy, permissions
   boundary and session policy, as (a.2) combines them with the bucket policy
   for the principal that policy names. An identity policy allow must cover the
   action on the resource ARN (on a general purpose bucket, an object action
   needs the `/*` object ARN, not the bucket ARN; directory bucket:
   c.2 in lifecycle.md). On a general purpose bucket, a `GetObject` that names
   a version needs another action: "If you include a versionId in your request
   header, you must have the s3:GetObjectVersion permission to access a
   specific version of an object. The s3:GetObject permission is not required
   in this scenario." ([GetObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)).
   No explicit deny in any of the caller-account policies or in an SCP
   (the first rule of (a)). Read the caller's policies and boundary by the role and
   user rows of (i) in cross-family-checks.md.
4. **Resource control policy** - an Organizations RCP attached above the
   bucket's own account can deny the request no matter what the bucket policy
   says. Readable only by the Organizations row of (i) in cross-family-checks.md; the enhanced message
   names it as `with an explicit deny in a resource control policy, with policy
   ARN: ...`, and only an explicit RCP clause is documented. Otherwise ask the
   Organizations administrator.
5. **Bucket owner explicit deny** - shapes to look for (this skill's examples): deny when
   `aws:SecureTransport=false`, deny when an SSE header is missing, deny by
   `aws:PrincipalOrgID`, deny by source VPC or source IP.
6. **Resource owner allow** (directory bucket: c.2 in lifecycle.md) - a bucket policy `Allow`
   covering this principal, action, and resource ARN. On a general purpose
   bucket, cross-account requires an allow on BOTH sides: the caller's identity
   policy AND the bucket policy. "an IAM principal needs permission from both
   the parent AWS account to which it belongs and the AWS account that owns the
   resource." (how-s3-evaluates-access-control).
   For an Amazon CloudFront origin with origin access control, [Restrict access
   to an Amazon S3 origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)
   says: "Use an S3 bucket policy to allow the CloudFront service principal
   (cloudfront.amazonaws.com) to access the bucket. Use a Condition element in
   the policy to allow CloudFront to access the bucket only when the request is
   on behalf of the CloudFront distribution that contains the S3 origin." and,
   for SSE-KMS objects, "To give the CloudFront distribution permission to use
   the KMS key, add a statement to the KMS key policy." Read the distribution
   with `GetDistributionConfig` and `GetOriginAccessControl` (IAM actions
   `cloudfront:` of the same names, [list_amazoncloudfront](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazoncloudfront.html),
   allowed by `AIDevOpsAgentAccessPolicy` version 19); if either is refused, ask the user for the distribution's
   origin settings and mark that check **not performed**.
7. **ACL / Object Ownership** - `GetBucketOwnershipControls`. Under Bucket
   owner enforced, "ACLs no longer affect permissions to data in the S3
   bucket", so an ACL-based grant the caller expected will not apply. Under
   Object writer, "The AWS account that uploads an object owns the object"
   ([about-object-ownership](https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html)),
   and for such an object S3 "evaluates the subset of policies owned by the
   object owner" (how-s3-evaluates-access-control), so the bucket owner can
   be denied without an object ACL grant.
8. **Encryption, AWS KMS** - `GetBucketEncryption`. Split the requirement by
   operation (this skill's advice: granting the wrong one looks correct and
   still denies):
   - "To successfully make a PutObject request to encrypt an object with an
     AWS KMS key to Amazon S3, you need kms:GenerateDataKey permissions on the
     key. To download an object encrypted with an AWS KMS key, you need
     kms:Decrypt permissions for the key." A multipart upload needs "the
     kms:GenerateDataKey and kms:Decrypt permissions for the key"
     ([UsingKMSEncryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/UsingKMSEncryption.html)).
   - **Cross-account** requires the caller's IAM policy AND the KMS key policy
     to both allow: "AWS allows the request only if both account policy
     evaluations allow the" request
     ([evaluation-logic-cross-account](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic-cross-account.html)).
   - **The AWS managed key cannot serve another account:** "Objects encrypted
     using SSE-KMS with AWS managed keys can't be shared cross-account. If you
     need to share SSE-KMS data cross-account, you must use a customer managed
     key from AWS KMS." (UsingKMSEncryption). `DescribeKey` tells them apart by
     `KeyManager` ("KMS keys in your AWS account are either customer managed or
     AWS managed.", [KeyMetadata](https://docs.aws.amazon.com/kms/latest/APIReference/API_KeyMetadata.html)):
     for `AWS`, the fix is a customer managed key, not a key policy change.
   - **Use the full KMS key ARN, not an alias, across accounts:** "If you use a
     KMS key alias instead, AWS KMS resolves the key within the requester’s
     account." (UsingKMSEncryption).
   - **Key policy with only the account statement:** "Unless the key policy
     explicitly allows it, you cannot use IAM policies to allow access to a KMS
     key." and "The default key policy enables IAM policies."
     ([key-policies](https://docs.aws.amazon.com/kms/latest/developerguide/key-policies.html)).
     When `GetKeyPolicy` shows only the statement that page names "Allows
     access to the AWS account and enables IAM policies", read which account
     the caller is in. That statement "gives the AWS account that owns the KMS
     key permission to use IAM policies to allow access to all AWS KMS
     operations on the KMS key"
     ([key-policy-default](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html)).
     For a caller in the key's own account, the caller's IAM policy or a grant
     must allow the KMS action ("You can also use IAM policies and grants to
     control access to the KMS key", key-policies), so read both. For a caller
     in another account, see the Cross-account bullet above: the key policy
     must allow the caller's account too.
   A valid `s3:GetObject` allow still returns 403 when KMS decrypt is denied.
   Read `KeyState` with `DescribeKey` too. The [key state](https://docs.aws.amazon.com/kms/latest/developerguide/key-state.html)
   table marks `Decrypt` and `GenerateDataKey` as failing on a Disabled key
   (its note: "DisabledException: <key ARN> is disabled.") and on a key pending
   deletion, so in those states no policy change makes the call succeed (this
   skill's reading of the table). The same table allows `EnableKey` on a
   Disabled key and `CancelKeyDeletion` on a key pending deletion: give the one
   that applies as a step for the key owner, not one the agent takes. To find
   the key's `DisableKey` event first, [Logging AWS KMS API calls with AWS
   CloudTrail](https://docs.aws.amazon.com/kms/latest/developerguide/logging-using-cloudtrail.html)
   says "To search CloudTrail log entries, use the CloudTrail console or the
   CloudTrail LookupEvents operation." and that "the responseElements.keyId
   value in the DisableKey log entry includes the key ARN of the disabled KMS
   key." This is a lookup of its own, by the event name `DisableKey`, not the
   AccessDenied lookup of (a.3): the same page says "CloudTrail supports
   numerous attribute values for filtering your search, including event name".
   Read the key policy, key state and grants by the KMS row of (i) in cross-family-checks.md.
9. **Object Lock** (`GetObjectLockConfiguration`) - a retention period or legal
   hold blocks deleting or overwriting the locked object version, a request that
   names that version ID: "Placing a retention period or a legal hold on an
   object protects only the version that's specified in the request. Retention
   periods and legal holds don't prevent new versions of the object from being
   created, or delete markers to be added on top of the object." In governance
   mode, "users can't overwrite or delete an object version or alter its lock
   settings unless they have special permissions"
   ([object-lock-overview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-overview.html)).
10. **Access point policy - all three conditions must hold** (see a.4 in access-points-requester-pays-grants.md;
    directory bucket: c.2 in lifecycle.md).
11. **Requester Pays** - see (a.5 in access-points-requester-pays-grants.md).
12. **S3 Access Grants** - see (a.6 in access-points-requester-pays-grants.md). This skill checks it before auditing
    `s3:GetObject`, because on an Access Grants path the grantee needs
    `s3:GetDataAccess` (a.6 in access-points-requester-pays-grants.md).
13. **Object missing / cross-account ownership** (directory bucket: c.2 in lifecycle.md) - on a
    general purpose bucket, a 403 (not 404) is returned to principals lacking
    `s3:ListBucket` when the key does not exist, masking a missing object as
    access-denied: "If you don't have s3:ListBucket permissions, then you
    receive an Access Denied error instead of a 404 Not Found error."
    ([s3-troubleshoot-403](https://repost.aws/knowledge-center/s3-troubleshoot-403)). Cross-account object ownership (step 7) can also present as
    a bucket-owner 403.

**Which layers this skill reads, and which it must ask for.** On a general
purpose bucket, read with an API: the bucket policy, bucket ACL, Object
Ownership, the **bucket's** Block Public Access, encryption configuration, versioning, replication configuration,
lifecycle configuration, Object Lock, location, the request metrics, event
notification and inventory configurations where a family section reads them,
a named access point (its Block Public Access included) and
its policy when the access point owner rule (a.4 in access-points-requester-pays-grants.md) says to read them, and, for a
403 from a CloudFront origin, the distribution and its origin access control
(`GetDistributionConfig`, `GetOriginAccessControl`, layer 6). Read with
the policy reads of section (i) in cross-family-checks.md: the KMS key policy,
key state and grants; the caller's role or user policies and permissions
boundary; the replication and Batch Operations role policies; the VPC endpoint
policy; and SCPs and RCPs where (i) in cross-family-checks.md allows. Also read, on an access-denied
diagnosis: the Requester Pays setting (`GetBucketRequestPayment`) when
Requester Pays could explain the denial, and the account's access points
(`ListAccessPoints`) when access points matter and none is named; if either
call is refused, use the fallback in (i) in cross-family-checks.md. Ask the user for, and mark **not
performed** if not supplied: any read that is refused (for a refused CloudFront
read, the distribution's origin settings, layer 6); any policy, key, role or
access point in an account the agent cannot read; and the reads (i) in cross-family-checks.md lists as
not in the default role, among them the account-level Block Public Access
settings, the session policy, Batch Replication job status and Access Grants
grant and location lists; and any directory-bucket configuration
(c.2 in lifecycle.md). This skill does not read a cross-account caller's identity
policy: say so, and, on a general purpose bucket, name both sides of the
cross-account requirement as candidates.
