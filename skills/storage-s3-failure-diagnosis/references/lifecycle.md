# S3 Failure Diagnosis - Lifecycle and Directory Buckets

## (c) Lifecycle Decision Tree

Sources on a general purpose bucket: `GetBucketLifecycleConfiguration`,
`GetBucketVersioning`, `GetBucketReplication`. For a directory bucket, see
(c.2).

### (c.1) Replication status gates lifecycle - check this FIRST

On a directory bucket, go to (c.2) instead: it lists the features directory
buckets do not support.

**"When you have both S3 Replication and S3 Lifecycle enabled on a bucket, S3
Lifecycle blocks expiration and transition actions on objects with PENDING or
FAILED replication status."** and "This ensures that Lifecycle does not act on
objects until they have successfully replicated to their destination bucket."
([lifecycle-and-other-bucket-config](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-and-other-bucket-config.html)).
When the bucket has a replication configuration, check replication health
before walking any lifecycle branch, because the reported symptom and the root
cause are then in different families.

- **`FAILED` does not release the block.** The same page: "Objects with FAILED
  replication status will continue to incur storage costs past their Lifecycle
  expiration or transition eligibility date until the replication issue is
  resolved." and "objects that already have FAILED replication status will not
  automatically retry". The block ends as the page says: "After objects
  successfully replicate (or are deleted), Lifecycle will resume processing
  them according to your configured rules."
- The blocked objects keep **accruing storage cost past their eligibility
  date**. A large blocked backlog is Medium or High by volume, not Low.
- **The unblock path is to fix the replication cause and then run Batch
  Replication** for the stuck objects (or delete them deliberately). Changing
  the lifecycle rule does nothing. [How S3 Lifecycle interacts with other
  bucket configurations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-and-other-bucket-config.html):
  "Once you fix the underlying replication configuration or IAM permissions,
  new objects will replicate automatically."
- Identify affected objects from the failed-replication metric (only when the
  rule publishes replication metrics: (b) in replication.md), an S3 Inventory
  report, or per-object metadata (customer-run, data-plane).

**Object Lock is the second blocker, and it is asymmetric.** Lifecycle can
expire a **current** version (creating a delete marker) but cannot expire a
**non-current** version while it is under an active retention period or legal
hold. A non-current-version expiration at 30 days on a bucket with 90-day
retention does nothing until day 90.

### (c.2) Bucket type check

On **S3 Express One Zone directory buckets**, lifecycle works differently, and
so do authorization, request rates and replication. Quotes in this section
are from [Working with S3 Lifecycle for directory
buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-objects-lifecycle.html)
unless another page is named.

- **Actions:** "For objects in directory buckets, you can create lifecycle rules
  to expire objects and delete incomplete multipart uploads. However, S3
  Lifecycle for directory buckets doesn't support transition actions between
  storage classes." [Differences for directory
  buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-differences.html)
  lists "S3 Object Lock", "Requester Pays", "S3 Access Grants", "S3
  Multi-Region Access Points", "S3 Object Lambda Access Points", "S3
  Versioning", "S3 Replication", "Object tags", "S3 Event Notifications" and
  "Server access logs" among the features directory buckets do not support.
- **Reads:** [Authorizing Regional endpoint API operations with
  IAM](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-security-iam.html):
  "With directory buckets, you must use the S3 Express One Zone namespace to
  grant permissions, called s3express." The default agent role's managed
  policy, `AIDevOpsAgentAccessPolicy` (checked against versions 17 and 19;
  version 19 has been the default version since 2026-12-17), grants no
  `s3express:` action. So make no S3 read of a directory bucket or its access
  points, in Step 1 or Step 2, optional reads included: ask the user for the
  configuration the family's checks use (on the lifecycle path, its bucket
  policy and lifecycle configuration), and mark each check **not performed** if
  it is not supplied. The same page gives the directory bucket ARN format,
  `arn:aws:s3express:region:account-id:bucket/base-bucket-name--zone-id--x-s3`,
  so a bucket name that ends in `--x-s3` matches the directory bucket name
  format.
- **Permission:** "You must grant the s3express:CreateSession permission with
  ReadWrite session mode to the S3 Lifecycle service principal
  (lifecycle.s3.amazonaws.com). If you don't grant this permission, or if an
  active policy explicitly denies delete permissions to the S3 Lifecycle service
  principal, S3 Lifecycle cannot expire objects in your directory bucket." The
  page's example grants it in a bucket policy, so check the grant in the bucket
  policy the user supplies (**Reads**, above).
- **Evidence:** "For objects stored in directory buckets, S3 Lifecycle generates
  AWS CloudTrail management and data event logs." [Troubleshooting S3 Lifecycle
  issues for directory
  buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-lifecycle-troubleshooting.html):
  "You can check your AWS CloudTrail logs for AccessDenied Trails for
  CreateSession API invocations in CloudTrail to verify if access has been
  denied." [Logging with AWS CloudTrail for directory
  buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-one-zone-logging.html):
  "By default, CloudTrail trails don't log data events", and it lists
  `CreateSession`, `DeleteObject`, `DeleteObjects` and `AbortMultipartUpload`
  among the data events. `LookupEvents` ([API
  reference](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_LookupEvents.html)):
  "Looks up management events or CloudTrail Insights events that are captured by
  CloudTrail." So without a trail that logs those data events, an empty
  CloudTrail result is not evidence of no lifecycle activity, or of no denial,
  on a directory bucket either; ask for that trail.
- **Access-denied:** [Authenticating and authorizing
  requests](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-authenticating-authorizing.html):
  "The access control boundary for directory buckets is set only at the bucket
  level." and "Access to bucket-level actions can be granted only in IAM
  identity-based policies (user or role), not bucket policies." [Authorizing
  Zonal endpoint API operations with
  CreateSession](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-create-session.html):
  "To retrieve and use a session token, you must allow the
  s3express:CreateSession action for your directory bucket in an
  identity-based policy or a bucket policy." and "In your bucket policy, you can
  specify the s3express:SessionMode condition key to explicitly control who can
  create a ReadWrite or ReadOnly session." The **Reads** page: "CreateSession
  enables access for all object level operations." [High performance
  workloads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-bucket-high-performance.html):
  "Unlike object-management actions, bucket management actions cannot be
  cross-account. Only the bucket owner can perform those actions." and "You can
  grant same-account or cross-account access to Zonal API operations."
  [Configuring IAM policies for using access points for directory
  buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-points-directory-buckets-policies.html):
  "Access point policies require bucket ARNs or access point ARNs." Its example
  ARN is `arn:aws:s3express:region:account-id:accesspoint/myaccesspoint--zoneID--xa-s3`,
  and its condition keys are `s3express:DataAccessPointArn` and
  `s3express:DataAccessPointAccount`. [Working with directory
  buckets](https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-overview.html):
  "Directory buckets have all S3 Block Public Access settings enabled by
  default. S3 Object Ownership is set to bucket owner enforced and access
  control lists (ACLs) are disabled. You can't modify these settings." So on a
  directory bucket these rules do not hold: the bucket policy arm of (a.2 in access-denied.md) for a
  bucket-level action, the object ARN of layer 3, the bucket policy allow of
  layer 6 for a bucket-level action, the `s3:ListBucket` reading of layer 13,
  and the standard row, the `/object/<key>` suffix and the
  `s3:DataAccessPointAccount` key of (a.4 in access-points-requester-pays-grants.md). Recommend no policy change for a
  bucket-level action from another account. For object-level access from
  another account, the pages quoted here do not say whether both sides must
  allow, so name the caller's identity policy and the bucket policy as
  candidates, as (a.3 in access-denied.md) does for an unread caller policy. Layers 9, 11 and 12,
  and the Multi-Region and Object Lambda rows of (a.4 in access-points-requester-pays-grants.md), name features the
  **Actions** list says directory buckets do not support, and layers 1 and 7
  take the bucket's settings from the last quote. Name the bucket type and these differences,
  judge the `s3express:` action, any `s3express:SessionMode` condition and any
  access point policy from what the user supplies (**Reads**), mark each unread
  layer **not performed**, and give no verdict from the rules that do not
  hold, a masked 404 included.
- **Request rate:** [Optimizing S3 Express One Zone
  performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-express-optimizing-performance.html):
  "Individual directories automatically scale to higher request rates without
  requiring you to gradually increase traffic or distribute requests across
  randomized prefixes." and "Directory buckets distribute load automatically,
  so you don't need to add entropy to object key prefixes." Working with
  directory buckets (above) gives the quotas "Each directory bucket: up to
  200,000 read TPS" and "Each directory bucket: up to 100,000 write TPS", each
  with "To request a quota increase, contact Support.", and says: "Directory
  buckets in Availability Zones that receive no requests for at least 90 days
  transition to an inactive state." "When you make a request to an inactive
  bucket, it typically returns to an active state within a few minutes. During
  this transition, reads and writes return an HTTP 503 (Service Unavailable)
  error code." So cause 1 of (d.2 in request-rate-and-500.md) and the scaling rule of (d.3 in request-rate-and-500.md) do not hold on
  a directory bucket, and the skill gives no per-prefix figure there: compare
  the observed rate with those quotas (ask whether Support raised them), and ask
  whether the bucket had gone 90 days without requests. Make no
  `ListBucketMetricsConfigurations` read of (d) in request-rate-and-500.md here (**Reads**,
  above): ask the user for the bucket's metrics configuration and the client's
  error counts, and mark the metric check **not performed** if they are not
  supplied. The other causes of
  (d.2 in request-rate-and-500.md) are written for general purpose buckets; name any of them there only as
  a candidate, except cause 7, which needs S3 Versioning (not supported, **Actions** above).
- **Replication:** the **Actions** list includes "S3 Replication", so do not
  walk (b) in replication.md on a directory bucket: state the bucket type and that directory
  buckets do not support S3 Replication, and give no replication verdict for it.

The CloudTrail and `Deny` rules of (c.8) are for general purpose buckets. Do not
apply the general-purpose lifecycle tree to a directory bucket.

### (c.3) Rule and filter match

Confirm the rule filter (prefix, tag, size) matches the target objects. A
too-narrow filter is one cause of a rule that does nothing.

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
  configuration request. This is the recommendation to hand back. [Transitioning
  objects using Amazon S3
  Lifecycle](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)
  scopes the header: "If your use case requires, you can change the default
  transition behavior so that objects smaller than 128KB will transition to S3
  Glacier Flexible Retrieval and S3 Glacier Deep Archive. To do this, use the
  optional x-amz-transition-default-minimum-object-size header in a
  PutBucketLifecycleConfiguration request." The header's values, from the
  [PutBucketLifecycleConfiguration API
  reference](https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutBucketLifecycleConfiguration.html):
  "Valid Values: varies_by_storage_class | all_storage_classes_128K", and with
  varies_by_storage_class "Objects smaller than 128 KB will transition to
  Glacier Flexible Retrieval or Glacier Deep Archive storage classes." The same
  page: "Custom filters always take precedence over the default transition
  behavior." and "This parameter applies to general purpose buckets only. It
  is not supported for directory bucket lifecycle configurations." (see c.2).
- **Moving objects now, outside lifecycle:** [Setting the storage class of an
  object](https://docs.aws.amazon.com/AmazonS3/latest/userguide/sc-howtoset.html):
  "To change the storage class of an existing object, you make a copy of the
  object to the same location with a new storage class using the CopyObject
  operation." Give it as a step for the user, not one you take.
- **The regression trigger.** [Transitioning objects using Amazon S3
  Lifecycle](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html):
  "Configurations created before
  September 2024 retain the previous transition behavior unless you modify
  them. That is, if you create, edit, or delete rules, the default transition
  behavior for your configuration changes to the updated behavior." So "my old
  rule stopped transitioning small objects and I never touched it" fits an edit
  to a different rule in the same configuration. This presents as a service
  defect and is not one.
- **Cost warning before recommending a bulk transition:** [Setting an S3
  Lifecycle configuration on a
  bucket](https://docs.aws.amazon.com/AmazonS3/latest/userguide/how-to-set-lifecycle-configuration-intro.html):
  "For transitions to S3 Glacier Flexible Retrieval and S3 Glacier Deep
  Archive, the per-object storage overhead (40 KB per object) and minimum
  storage duration charges (90 days for S3 Glacier Flexible Retrieval, 180 days
  for S3 Glacier Deep Archive) also begin when the lifecycle rule is satisfied,
  regardless of when the physical transition occurs." So a bucket of millions of
  small objects can see costs **rise** on transition.

### (c.6) The transition waterfall is not linear

- **Intelligent-Tiering onward transitions depend on the object's current access
  tier:** Frequent or Infrequent can go to One Zone-IA, Glacier Instant
  Retrieval, Glacier Flexible Retrieval, or Deep Archive; Archive Instant Access
  can go to the three Glacier classes; Archive Access can go to Glacier Flexible
  Retrieval or Deep Archive; Deep Archive Access can only go to Deep Archive.
- **One Zone-IA cannot transition to Glacier Instant Retrieval.** For One
  Zone-IA, the supported transitions on [Transitioning objects using Amazon S3
  Lifecycle](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html)
  list only "The S3 One Zone-IA storage class to the S3 Glacier Flexible
  Retrieval or S3 Glacier Deep Archive storage classes." The page gives no
  reason, and does not say what S3 does with a rule that asks for it.
- **Glacier Instant Retrieval cannot go back to Standard-IA or One Zone-IA.**
  For Glacier Instant Retrieval, the same list gives only "The S3 Glacier Instant
  Retrieval storage class to the S3 Glacier Flexible Retrieval or S3 Glacier
  Deep Archive storage classes."

**Minimum storage durations** (early deletion or early transition out incurs a
pro-rated charge for the remainder):

| Storage class | Minimum duration |
|---|---|
| Standard, Intelligent-Tiering | none |
| Standard-IA, One Zone-IA | 30 days |
| Glacier Instant Retrieval, Glacier Flexible Retrieval | 90 days |
| Glacier Deep Archive | 180 days |

The table follows the Min storage duration column of [Understanding and
managing Amazon S3 storage
classes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/storage-class-intro.html).

**Intelligent-Tiering caveats that change whether recommending it is correct:**
the **Archive Access** tier requires an explicit restore call before the object
can be read (unlike **Archive Instant Access**, which is immediate), and
Intelligent-Tiering does not tier objects below 128 KB at all, so a small-object
workload sees no benefit.

### (c.7) Versioning interplay

On a versioned bucket, distinguish current-version actions from
**non-current-version** transitions and expirations (`NoncurrentDays`). A rule
that only targets current versions leaves old versions in place, and vice versa.
See also (e) in cross-family-checks.md for the object-count spike this produces.

### (c.8) Where the evidence lives on a general purpose bucket: NOT CloudTrail

This section is for general purpose buckets; for a directory bucket, see (c.2).

**Lifecycle actions do not appear in CloudTrail.** They are performed by using
internal Amazon S3 endpoints and do not use the S3 DeleteObject operation, so an
empty CloudTrail result is **not** evidence of "no lifecycle activity" and must
never be reported as such. Sources: [How S3 Lifecycle interacts with other bucket
configurations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-and-other-bucket-config.html)
("Amazon S3 Lifecycle actions aren't captured by AWS CloudTrail object level
logging.") and [Troubleshooting Amazon S3 Lifecycle
issues](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshoot-lifecycle.html)
("Deny statements in a bucket policy don't prevent the expiration of the objects
defined in a lifecycle rule. Lifecycle actions (such as transitions or
expirations) don't use the S3 DeleteObject operation.").

Customer-visible sources:

- **S3 event notifications** (preferred): lifecycle expiration (both the delete
  and the delete-marker-created variants), lifecycle transition, and
  Intelligent-Tiering tier movement.
- **S3 server access logs.**

Security-relevant corollary: **a bucket policy `Deny` on the delete action does
not block lifecycle expiration** on a general purpose bucket, because lifecycle
does not call that action. State this in the report when a deny statement is
present. On a directory bucket, see the explicit-deny sentence in (c.2).

**Fix output:** the specific rule plus the constraint hit (clear the replication
block, add the object-size filter override,
deconflict the rules, add the non-current-version action, or configure lifecycle
on the destination bucket).
