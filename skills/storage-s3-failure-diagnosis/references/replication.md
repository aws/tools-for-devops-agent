# S3 Failure Diagnosis - Replication

## (b) Replication Decision Tree

Sources on a general purpose bucket: `GetBucketReplication`,
`GetBucketVersioning`, `GetBucketEncryption`, and CloudWatch
`ReplicationLatency`, `BytesPendingReplication`, `OperationsPendingReplication`.
For a directory bucket, see (c.2 in lifecycle.md).

These metrics depend on the rule: "Replication rules that have S3 Replication
Time Control (S3 RTC) or S3 Replication metrics enabled will publish
replication metrics." ([cloudwatch-monitoring](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudwatch-monitoring.html)).
Read the rule's `Destination` `Metrics` `Status` in `GetBucketReplication`
("Specifies whether the replication metrics are enabled.",
[Metrics](https://docs.aws.amazon.com/AmazonS3/latest/API/API_Metrics.html));
when it is `Disabled` or the rule has no `Metrics`, say the metric reads were
not performed.

### (b.1) Record the configuration schema version first

The configuration returned by `GetBucketReplication` tells you which schema the
rule uses, and the schema changes the delete-marker default. A rule with a
top-level `Prefix` is V1; a rule with a `Filter` is V2: "If you don't specify
the Filter element, Amazon S3 assumes that the replication configuration is
version V1" ([replication-what-is-isnot-replicated](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html)).

| Signal in the rule | Version | Delete-marker behavior | Filters |
|---|---|---|---|
| Top-level `Prefix` element | **V1** | "replicates delete markers that resulted from user actions. However, if Amazon S3 deletes an object due to a lifecycle action, the delete marker is not replicated" | "filtering based only on the key prefix" |
| `Filter` element | **V2** | "does not replicate the delete marker by default. However, you can add delete marker replication to non-tag-based rules" | "the object key prefix, tags, or both"; rules that specify S3 Replication Time Control (S3 RTC) are V2 |

The delete-marker cells are from [replication-what-is-isnot-replicated](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html); the filter cells and the RTC
note from [replication-add-config](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-add-config.html)
("XML V2 replication configurations are those that contain the <Filter>
element for rules, and rules that specify S3 Replication Time Control (S3
RTC)."). No saved page says which version the console writes. When "deletes
stopped propagating after we recreated the rule", read the rule now: a V2 rule
replicates delete markers only with `DeleteMarkerReplication: Enabled`, which
is then the fix (not for a tag-based rule).

### (b.2) What replicates and what does not

**Replicated with the object data** (from the page's list): "Object ACL
updates, unless you direct Amazon S3 to change the replica ownership when
source and destination buckets aren't owned by the same accounts", "Object
tags, if there are any", and "S3 Object Lock retention information, if there
is any" ([replication-what-is-isnot-replicated](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html)).

**NOT replicated:**
- Objects that **predate the rule**: "Live replication doesn't replicate any
  objects that existed in the bucket before you set up replication"
  ([replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication.html)).
  These require S3 Batch Replication (b.5).
- **Lifecycle actions.** [replication-what-is-isnot-replicated](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html) lists "Actions performed by lifecycle
  configuration" as not replicated, and "If you want the same lifecycle
  configuration applied to both the source and destination buckets, enable the
  same lifecycle configuration on both." So a destination whose objects never
  transition or expire is a missing destination lifecycle configuration, not a
  replication fault.
- Objects in **Glacier Flexible Retrieval, Deep Archive or the
  Intelligent-Tiering archive tiers**. [What does Amazon S3
  replicate?](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-what-is-isnot-replicated.html):
  "You cannot replicate these objects until you restore them and copy them to a
  different storage class." For Batch Replication, [Replicating existing
  objects with Batch
  Replication](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-batch-replication-batch.html):
  "Batch Replication isn't supported for objects that are stored in the S3
  Glacier Flexible Retrieval and S3 Glacier Deep Archive storage classes."
- An object that **is itself a replica** does not replicate onward by default:
  replication-what-is-isnot-replicated lists "Objects in the source bucket that
  are replicas that were created by another replication rule", and says "To replicate objects that are
  replicas, use Batch Replication."

**Misconception check - SSE-C objects DO replicate.** "S3 Replication
supports objects that are encrypted with SSE-C", and "There aren't additional
SSE-C permissions beyond what are currently required for replication."
([replication-config-for-kms-objects](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html)). If
SSE-C objects are not replicating, the encryption type is **not** the cause;
apply the standard branches (filter match, versioning, rule status, role, AWS Key Management Service (AWS KMS)).

**Object Lock replication:** "If the source bucket has S3 Object Lock
enabled, the destination buckets must also have S3 Object Lock enabled", and
"To enable replication on a bucket that has Object Lock enabled, you must use
the AWS Command Line Interface, REST API, or AWS SDKs"
([replication-requirements](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-requirements.html)).
The replication role then needs more: "To use Object Lock with replication,
you must grant two additional permissions on the source S3 bucket in the AWS
Identity and Access Management (IAM) role that you use to set up replication."
and "The two additional permissions are s3:GetObjectRetention and
s3:GetObjectLegalHold." and "If the role has an s3:Get* permission statement,
that statement satisfies the requirement." ([replication-troubleshoot](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-troubleshoot.html)).
Check both in the role policy by the role row of (i) in cross-family-checks.md.

### (b.3) The branch walk

1. **Versioning** - "Both source and destination buckets must have versioning
   enabled." (replication-requirements).
2. **Rule status and filter** - is the matching rule `Enabled` (not
   `Disabled`)? Does its filter (prefix or tag) actually match the objects in
   question?
3. **Replication AWS Identity and Access Management (IAM) role** - the role in the configuration must be assumable by
   S3 and grant read on source plus replicate on destination: "The trust policy
   identifies which principal identities can assume the IAM role. The
   permissions policy specifies which actions the IAM role can perform"
   ([setting-repl-config-perm-overview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/setting-repl-config-perm-overview.html)). Read its trust
   policy and permissions by the role row of (i) in cross-family-checks.md.
4. **Destination ownership and KMS** - for a cross-account destination, check the
   destination bucket policy and owner override. If either side uses SSE-KMS,
   the configuration needs `SourceSelectionCriteria` (`SseKmsEncryptedObjects`)
   and a `ReplicaKmsKeyID`, and the replication role needs decrypt on the source
   key and encrypt on the destination key.
   **The KMS encryption context depends on Bucket Keys:** "When an S3 Bucket
   Key is enabled for the source or destination bucket, the encryption context
   will be the bucket's Amazon Resource Name (ARN), not the object's ARN"
   (replication-config-for-kms-objects), so a `kms:EncryptionContext` condition
   written for the object ARN does not match then.
5. **Existing objects** - "Live replication doesn't replicate any objects that
   existed in the bucket before you set up replication" (replication); for
   "existing objects did not replicate", the fix is Batch Replication (b.5).
6. **Delete markers** - resolve with the V1/V2 table in (b.1) rather than
   guessing at a default.
7. **RTC, metrics, and whether "slow" is a defect** - "S3 RTC replicates most
   objects that you upload to Amazon S3 in seconds, and 99.9 percent of those
   objects within 15 minutes." The SLA "doesn't apply to time periods when
   Amazon S3 performance guidelines on requests per second are exceeded", nor
   "during time periods where your replication data transfer rate exceeds the
   default 1 gigabit per second (Gbps) quota", which can be raised through
   "Service Quotas"
   ([replication-time-control](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-time-control.html)). Use
   `ReplicationLatency` and `BytesPendingReplication` /
   `OperationsPendingReplication` to tell **stalled** (flat-high pending,
   latency climbing, likely role/KMS/permission break) from **behind** (pending
   draining, latency within norms, likely a burst or a quota ceiling). These
   two readings are this skill's rule of thumb, not an AWS definition.
   For live replication, the per-object reason is in an event: "You can view
   these reasons by receiving the s3:Replication:OperationFailedReplication
   event with Amazon S3 Event Notifications and then looking at the
   failureReason value." and "To receive replication failure event
   notifications (s3:Replication:OperationFailedReplication), you must enable
   S3 Replication metrics on your replication rule."
   ([replication-metrics-events](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-metrics-events.html)).
   `GetBucketNotificationConfiguration` (IAM action `s3:GetBucketNotification`,
   allowed by `AIDevOpsAgentAccessPolicy` version 19) shows whether the bucket
   sends it; ask the user for a recent event's `failureReason`, and if the read
   is refused, ask for the notification configuration too.

### (b.4) Cross-family consequence: a replication backlog blocks lifecycle

An object whose replication status is `PENDING` or `FAILED` is **not acted on by
lifecycle** (see c.1 in lifecycle.md). So a replication backlog has a **cost** side effect: the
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
| Batch Operations role | `s3:InitiateReplication`, `s3:GetObject` and `s3:GetObjectVersion` on the manifest, and `s3:PutObject` on the completion report bucket, as the example policies of [s3-batch-replication-policies](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-batch-replication-policies.html) grant |
| Replication role | The same source-read, destination-write, and KMS permissions as live replication |

Read both roles by the role row of (i) in cross-family-checks.md. The job
status reads (`s3:DescribeJob`, `s3:ListJobs`) are not in the default role:
ask for the job status and the completion report.

**The status filter is the design of the job.** With it, "the generated
manifest includes only source bucket objects that have one of the specified
Replication statuses", from "COMPLETED | FAILED | REPLICA | NONE"
([JobManifestGeneratorFilter](https://docs.aws.amazon.com/AmazonS3/latest/API/API_control_JobManifestGeneratorFilter.html)).
The use of each value below is this skill's guidance:

| `ObjectReplicationStatuses` value | Replicates |
|---|---|
| `NONE` | Objects never replicated (the pre-rule backfill case) |
| `FAILED` | Objects that failed, after the underlying cause is fixed |
| `COMPLETED` | Backfill of a newly added destination |
| `REPLICA` | Pushes replicas onward |

Without the filter, the s3-batch-replication-batch page says: "Batch Operations attempts
to replicate all objects (no matter their ObjectReplicationStatus) in your
manifest that match the rules in your replication configuration, except for
certain objects that aren't replicated by default."

**Four job errors to name, each with a distinct fix** (this skill's table;
the quoted cells are from the pages named):

| Symptom | Cause and fix |
|---|---|
| Manifest generation found no keys matching the filter | Candidates: the rule filter, since the s3-batch-replication-batch page says "The generated manifest doesn't list objects that your rules exclude.", or archived objects (see Archived objects, below) |
| The job report could not be written | `s3:PutObject` missing on the report bucket for the Batch Operations role |
| Completed with failures | The per-object completion report carries the real code; look it up in the replication failure-reason reference |
| Destination object count does not match | Manifest and rule-filter mismatch |

**Archived objects.** The s3-batch-replication-batch page: "Batch Replication isn't
supported for objects that are stored in the S3 Glacier Flexible Retrieval and
S3 Glacier Deep Archive storage classes." and "To batch replicate S3
Intelligent-Tiering objects that are stored in the Archive Access or Deep
Archive Access storage tiers, you must first initiate a restore request and
wait until the objects are moved to the Frequent Access tier."

**Two operational constraints** (s3-batch-replication-batch): "The generated manifest
must be stored in the same AWS Region as the source bucket.", and "If you have
S3 Lifecycle configured for your bucket, we recommend disabling your lifecycle
rules while the Batch Replication job is active", because "Batch Replication
might replicate the delete marker to the destination bucket before replicating
the object versions".

**Fix output:** the specific rule plus the missing permission, key, or
criterion; or a Batch Replication job specification (status filter, manifest
location, both roles) for the pre-existing backlog.
