# S3 Failure Diagnosis - Access-Denied (403): Access Points, Requester Pays, Access Grants and 400s

These sections continue tree (a) in access-denied.md; walk them after (a.3 in access-denied.md).

### (a.4) Access points: three requirements and three ARN shapes

"For an application or user to be able to access objects through an access
point, both the access point and the underlying bucket or Amazon FSx file
system must permit the request."
([access-points-policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-policies.html)).
This skill splits that into three requirements; allowing only two still
denies:

1. The requester's **identity policy** allows the action against the **access
   point ARN** (object actions need the `/object/<key>` suffix). The underlying
   bucket's permission comes from the bucket policy, requirement 3, not from a
   second identity-policy grant on the bucket ARN.
2. The **access point policy** allows the principal.
3. The **bucket policy** allows the access point, typically through an
   `s3:DataAccessPointAccount` condition (or an access-point-ARN condition).

The three access point types are **different ARN services**, and a policy
written against the wrong shape matches nothing silently (an access point of a
directory bucket has its own shape; see (c.2 in lifecycle.md)):

| Type | Resource ARN shape |
|---|---|
| Access point (standard) | `arn:aws:s3:<region>:<account>:accesspoint/<name>` |
| Multi-Region Access Point | `arn:aws:s3::<account>:accesspoint/<alias>` (no region) |
| Object Lambda Access Point | `arn:aws:s3-object-lambda:<region>:<account>:accesspoint/<name>` |

Object actions append `/object/<key-or-prefix>` to the access point ARN.

**Access point owner rule.** An access point can belong to a different account
than its bucket (a cross-account access point), and an access point is in the
account that owns it. `GetAccessPoint` and `GetAccessPointPolicy` take the ID
of the account that owns the access point, so read a named standard access
point and its policy in its owner's account when it is in an account the agent
can read. When it is not, ask the user for its configuration and policy and
mark the check **not performed** if they are not supplied. For an access point
of a directory bucket, see (c.2 in lifecycle.md).

**ListAccessPoints reading.** `ListAccessPoints`
takes "The AWS account ID for the account that owns the specified access
points"
([ListAccessPoints](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_ListAccessPoints.html)),
so an access point owned by any other account does not appear in its result. It
also "Returns only access points attached to S3 buckets by default"
([ListAccessPoints](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_ListAccessPoints.html)),
and Multi-Region and Object Lambda Access Points have list calls of their own:
ListMultiRegionAccessPoints "Returns a list of the Multi-Region Access Points
currently associated with the specified AWS account"
([ListMultiRegionAccessPoints](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_ListMultiRegionAccessPoints.html)),
and ListAccessPointsForObjectLambda returns an `ObjectLambdaAccessPointList`
([ListAccessPointsForObjectLambda](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_ListAccessPointsForObjectLambda.html)).
So a result, empty or not, lists only access points of the account named in the
call and, by default, attached to buckets, and can miss the access point that
applies.
An access point the result lacks is not ruled out: a named standard access
point goes by the access point owner rule, a named Multi-Region or Object
Lambda Access Point goes by the next paragraph, and when none is named and no
listed access point explains the denial, ask the user for the access point
name, as when the call is refused.

Multi-Region and Object Lambda Access Points have their own reads. The Service
Authorization Reference lists `s3:GetMultiRegionAccessPoint` ("Grants
permission to return configuration information about the specified
Multi-Region Access Point") and `s3:GetMultiRegionAccessPointPolicy` ("Grants
permission to return the access point policy associated with the specified
Multi-Region Access Point") on the resource type `multiregionaccesspoint*`, and
on the resource type `objectlambdaaccesspoint*`,
`s3:GetAccessPointForObjectLambda` and `s3:GetAccessPointPolicyForObjectLambda`,
the second described as "Grants permission to return the access point policy
associated with the specified object lambda enabled access point"
([list_amazons3](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazons3.html)).
The default agent role's managed policy, [AIDevOpsAgentAccessPolicy](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html)
(checked against versions 17 and 19; version 19 has been the default version
since 2026-12-17), grants all four. Read a named Multi-Region or Object Lambda
Access Point and its policy by the access point owner rule above, and ask the
user for them, marking the check **not performed** if they are not supplied,
when it is in an account the agent cannot read. `GetMultiRegionAccessPoint`
"will always be routed to the US West (Oregon) Region"
([GetMultiRegionAccessPoint](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetMultiRegionAccessPoint.html)).
For a Multi-Region Access Point, ask for its name: the ARN carries
the alias, and "The name of the Multi-Region Access Point is different from the
alias"
([GetMultiRegionAccessPoint](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetMultiRegionAccessPoint.html)).

### (a.5) Requester Pays: more than the header

- **Header rule.** An authenticated request from a requester other than the
  bucket owner must carry `x-amz-request-payer` in one of two forms: "To access
  objects in Requester Pays buckets, requests must include one of the following"
  ([ObjectsinRequesterPaysBuckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ObjectsinRequesterPaysBuckets.html)).
  Either form meets the rule: "For DELETE, GET, HEAD, POST, and PUT requests",
  `x-amz-request-payer: requester` in the header (CLI:
  `--request-payer requester`), or "For signed URLs, include
  x-amz-request-payer=requester in the request" (same page).
  "If x-amz-request-payer is not in the request, Amazon S3 returns a 403 error"
  (same page).
  - **Header rule scope.** The rule applies only to an authenticated request
    from a requester other than the bucket owner.
    - The bucket owner is exempt: "Bucket owners do not need to add
      x-amz-request-payer to their requests" (same page).
    - A request made with a presigned URL is a request from the principal who
      signed the URL: "The credentials used by the presigned URL are those of
      the AWS Identity and Access Management (IAM) principal who generated the
      URL"
      ([using-presigned-url](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)).
      So a URL the bucket owner presigned is a bucket owner request, which the
      exemption covers: "The bucket owner is charged each time the requester
      uses a presigned URL that uses the bucket owner's credentials"
      ([RequesterPaysExamples](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysExamples.html)).
      A URL another principal presigned is that principal's request and must
      meet the rule.
    - An anonymous (unsigned) request cannot meet the rule: no header value
      rescues it (next bullet).
  - **Header rule fix.** For an authenticated request that breaks the rule,
    send `x-amz-request-payer: requester` in the header of a DELETE, GET,
    HEAD, POST or PUT request, or `x-amz-request-payer=requester` in a signed
    URL. For an anonymous request,
    send an authenticated request instead, which must then meet the rule unless
    it is from the bucket owner: "You must authenticate all requests involving
    Requester Pays buckets"
    ([RequesterPaysBuckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysBuckets.html)).
- **Anonymous requests are not supported at all** on a Requester Pays bucket:
  "If you enable Requester Pays on a general purpose bucket, anonymous access to
  that bucket is not allowed" (RequesterPaysBuckets). No header value rescues an
  unsigned request; the header rule fix (first bullet) is an authenticated
  request.
- A Requester Pays bucket **cannot be a server access logging target**, in
  either direction: the page lists "Using a Requester Pays bucket as the target
  bucket for end-user logging, or vice versa" (RequesterPaysBuckets).
- For cost questions, quote the three pages. The 403 troubleshooting page: "For
  access denied (HTTP 403 Forbidden) errors, Amazon S3 doesn't charge the bucket
  owner when the request is initiated outside of the bucket owner's individual
  AWS account or the bucket owner's AWS organization", and, in its Requester
  Pays section, "When Requester Pays is enabled for a bucket, the bucket owner
  is not charged for requests made by other AWS accounts"
  ([troubleshoot-403-errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)).
  The Requester Pays page: "the bucket owner is charged for the request" when
  "The request returns an AccessDenied (HTTP 403 Forbidden) error and the
  request is initiated inside the bucket owner's individual AWS account or AWS
  organization"
  ([RequesterPaysBuckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysBuckets.html)).
  The page on downloading objects from Requester Pays buckets: "If
  x-amz-request-payer is not in the request, Amazon S3 returns a 403 error and
  charges the bucket owner for the request"
  ([ObjectsinRequesterPaysBuckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ObjectsinRequesterPaysBuckets.html)).
  That page names no account or organization condition. Where the pages differ
  for the request at hand, say so and do not state who is charged. They differ,
  for example, for a 403 on a request without `x-amz-request-payer` from outside
  the bucket owner's account or organization, and for a 403 from another AWS
  account inside the bucket owner's organization.
- **Payer reading.** `GetBucketRequestPayment` returns `Payer`, either
  `Requester` or `BucketOwner`. `Payer: Requester` with a failing request that
  broke the header rule (first bullet), or with an anonymous failing request
  (second bullet), confirms Requester Pays as the cause; name the header rule
  fix. A request from the bucket owner, which the header rule exempts, is not
  explained by it.
  `Payer: BucketOwner` is the default, a bucket that is not Requester Pays, and
  rules Requester Pays out.
  Both readings hold only for a failing request made after the setting that was
  read took effect: "You can configure a bucket to be BucketOwner or Requester
  at any time. However, there might be a few minutes before the new
  configuration value takes effect"
  ([RequesterPaysExamples](https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysExamples.html)).
  When the setting changed within a few minutes of the failing request, the
  read may not show the setting that request met: treat Requester Pays as a
  candidate, as when the call is refused.

Note the permission boundary of this skill: `s3:GetBucketRequestPayment` is not
granted under the default agent role (section (i) in cross-family-checks.md). It is also a call only the
bucket owner can make: "To use this version of the operation, you must be the
bucket owner"
([GetBucketRequestPayment](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetBucketRequestPayment.html)).
For a bucket owned by an account other than the one making the call, treat the
call as refused and use the fallback in section (i) in cross-family-checks.md. When the call is refused,
Requester Pays is a **candidate**, not a confirmed finding, unless the user
supplies the setting.

### (a.6) S3 Access Grants is a separate access layer

`GetDataAccess` "Returns a temporary access credential from S3 Access Grants to
the grantee or client application", and "You must have the s3:GetDataAccess
permission to use this operation"
([GetDataAccess](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetDataAccess.html)).
So on an Access Grants path check the grantee for `s3:GetDataAccess`, not
`s3:GetObject` (this skill's rule: a grantee policy without `s3:GetObject` is
not the fault on that path).

Ask in Step 1 whether access is via Access Grants. Then split the failure. The
pages below give no complete list of causes, so these are not all of them.

**Credentials never issued** (the `GetDataAccess` call itself fails):
- the grantee identity is missing `s3:GetDataAccess`, or
- no grant covers that identity and that location, or a grant exists but its
  **prefix scope does not cover the requested key**, or
- the identifier in the grant does not match the session: "S3 Access Grants
  compares identifiers exactly, and the comparison is case sensitive"
  ([access-grants-grant-create](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-grant-create.html)),
  and "Group grants and grants that use an IAM Identity Center ID match
  federated users only when your IAM identity provider is configured for
  group-based access" (GetDataAccess), or
- AWS IAM Identity Center has no matching user: "If S3 Access Grants can't find
  the user, it denies the request. No grant applies, including grants for the
  IAM role." (GetDataAccess), or
- the IAM Identity Center instance uses a customer managed AWS Key Management Service (AWS KMS) key and "The
  IAM role that calls S3 Access Grants needs kms:Decrypt permission for the
  key, and the key policy must allow Identity Store to decrypt with the key"
  ([access-grants-directory-ids](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-directory-ids.html)), or
- the grant is in another account's instance shared through AWS Resource Access
  Manager (AWS RAM) and the request kept the default scope: "With SELF, the AWS
  account ID you pass in the request must be the account that owns the data",
  and "If instances from other accounts are shared with you through AWS
  Resource Access Manager (AWS RAM), you can set instanceScope to ALL"
  ([access-grants-credentials](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-credentials.html)), or
- the **location's IAM role trust policy** lacks what S3 Access Grants needs to
  assume it, since "S3 Access Grants assumes this IAM role to vend temporary
  credentials"
  ([access-grants-location-register](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-location-register.html)):
  "The IAM role that S3 Access Grants assumes must have the following
  permissions specified in the trust policy when registering the location:
  sts:AssumeRole, for directory users or groups sts:SetContext, and for IAM
  users or roles sts:SetSourceIdentity." (GetDataAccess).

**Credentials issued but S3 rejects the request:**
- the IAM role registered with the Access Grants **location** lacks the
  underlying S3 permissions on the bucket, or, for SSE-KMS data, the AWS KMS
  permissions that access-grants-location-register's example adds ("If you use
  server-side encryption with AWS Key Management Service (AWS KMS) keys to
  encrypt your data, the following example includes the necessary AWS KMS
  permissions for the IAM role in the policy": `kms:Decrypt` and
  `kms:GenerateDataKey`), or
- the S3 request is not signed with the vended credentials: "After a grantee
  obtains temporary credentials through their access grant, they can use these
  temporary credentials to call Amazon S3 API operations to access your data"
  ([access-grants-get-data](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-get-data.html)),
  so ask which credentials signed the failing request, or
- the vended credentials expired: "The default value is 3600 seconds (1 hour),
  but the requester (the grantee) can specify a range from 900 seconds (15
  minutes) up to 43200 seconds (12 hours)." (access-grants-credentials). The
  [S3 error code list](https://docs.aws.amazon.com/AmazonS3/latest/API/API_Error.html)
  gives `ExpiredToken` ("The provided token has expired.", HTTP 400 Bad
  Request); without the code, ask when the credentials were issued and which
  `durationSeconds` was requested, or
- a **READ** grant is being used for a write.

When the user gives the location ID, `GetAccessGrantsLocation`
(`s3:GetAccessGrantsLocation`, in the default role) returns its `IAMRoleArn`;
read that role by the role row of (i) in cross-family-checks.md. The grant and
location lists are not readable (i) in cross-family-checks.md.

### (a.7) Not every failure in this family is a 403

Under `BlockPublicAcls`, "If this setting is applied to an account, then
CreateBucket calls fail with an HTTP 400 (Bad Request) response if the request
includes a public ACL", while `PutBucketAcl`, `PutObjectAcl` and `PutObject`
calls with a public ACL "fail" and the page's example is the AccessDenied
clause in (a.0 in access-denied.md) ([troubleshoot-403-errors](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html)). Route a 400 accompanied by a public-ACL
header (`x-amz-acl: public-read`, `public-read-write`, or an equivalent grant
header) into this tree rather than treating it as a malformed request.

**Fix output:** name the exact layer and statement that denied, and the minimal
allow to add (or explicit deny to scope down), presented as review-only
guidance. When the enhanced message named a layer, say so and say that it
outranks the control-plane reads.
