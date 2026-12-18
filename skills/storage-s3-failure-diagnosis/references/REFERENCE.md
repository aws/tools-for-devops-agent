# S3 Failure Diagnosis - Decision Trees

Four control-plane, read-only decision trees, plus four cross-family modules:
false-signal suppression (e), the service-event pre-check (f), hard-stop
referrals (g), and the escalation-readiness packet (h), and two lookup sections:
read permissions for the Step 2 calls (i) and severity definitions (j). Each tree
walks from the reported symptom to a root cause and a recommend-only fix. No
data-plane call appears anywhere.

---

## (a) Access-Denied (403) Decision Tree

S3 authorization is a layered evaluation. The mental model:

- **Any explicit `Deny` anywhere wins immediately.**
- **Absent an explicit deny, the principal needs an explicit `Allow`** from an
  applicable policy; if none applies, the result is an **implicit deny**.

### (a.0) Read the error message FIRST: enhanced context strings

Since August 2024 S3 emits an enhanced 403 message that names the policy type
that produced the denial. This is stronger evidence than any control-plane read
in this skill, because it comes from the authorization decision itself. Full
message shape:

```
User <user-arn> is not authorized to perform <action> on "<resource-arn>"
because <context>
```

Match the `<context>` clause against this table and branch straight to that
layer instead of walking all thirteen layers:

| Context clause in the customer's error | Layer, and deny type |
|---|---|
| `no service control policy allows the <action> action` | Organizations SCP, implicit |
| `with an explicit deny in a service control policy` | Organizations SCP, explicit |
| `with an explicit deny in a resource control policy, with policy ARN: ...` | Organizations RCP, explicit. No implicit RCP clause is documented. |
| `no VPC endpoint policy allows the <action> action` | VPC endpoint policy, implicit |
| `with an explicit deny in a VPC endpoint policy` | VPC endpoint policy, explicit |
| `no permissions boundary allows the <action> action` | Permissions boundary, implicit |
| `with an explicit deny in a permissions boundary` | Permissions boundary, explicit |
| `no session policy allows the <action> action` | Session policy, implicit |
| `with an explicit deny in a session policy` | Session policy, explicit |
| `no resource-based policy allows the <action> action` | Bucket or access point policy, implicit |
| `with an explicit deny in a resource-based policy` | Bucket or access point policy, explicit |
| `no identity-based policy allows the <action> action` | IAM identity policy, implicit |
| `with an explicit deny in an identity-based policy` | IAM identity policy, explicit |

Two clauses are their own shape rather than a policy type: a `BlockedEncryptionTypes`
SSE-C block, and the Block Public Access settings. `BlockPublicAcls` and
`BlockPublicPolicy` print their own text; `IgnorePublicAcls` prints `no
resource-based policy allows ...` and `RestrictPublicBuckets` prints `with an
explicit deny in a resource-based policy`, so a resource-based-policy clause does
not prove the bucket policy is at fault.

Two behaviors to encode:

- These messages are emitted for **same-account and same-organization requests
  only**. For a cross-account or cross-organization caller, the message is
  absent by design and the full tree walk below is still required.
- **Absence of the message is not absence of a layer.** Never conclude "no SCP
  involved" from a message that does not mention one.
- Two cases where the message is absent even for a same-account or
  same-organization request: a denial by a **VPC endpoint policy** on a
  same-organization request, and a request to a **directory bucket**. In both,
  walk the full tree.

Record in Step 1 whether the enhanced message was present, and state in the
Step 5 report which layer it named.

### (a.1) Evaluation order, and the pre-check that runs ahead of the chain

S3 does not evaluate the layers in the order they are convenient to read. The
actual order:

0. **Block Public Access (BPA) settings override policies and ACLs that would
   grant public access.** Check BPA settings first. Settings live on the access
   point, the bucket and the account, and S3 applies the **most restrictive
   combination** of the three. Two of the four settings surface as policy clauses
   rather than as their own: `IgnorePublicAcls` denies implicitly and reports `no
   resource-based policy allows ...`, and `RestrictPublicBuckets` denies explicitly
   and reports `with an explicit deny in a resource-based policy`. So do not
   conclude from a resource-based-policy clause that the bucket policy is at fault.
1. **VPC endpoint policy** - if the request traverses a Gateway or Interface VPC
   endpoint, the endpoint policy is evaluated before the caller's own policies.
2. **The caller's account policies, evaluated together in one step** - identity
   policy, permissions boundary, session policy, and Organizations SCP.
3. **The bucket owner's policies, for an explicit deny.**
4. **The resource owner's policies for the allow** - bucket policy and object
   ACLs.

### (a.2) Same-account is not a plain OR

The complete same-account rule is:

```
(identity policy OR bucket policy)
  AND permissions boundary (if attached)
  AND session policy (if present)
  AND NOT explicitly denied anywhere
```

A permissions boundary and a session policy each add an **AND** constraint
inside the caller's own evaluation. A same-account 403 whose identity policy
looks correct is very often one of those two, so check both before concluding
the bucket policy is at fault. A session policy applies whenever the caller is
using credentials from `AssumeRole` with a passed policy, or federation.

### (a.3) The layer walk

Use `GetBucketPolicy`, `GetBucketAcl`, `GetBucketOwnershipControls`,
`GetPublicAccessBlock`, `GetBucketEncryption`, `GetAccessPoint` /
`GetAccessPointPolicy`, and CloudTrail `LookupEvents` (errorCode=AccessDenied)
to source each check. Two optional reads also source checks: on an
access-denied diagnosis, `GetBucketRequestPayment` when Requester Pays could
explain the denial (layer 11), and `ListAccessPoints` when access points matter
and none is named (layer 10). If either call is refused, use the fallback in
section (i). Walk in the order of (a.1):

1. **Block Public Access (pre-check)** - `GetPublicAccessBlock`.
   `IgnorePublicAcls` causes public ACL grants to be ignored (breaks flows that
   relied on a public ACL). `RestrictPublicBuckets` limits a public bucket
   policy to AWS service principals and to users in the bucket owner's and
   access point owner's accounts, and rejects anonymous calls. S3 applies the
   most restrictive combination of the access point, bucket and account
   settings; the account setting is not readable under the default role (see
   the read-or-ask block at the end of this section).
2. **VPC endpoint policy** - the endpoint policy must allow the action and the
   resource. A restrictive endpoint policy denies even when bucket and IAM
   allow. Not readable by this skill from the S3 side; take it from the enhanced
   message or ask the user for the endpoint policy.
3. **Caller-account policies together** - identity policy allow for the action
   on the resource ARN (an object action needs the `/*` object ARN, not the
   bucket ARN), no identity-side deny, permissions boundary allows, session
   policy allows, no SCP deny. An SCP deny cannot be overridden by any resource
   or identity policy.
4. **Resource control policy (RCP)** - an Organizations RCP attached above the
   bucket's own account can deny the request no matter what the bucket policy
   says. Not readable by this skill; the enhanced message names it as `with an
   explicit deny in a resource control policy, with policy ARN: ...`, and only an
   explicit RCP clause is documented. Otherwise ask the Organizations
   administrator.
5. **Bucket owner explicit deny** - common shapes: deny when
   `aws:SecureTransport=false`, deny when an SSE header is missing, deny by
   `aws:PrincipalOrgID`, deny by source VPC or source IP.
6. **Resource owner allow** - a bucket policy `Allow` covering this principal,
   action, and resource ARN. Cross-account requires an allow on BOTH sides: the
   caller's identity policy AND the bucket policy.
7. **ACL / Object Ownership** - `GetBucketOwnershipControls`. If
   `BucketOwnerEnforced`, ACLs are disabled and access is policy-only, so an
   ACL-based grant the caller expected will not apply. If ownership is
   `ObjectWriter`, a cross-account uploaded object may be owned by the writer
   and the bucket owner can be denied without an object ACL grant.
8. **Encryption (KMS)** - `GetBucketEncryption`. Split the requirement by
   operation, because granting the wrong one looks correct and still denies:
   - **Read** needs `kms:Decrypt`.
   - **Write** needs `kms:Encrypt` AND `kms:GenerateDataKey`.
   - **Cross-account** requires the caller's IAM policy AND the KMS key policy
     to both allow.
   - **Cross-account policies must reference the full KMS key ARN, not an
     alias.** An alias resolves in the caller's account, not the key owner's, so
     an alias-based grant silently matches nothing.
   A valid `s3:GetObject` allow still returns 403 when KMS decrypt is denied.
9. **Object Lock** - a retention period or legal hold denies delete and
   overwrite operations even for otherwise-authorized principals
   (`GetObjectLockConfiguration`).
10. **Access point policy - all three conditions must hold** (see a.4).
11. **Requester Pays** - see (a.5).
12. **S3 Access Grants** - see (a.6). Check this BEFORE auditing `s3:GetObject`,
    because on an Access Grants path `s3:GetObject` is the wrong action to look
    for.
13. **Object missing / cross-account ownership** - a 403 (not 404) is returned
    to principals lacking `s3:ListBucket` when the key does not exist, masking a
    missing object as access-denied. Cross-account object ownership (step 7) can
    also present as a bucket-owner 403.

**Which layers this skill reads, and which it must ask for.** Read with an API:
the bucket policy, bucket ACL, Object Ownership, the **bucket's** Block Public
Access, encryption configuration, versioning, replication configuration,
lifecycle configuration, Object Lock, location, and a named standard access
point and its policy when the access point owner rule (a.4) says to read them.
Also read, on an access-denied diagnosis: the Requester Pays setting
(`GetBucketRequestPayment`) when Requester Pays could explain the denial, and
the account's access points (`ListAccessPoints`) when access points matter and
none is named; if either call is refused, use the fallback in section (i). Ask
the user for, and mark **not performed** if not supplied: the account-level
Block Public Access settings, the KMS key policy, the caller's identity policy,
permissions boundary and session policy, any SCP or RCP, the replication and
Batch Operations role policies, the VPC endpoint policy, Batch Replication job
status, Access Grants grants and locations, the configuration and policy of a
standard access point that is not in an account the agent can read (the access
point owner rule, a.4), the configuration and policy of a
Multi-Region or Object Lambda Access Point (a.4), and any directory-bucket
configuration. This skill does not read a cross-account caller's identity
policy: say so, and name both sides of the cross-account requirement as
candidates.

### (a.4) Access points: three requirements and three ARN shapes

Access point access requires all three of these, and allowing only two still
denies:

1. The requester's **identity policy** allows the action against the **access
   point ARN** (object actions need the `/object/<key>` suffix). The underlying
   bucket's permission comes from the bucket policy, requirement 3, not from a
   second identity-policy grant on the bucket ARN.
2. The **access point policy** allows the principal.
3. The **bucket policy** allows the access point, typically through an
   `s3:DataAccessPointAccount` condition (or an access-point-ARN condition).

The three access point types are **different ARN services**, and a policy
written against the wrong shape matches nothing silently:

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
mark the check **not performed** if they are not supplied.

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
(v17), grants all four, but this skill does not call them, so ask the user for
the configuration and policy of a Multi-Region or
Object Lambda Access Point and mark the check **not performed** if they are not
supplied. For a Multi-Region Access Point, ask for its name: the ARN carries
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
  either direction.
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
granted under the default agent role (section (i)). It is also a call only the
bucket owner can make: "To use this version of the operation, you must be the
bucket owner"
([GetBucketRequestPayment](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetBucketRequestPayment.html)).
For a bucket owned by an account other than the one making the call, treat the
call as refused and use the fallback in section (i). When the call is refused,
Requester Pays is a **candidate**, not a confirmed finding, unless the user
supplies the setting.

### (a.6) S3 Access Grants is a separate access layer

Access Grants maps identities to bucket or prefix locations and returns scoped
temporary credentials. The grantee needs **`s3:GetDataAccess`**, NOT
`s3:GetObject`. An agent auditing for `s3:GetObject` on an Access Grants path
will report a correct policy as broken.

Ask in Step 1 whether access is via Access Grants. Then split the failure:

**Credentials never issued** (the `GetDataAccess` call itself fails):
- the grantee identity is missing `s3:GetDataAccess`, or
- no grant covers that identity and that location, or
- a grant exists but its **prefix scope does not cover the requested key**.

**Credentials issued but S3 rejects the request:**
- the IAM role registered with the Access Grants **location** lacks the
  underlying S3 permissions on the bucket, or
- that role's **trust policy** does not allow the Access Grants service to
  assume it, or
- a **READ** grant is being used for a write.

### (a.7) Not every failure in this family is a 403

A request that tries to set a **public ACL** while Block Public Access is
rejecting public ACLs returns **400**, not 403. Route a 400 accompanied by a
public-ACL header (`x-amz-acl: public-read`, `public-read-write`, or an
equivalent grant header) into this tree rather than treating it as a malformed
request.

**Fix output:** name the exact layer and statement that denied, and the minimal
allow to add (or explicit deny to scope down), presented as review-only
guidance. When the enhanced message named a layer, say so and say that it
outranks the control-plane reads.

---

## (b) Replication Decision Tree

Sources: `GetBucketReplication`, `GetBucketVersioning`, `GetBucketEncryption`,
and CloudWatch `ReplicationLatency`, `BytesPendingReplication`,
`OperationsPendingReplication`.

### (b.1) Record the configuration schema version first

The configuration returned by `GetBucketReplication` tells you which schema the
rule uses, and the schema changes the delete-marker default. A rule with a
top-level `Prefix` is V1; a rule with a `Filter` is V2. This is deterministic,
not a judgement call:

| Signal in the rule | Version | Delete-marker behavior | Other capabilities |
|---|---|---|---|
| Top-level `Prefix` element | **V1** | Replicates delete markers from user DELETE actions **by default**; never replicates lifecycle-generated delete markers | No tag filters, one destination per rule, no priority |
| `Filter` element | **V2** | Does **NOT** replicate delete markers unless `DeleteMarkerReplication` is explicitly `Enabled` | Prefix and tag filters, multiple destinations, rule priority, RTC, replication metrics |

**The console always writes V2.** So "deletes stopped propagating after we
recreated the rule in the console" is a V1 to V2 migration, not a defect. The
fix is to set `DeleteMarkerReplication: Enabled` on the V2 rule.

### (b.2) What replicates and what does not

**Replicated with the object data:** ACLs (when ownership translation is
configured), object tags, Object Lock retention, and legal hold.

**NOT replicated:**
- Objects that **predate the rule**. These require S3 Batch Replication (b.5).
- **Lifecycle actions.** Lifecycle is not replicated and must be configured
  independently on the destination bucket. A destination whose objects never
  transition or expire is a missing destination lifecycle configuration, not a
  replication fault.
- Objects already in **Glacier Flexible Retrieval or Deep Archive**, unless run
  through Batch Replication after a restore.
- An object that **is itself a replica** does not replicate onward by default.

**Misconception check - SSE-C objects DO replicate.** SSE-C replication is
automatic, needs no additional permissions and no special configuration. If
SSE-C objects are not replicating, the encryption type is **not** the cause;
apply the standard branches (filter match, versioning, rule status, role, KMS).

**Object Lock replication** requires a token in the replication configuration
plus `s3:GetObjectRetention` and `s3:GetObjectLegalHold` on the source. The
console does not support it, so it must be configured through the CLI with
`--token`.

### (b.3) The branch walk

1. **Versioning** - replication requires versioning enabled on source and
   destination. If off, no replication occurs.
2. **Rule status and filter** - is the matching rule `Enabled` (not
   `Disabled`)? Does its filter (prefix or tag) actually match the objects in
   question? A prefix written with a leading slash matches nothing.
3. **Replication IAM role** - the role in the configuration must be assumable by
   S3 and grant read on source plus replicate on destination. A broken role
   stalls everything.
4. **Destination ownership and KMS** - for a cross-account destination, check the
   destination bucket policy and owner override. If either side uses SSE-KMS,
   the configuration needs `SourceSelectionCriteria` (`SseKmsEncryptedObjects`)
   and a `ReplicaKmsKeyID`, and the replication role needs decrypt on the source
   key and encrypt on the destination key.
   **The KMS encryption context depends on Bucket Keys:** with S3 Bucket Keys
   enabled the encryption context is the **bucket** ARN; with Bucket Keys
   disabled it is the **object** ARN. A `kms:EncryptionContext` condition
   written for one and evaluated under the other denies.
5. **Existing objects** - rules act only on objects written AFTER the rule was created;
   existing objects require S3 Batch Replication. "Existing objects did not
   replicate" is almost always this; the fix is Batch Replication (b.5).
6. **Delete markers** - resolve with the V1/V2 table in (b.1) rather than
   guessing at a default.
7. **RTC, metrics, and whether "slow" is a defect** - Replication Time Control
   commits to **99.9% of objects within 15 minutes** (design target 99.99%).
   That commitment does **not** apply when the source request rate exceeds the
   S3 performance guidelines, or when the replication transfer rate exceeds the
   default **1 Gbps** quota (adjustable through Service Quotas). Destinations
   per source bucket and rules per bucket also have documented ceilings. Use
   `ReplicationLatency` and `BytesPendingReplication` /
   `OperationsPendingReplication` to tell **stalled** (flat-high pending,
   latency climbing, likely role/KMS/permission break) from **behind** (pending
   draining, latency within norms, likely a burst or a quota ceiling).

### (b.4) Cross-family consequence: a replication backlog blocks lifecycle

An object whose replication status is `PENDING` or `FAILED` is **not acted on by
lifecycle** (see c.1). So a replication backlog has a **cost** side effect: the
blocked objects keep accruing storage charges past their lifecycle eligibility
date. Any stalled-replication finding must state that consequence, and size it
if the volume is known.

### (b.5) Batch Replication

Batch Replication is the answer for pre-existing objects, and its own failures
are in scope for this tree.

**Two IAM roles are involved, not one.** A missing permission on either fails
the job, so check both:

| Role | Needs |
|---|---|
| Batch Operations role | `s3:PutObject` on the report bucket, read on the manifest, and `s3:InitiateReplication` |
| Replication role | The same source-read, destination-write, and KMS permissions as live replication |

**The status filter is the design of the job.** Choose deliberately:

| `ObjectReplicationStatuses` value | Replicates |
|---|---|
| `NONE` | Objects never replicated (the pre-rule backfill case) |
| `FAILED` | Objects that failed, after the underlying cause is fixed |
| `COMPLETED` | Backfill of a newly added destination |
| `REPLICA` | Pushes replicas onward |

Omitting the filter attempts everything in the manifest, and objects that are
already replicas fail.

**The four job errors worth naming, each with a distinct fix:**

| Symptom | Cause and fix |
|---|---|
| Manifest generation found no keys matching the filter | Objects are archived (restore first, below), or the prefix was written with a leading slash |
| The job report could not be written | `s3:PutObject` missing on the report bucket for the Batch Operations role |
| Completed with failures | The per-object completion report carries the real code; look it up in the replication failure-reason reference |
| Destination object count does not match | Manifest and rule-filter mismatch |

**Restore before replicating.** Glacier Flexible Retrieval and Deep Archive
objects, and Intelligent-Tiering objects in the archive tiers, must be restored
first with a Batch Operations restore job. This is the most common cause of the
empty-manifest error.

**Two operational constraints:** the manifest must live in the **same region as
the source bucket**, and **pause lifecycle for the duration** of the job, because
lifecycle acting concurrently can remove a delete marker before all versions
replicate and leave the two buckets divergent.

**Fix output:** the specific rule plus the missing permission, key, or
criterion; or a Batch Replication job specification (status filter, manifest
location, both roles) for the pre-existing backlog.

---

## (c) Lifecycle Decision Tree

Sources: `GetBucketLifecycleConfiguration`, `GetBucketVersioning`,
`GetBucketReplication`.

### (c.1) Replication status gates lifecycle - check this FIRST

**S3 Lifecycle takes no action on current or non-current versions of an object
whose replication status is `PENDING` or `FAILED`.** When the bucket has a
replication configuration, check replication health before walking any lifecycle
branch, because the reported symptom and the root cause are then in different
families.

- **`FAILED` does not release the block.** The object stays blocked until it
  reaches `COMPLETED`, and failed objects do not retry automatically.
- The blocked objects keep **accruing storage cost past their eligibility
  date**. A large blocked backlog is Medium or High by volume, not Low.
- **The unblock path is to fix the replication cause and then run Batch
  Replication** for the stuck objects (or delete them deliberately). Changing
  the lifecycle rule does nothing. Removing the replication configuration
  eventually clears the status for new objects.
- Identify affected objects from the failed-replication metric, an S3 Inventory
  report, or per-object metadata (customer-run, data-plane).

**Object Lock is the second blocker, and it is asymmetric.** Lifecycle can
expire a **current** version (creating a delete marker) but cannot expire a
**non-current** version while it is under an active retention period or legal
hold. A non-current-version expiration at 30 days on a bucket with 90-day
retention does nothing until day 90.

### (c.2) Bucket type check

On **S3 Express One Zone directory buckets**, lifecycle supports object
expiration and aborting incomplete multipart uploads **only**: no storage class
transitions, no versioning and therefore no non-current-version actions, and no
tag filters. Lifecycle also requires an explicit bucket policy allowing the
lifecycle service principal to create a session in read-write mode, and without
it **lifecycle silently does nothing**. That is a fully self-service fix behind
a symptom that looks like a service defect. Do not apply the general-purpose
tree to a directory bucket.

### (c.3) Rule and filter match

Confirm the rule filter (prefix, tag, size) matches the target objects. A
too-narrow filter is the most common "rule does nothing". A prefix written with
a leading slash matches nothing.

### (c.4) Conflict resolution precedence

When several rules match the same objects, S3 follows these rules. Source:
[How Amazon S3 handles conflicts in lifecycle
configurations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-conflicts.html).
Rules 1, 2 and 3 are its three general bullets; rule 4 is its shorter-expiration
sentence; rules 5 and 6 are its Intelligent-Tiering exception paragraph.

1. **Permanent deletion beats transition** when both are eligible at the same
   time.
2. **Transition beats delete-marker creation.**
3. **Glacier Flexible Retrieval beats Standard-IA or One Zone-IA** when an
   object is eligible for both on the same day.
4. **When two expiration policies overlap, the shorter expiration policy is
   honored.**
5. **Glacier Flexible Retrieval and Deep Archive beat Intelligent-Tiering.**
6. **Intelligent-Tiering beats every other transition destination.** A bucket
   with one rule to Standard-IA at 30 days and another to Intelligent-Tiering at
   30 days transitions to **Intelligent-Tiering**, which reliably surprises
   customers who expect the cheapest destination to win.

Outside these six rules, S3 picks the **least expensive** destination, which
is the page's stated criterion ("S3 Lifecycle transitions your objects to the
lower-cost storage class"). The docs publish no ordered list of destinations,
so do not assert one; name the two candidate destinations and the cost
comparison instead.

### (c.5) The 128 KB minimum, its override, and the regression trigger

- **Since September 2024, objects smaller than 128 KB do not transition to ANY
  storage class by default**, not only the infrequent-access classes. The
  Glacier branches inherit this.
- **Override:** add an explicit `ObjectSizeGreaterThan` or `ObjectSizeLessThan`
  filter to the rule, or set the transition-size-minimum default header on the
  configuration request. This is the recommendation to hand back.
- **The regression trigger.** Configurations created before that date keep the
  previous behavior **only until they are modified**, and editing *any* rule in
  a lifecycle configuration counts as writing the whole configuration, which
  applies the 128 KB default to **every** rule in it, including the
  grandfathered ones. So "my old rule stopped transitioning small objects and I
  never touched it" is almost always "you edited a different rule in the same
  configuration". This presents as a service defect and is not one.
- **Cost warning before recommending a bulk transition:** transitioning to
  Glacier Flexible Retrieval or Deep Archive adds roughly **40 KB of per-object
  overhead** (metadata retained in Standard plus archive index metadata), so a
  bucket of millions of small objects can see costs **rise** on transition.

### (c.6) The transition waterfall is not linear

- **Intelligent-Tiering onward transitions depend on the object's current access
  tier:** Frequent or Infrequent can go to One Zone-IA, Glacier Instant
  Retrieval, Glacier Flexible Retrieval, or Deep Archive; Archive Instant Access
  can go to the three Glacier classes; Archive Access can go to Glacier Flexible
  Retrieval or Deep Archive; Deep Archive Access can only go to Deep Archive.
- **One Zone-IA cannot transition to Glacier Instant Retrieval**, because
  Glacier Instant Retrieval requires multi-AZ durability that One Zone-IA does
  not provide. This is a legal-looking rule that never fires.
- **Glacier Instant Retrieval cannot go back to Standard-IA or One Zone-IA.** No
  transition ever moves to a warmer class; that requires a copy.

**Minimum storage durations** (early deletion or early transition out incurs a
pro-rated charge for the remainder):

| Storage class | Minimum duration |
|---|---|
| Standard, Intelligent-Tiering | none |
| Standard-IA, One Zone-IA | 30 days |
| Glacier Instant Retrieval, Glacier Flexible Retrieval | 90 days |
| Glacier Deep Archive | 180 days |

Transition to Standard-IA and One Zone-IA additionally requires a minimum of
**30 days after creation**.

**Intelligent-Tiering caveats that change whether recommending it is correct:**
the **Archive Access** tier requires an explicit restore call before the object
can be read (unlike **Archive Instant Access**, which is immediate), and
Intelligent-Tiering does not tier objects below 128 KB at all, so a small-object
workload sees no benefit.

### (c.7) Versioning interplay

On a versioned bucket, distinguish current-version actions from
**non-current-version** transitions and expirations (`NoncurrentDays`). A rule
that only targets current versions leaves old versions in place, and vice versa.
See also (e) for the object-count spike this produces.

### (c.8) Where the evidence lives: NOT CloudTrail

**Lifecycle actions do not appear in CloudTrail.** They use internal operations
rather than the public delete and copy APIs, so an empty CloudTrail result is
**not** evidence of "no lifecycle activity" and must never be reported as such.

Customer-visible sources:

- **S3 event notifications** (preferred): lifecycle expiration (both the delete
  and the delete-marker-created variants), lifecycle transition, and
  Intelligent-Tiering tier movement.
- **S3 server access logs.**

Security-relevant corollary: **a bucket policy `Deny` on the delete action does
not block lifecycle expiration**, because lifecycle does not call that action.
Customers frequently believe a deny statement protects data from their own
lifecycle rule. State this in the report when a deny statement is present.

**Fix output:** the specific rule plus the constraint hit (clear the replication
block, raise the transition to 30 days, add the object-size filter override,
deconflict the rules, add the non-current-version action, or configure lifecycle
on the destination bucket).

---

## (d) Request-Rate, 503 SlowDown, and 500 InternalError

Sources: CloudWatch `5xxErrors`, `4xxErrors`, request metrics per prefix.

### (d.1) Separate 503 SlowDown from 500 InternalError first

They are different outcomes with different answers.

**500 InternalError** is judged against the published S3 SLA, evaluated per
request type and per storage class in **five-minute intervals**:

| Storage classes | Monthly Uptime Percentage commitment | Monthly average 5-minute error rate that breaches it |
|---|---|---|
| S3 Standard, S3 Express One Zone, Glacier Flexible Retrieval, Glacier Deep Archive | 99.9% | above 0.1% |
| S3 Intelligent-Tiering, Standard-IA, One Zone-IA, Glacier Instant Retrieval | 99.0% | above 1% |

The SLA's Error Rate counts `InternalError` **and** `ServiceUnavailable` per
request type per storage class in each 5-minute interval; the commitment is on
the **average** of those intervals across the billing cycle. A single interval
above the threshold is not a breach. Judge a sustained rate, or a trend that
would break the monthly average.

Plus an orthogonal rule: a **reproducible** 500 (the same object returning 500
consistently) is worth raising **regardless of rate**.

Severity mapping:

- Sustained rate above the applicable threshold, **or** a reproducible 500:
  High or Critical, and a support case is warranted.
- Below threshold and non-reproducible: **Low** - retry with backoff, this is
  expected. Say so plainly: there is nothing to fix and no case to open.

**503 SlowDown** ("Please reduce your request rate") with rising `5xxErrors`
routes to (d.2).

### (d.2) The seven causes of 503, with their distinct remedies

Do not stop at hot prefix. Several of these have a completely different fix and
prefix sharding does nothing for them.

1. **Index or partition throttle.** S3 scales per prefix to at least **3,500
   PUT/COPY/POST/DELETE (write)** and **5,500 GET/HEAD (read)** requests per
   second per prefix. Exceeding this on one prefix causes SlowDown even when the
   bucket overall is lightly loaded. Fix: distribute keys across more prefixes.
2. **Inconsistent PUT throttling.** Repeated overwrites of the **same key**
   within seconds are throttled, because S3 must coordinate the update across
   replicas to hold its strong-consistency guarantee. This looks like a rate
   problem and is **not** fixed by sharding prefixes. Fix: space updates to the
   same key, or write distinct keys and rely on versioning, or aggregate
   client-side.
3. **Batch DELETE is metered per object, not per request.** A `DeleteObjects`
   call removing N objects counts as **N** operations against the prefix write
   budget. The HTTP connection saving does not extend to throttle accounting, so
   a loop of thousand-object delete calls saturates the write budget exactly as
   fast as individual deletes. Fix: throttle or stagger the batch. This is a
   documented common misconception and a self-service fix.
4. **DNS pinning and per-host concurrency.** S3 returns different IP addresses
   on a short DNS TTL to spread load. A client that caches or pins beyond that
   TTL sends all of its load at one endpoint and is throttled while the bucket
   overall is idle. Common origins: cluster DNS caching, JVM DNS caching,
   on-premises resolvers, and connection pools pinned to one address. Fix: honor
   the DNS TTL, re-resolve, spread connections across resolved addresses.
5. **Cross-region COPY bandwidth.** COPY between regions is subject to a
   bandwidth ceiling separate from request rate; substituting GET plus PUT uses
   a different allocation. Relevant because a migration or backfill is a common
   503 context.
6. **KMS throttling.** With SSE-KMS the throttle can be on the **KMS** side, not
   S3. Recommend in this order: **S3 Bucket Keys** first, which cuts KMS request
   volume substantially by using a bucket-level data key instead of calling KMS
   per object; then a KMS quota increase through Service Quotas; then client-side
   rate limiting.
7. **Hot object.** Concentrated requests against a **single key**, where prefix
   sharding does nothing. Fix: a CDN in front of the object, caching, or
   replicating the object under several keys.

### (d.3) Scaling behavior that changes the recommendation

S3 scales partitions in the background in response to **sustained** load, so a
bursty analytics workload may never sustain long enough to trigger it. For those
workloads, **gradual ramp plus retry with exponential backoff and jitter is the
whole answer**, and a prefix redesign may not help at all. Always confirm
backoff with jitter is implemented before recommending a key-scheme change.

**Fix output:** name which of the seven causes the evidence supports, give that
cause's own remedy (not prefix sharding by default), and confirm
backoff-with-jitter.

---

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
- **The lifecycle clock is `LastModified`, not the original creation date.**
  Re-uploading, copying an object onto itself, or updating metadata by copy
  resets eligibility. A customer who "refreshed" objects has reset every timer
  and nothing about the rule is wrong.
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
- **An empty CloudTrail result is not evidence of no lifecycle activity** (c.8).

**Replication:**

- **SSE-C objects replicate** (b.2). Do not report encryption type as the cause.
- **Objects predating the rule not replicating** is expected, not a fault (b.2).
- **A destination whose objects never transition or expire** is a missing
  destination lifecycle configuration, not a replication defect (b.2).
- **RTC "misses" while the source exceeds the S3 request-rate guidelines or the
  1 Gbps replication quota** are outside the RTC commitment by definition (b.3).

**Access-denied:**

- **A 403 where the key does not exist** and the caller lacks `s3:ListBucket` is
  a masked 404 (a.3 step 13), not necessarily a policy problem.
- **An ACL-based grant not applying under `BucketOwnerEnforced`** is by design.

**Request-rate:**

- **A 500 below the SLA threshold and not reproducible** is expected; retry with
  backoff (d.1).
- **Throttling on a bursty workload that never sustains** may never trigger
  background partition scaling; ramp and backoff, not a prefix redesign (d.3).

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
  account or the delegated administrator for IAM; otherwise the **account root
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
SCP, permissions boundary, session policy, and the KMS key policy.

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

All twelve IAM actions above are granted by `AIDevOpsAgentAccessPolicy`.

**Two optional reads are not granted under the default agent role.** Checked
against `AIDevOpsAgentAccessPolicy` (v17), the managed policy attached to
`DevOpsAgentRole-AgentSpace`. A deployment can grant both from the
`BeyondAgentBaselineOptional` statement of `automation/iam-policy.json`, so call
each when it applies and use the fallback only when the call is refused:

| Read | Call it when | If the call is refused |
|---|---|---|
| `s3:GetBucketRequestPayment` | Requester Pays could explain an access-denied failure. When the call succeeds, apply the Payer reading in (a.5). | Requester Pays cannot be read. Do not report it as checked. Treat it as undetermined and fall back to the error signal: name the header rule fix in (a.5) for the failing request as a candidate rather than a confirmed finding. |
| `s3:ListAccessPoints` | Access points matter to an access-denied failure and none is named. Read the result, empty or not, by the ListAccessPoints reading in (a.4). | Access points cannot be *enumerated*, so ask for the access point name rather than discovering it. `s3:GetAccessPoint` and `s3:GetAccessPointPolicy` **are** granted, so a named standard access point (from the user, or from the ARN in the error or CloudTrail event) is then read or asked for by the access point owner rule in (a.4), and for a Multi-Region or Object Lambda Access Point, whose reads the skill does not call, ask for its configuration and policy (a.4). |

When either call is refused, state that the check was not performed instead of
implying it passed.

---

## (j) Severity definitions

| Severity | Meaning | Example |
|---|---|---|
| **Critical** | Data exposure risk or total loss of a protected access path; act now. | Bucket policy grants public `s3:GetObject` while BPA is off; or all replication stopped with growing `BytesPendingReplication` on a DR-critical bucket; or a reproducible 500 InternalError on a production read path. |
| **High** | Primary workflow broken for a whole principal or account; no data-loss risk. | Cross-account role fully denied by missing `kms:Decrypt`; replication rule `Disabled` so no new objects replicate; 500 error rate sustained above the applicable SLA threshold (0.1% or 1% by storage class); a large lifecycle backlog blocked by `FAILED` replication and accruing storage cost. |
| **Medium** | Partial or intermittent failure with a workaround. | 503 SlowDown on one hot prefix while other prefixes succeed; some objects skip a lifecycle transition due to the 128 KB minimum; a moderate blocked-lifecycle backlog behind a replication stall; a directory bucket whose lifecycle silently does nothing for want of the service-principal bucket policy. |
| **Low** | Cosmetic, expected behavior, or config drift with no current impact. | Lifecycle rule "not expiring" because objects have not yet reached the configured age, or because lifecycle latency of days is normal; existing objects not replicated because Batch Replication was never run; 500 InternalError below the SLA threshold and not reproducible (retry with backoff); object count rising after enabling versioned-bucket expiration. |

---

## Reference Links

- Troubleshoot Access Denied (403) in Amazon S3:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-403-errors.html
- How Amazon S3 authorizes a request:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/how-s3-evaluates-access-control.html
- IAM policy evaluation logic:
  https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html
- Guidelines for using the available access policy options:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-policy-alternatives-guidelines.html
- Blocking public access to your Amazon S3 storage:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html
- Controlling ownership of objects and disabling ACLs:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/about-object-ownership.html
- S3 Access Grants:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants.html
- Getting started with S3 Access Grants:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-grants-get-started.html
- GetDataAccess API reference:
  https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_GetDataAccess.html
- Using Requester Pays buckets:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/RequesterPaysBuckets.html
- Troubleshoot 403 Access Denied (re:Post Knowledge Center):
  https://repost.aws/knowledge-center/s3-troubleshoot-403
- Regain access after accidentally denying access in a bucket policy:
  https://repost.aws/knowledge-center/s3-accidentally-denied-access
- Centralized root access / root user management:
  https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user-access-management.html
- Centralize root access for member accounts (capabilities to enable):
  https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-enable-root-access.html
- Perform a privileged task on a member account:
  https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user-privileged-task.html
- Replicating objects overview:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html
- Configuring replication (V1 and V2 configuration elements):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-add-config.html
- Replicating objects encrypted with SSE-C and SSE-KMS:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html
- S3 Replication Time Control (RTC):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-time-control.html
- Replicating existing objects with S3 Batch Replication:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-batch-replication-batch.html
- Batch Replication IAM policies:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-batch-replication-policies.html
- Replication failure reasons:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-failure-codes.html
- Troubleshooting S3 Batch Operations:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshooting-batch-operations.html
- Managing Object Lock (replication token):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html
- Managing your storage lifecycle:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lifecycle-mgmt.html
- Lifecycle configuration elements and rules:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html
- Setting a lifecycle configuration (considerations):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/how-to-set-lifecycle-configuration-intro.html
- Transitioning objects (constraints, minimums, and the object-size default):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html
- Expiring objects (general considerations):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-expire-general-considerations.html
- Troubleshoot lifecycle (replication and Object Lock blockers):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-lifecycle.html
- Lifecycle and other bucket configurations:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-and-other-bucket-config.html
- Working with delete markers:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeleteMarker.html
- Lifecycle on S3 Express One Zone directory buckets:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-bucket-lifecycle.html
- S3 Express One Zone:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-one-zone.html
- Storage classes:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html
- Best practices design patterns: optimizing S3 performance:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html
- Performance design patterns (horizontal scaling and request parallelization):
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html
- Reducing the cost of SSE-KMS with S3 Bucket Keys:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html
- Amazon S3 Service Level Agreement:
  https://aws.amazon.com/s3/sla/
- Amazon S3 event notifications and event types:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/notification-how-to-event-types-and-destinations.html
- Monitoring metrics with Amazon CloudWatch:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudwatch-monitoring.html
- Logging with CloudTrail:
  https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging.html
- AWS Health Dashboard (service events):
  https://health.aws.amazon.com/health/status
