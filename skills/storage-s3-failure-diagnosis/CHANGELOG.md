# Changelog

## 1.0.0

Initial release.

- Diagnoses an Amazon S3 failure, reported or asked about, in one of four families: access-denied
  (403, plus the 400 response to a public ACL under Block Public Access),
  replication failures and stalls including Batch Replication jobs, lifecycle
  rules that do not transition or expire or that conflict, and request-rate errors (503 SlowDown
  and 500 InternalError).
- Collects the bucket's actual configuration through control-plane, read-only
  APIs, walks a decision tree per family, assigns a severity, and writes a
  shareable Markdown report (`s3-diagnosis-<bucket>-<YYYY-MM-DD>.md`). It never
  reads or writes object data and never changes a resource; every fix is a
  recommendation, and object-level checks are given as commands for the customer
  to run.
- When no bucket is named, lists buckets and proposes the likely target instead
  of stopping to ask. Asks only for inputs the control plane cannot provide, such
  as the requester ARN, observed request rates or the exact error text.
- Access-denied: reads the error code with the message and the enhanced 403
  error context first. For five codes that return 403 Forbidden for a cause other
  than a policy (`InvalidObjectState`, `RequestTimeTooSkewed`,
  `SignatureDoesNotMatch`, `InvalidAccessKeyId` and `AllAccessDisabled`), it
  names the code's own cause instead of walking the tree; for every other access
  error, `AccessDenied` included, it goes straight to the layer that the context
  clause names when the clause matches the clause table in
  `references/access-denied.md` section (a.0) and the caller is not
  cross-account or cross-organization. When the message has no matching clause
  or is absent, or the caller is cross-account or cross-organization (S3 sends
  the message for same-account and same-organization requests only), it checks
  Block Public Access ahead of the policies and walks every layer. Covers S3 Access Grants (`s3:GetDataAccess`), access
  points, Requester Pays and cross-account AWS Key Management Service (AWS KMS) keys.
- Access-denied also covers resource control policies and Block Public Access
  at the access point, bucket and account level, and names each layer the skill
  does not read, such as a cross-account caller's identity policy, so the user
  can supply it instead of a guess.
- The skill reads, with the agent's own role, the policies that
  `AIDevOpsAgentAccessPolicy` version 19 lets it read: the KMS key policy, key
  state and grants, AWS Identity and Access Management (IAM) role and user policies and permissions boundaries, VPC
  endpoint policies, and service control policies (SCPs) and RCPs from the management account or a delegated administrator
  (`references/cross-family-checks.md` section (i)), and a named Multi-Region or
  Object Lambda Access Point and its policy
  (`references/access-points-requester-pays-grants.md` section (a.4)). It asks
  the user only when a read is refused, the policy, key, role or access point is
  in an account the agent cannot read, or the read is not in that version. It
  does not read a cross-account caller's identity policy.
- The reference is split into seven files under `references/`, each at most
  30,000 characters; the single reference file (81,993 characters when it was
  split) had come back to the agent as a 3,500-character preview of 74,662
  characters in the earlier functional runs.
- Replication: tells V1 from V2 configurations (delete marker replication
  differs between them), lists what does and does not replicate, and covers
  Replication Time Control limits and the Batch Replication roles, manifest and
  job errors.
- Lifecycle: checks the replication-status gate first (lifecycle blocks
  expiration and transition actions on objects with `PENDING` or `FAILED`
  replication status, which keep accruing storage cost) and states
  the Object Lock asymmetry beside it: a current version can expire, but a
  noncurrent version under an active retention period or legal hold cannot. Also
  covers the transition conflict precedence, the 128 KB minimum object size for
  transitions, minimum storage durations, directory buckets
  (`references/lifecycle.md` section (c.2)), and the two timing
  facts every lifecycle finding states (actions can take days or weeks, and the
  clock is the object's last modified date, or for a noncurrent version the
  time it became noncurrent).
- Directory buckets: `references/lifecycle.md` section (c.2) quotes what the
  AWS pages say differs for each family. The skill makes no S3 read of a
  directory bucket or its access points; it asks the user for the
  configuration the family's checks use.
- Request rate: covers seven causes and candidates of 503 SlowDown and related
  throttling (partition throttle, concurrent requests to the same key, DNS and a
  single IP address, cross-Region copy bandwidth, the AWS KMS request quota, hot
  object, objects with millions of versions),
  each cited to an AWS page, tells a `GlacierExpeditedRetrievalNotAvailable` 503
  on an Expedited restore apart from SlowDown, and judges 500 InternalError
  against the published SLA thresholds for each storage class.
- Corrections before release: the request-rate, lifecycle and Batch
  Replication sections now quote AWS pages for the 503 causes and the corrected
  rules, and drop claims no AWS page states, such as a replica-coordination reason for same-key
  503s, per-object metering of `DeleteObjects`, a multi-AZ reason for the One
  Zone-IA rule, a 30-day wait before a Standard-IA or One Zone-IA transition,
  and a restore that lets Batch Replication copy Glacier Flexible Retrieval or
  Deep Archive objects. The eval texts now follow the AWS pages where they
  contradicted them.
- Checks for an AWS service event before naming a configuration cause, tests
  each finding against known non-findings, and, when a finding is High or
  Critical or the fix is not self-serviceable, adds an escalation packet listing
  what AWS Support will ask for. When a principal is locked out by the bucket's
  own policy, the skill says that AWS Support can't access a bucket policy on the
  customer's behalf and, when the request cannot meet the bucket policy's
  conditions, that administrative access isn't sufficient, and gives
  the self-service paths in order: meet the bucket policy's conditions when the
  request can; otherwise, for a member account in AWS Organizations,
  centralized root access with Privileged root actions in member accounts
  enabled (from the management account or the delegated administrator for
  IAM); otherwise the account root user.
- `automation/iam-policy.json`: read-only policy template. The two reads the
  default agent role does not grant on a general purpose bucket
  (`s3:GetBucketRequestPayment`,
  `s3:ListAccessPoints`) sit in a separate optional statement. On an
  access-denied diagnosis of a general purpose bucket the skill calls
  `s3:GetBucketRequestPayment` when Requester Pays could explain the denial,
  and `s3:ListAccessPoints` when access points matter and none is named. It
  reads a `GetBucketRequestPayment` result
  by the Payer reading in `references/access-points-requester-pays-grants.md` section (a.5), and a
  `ListAccessPoints` result, empty or not, by the ListAccessPoints reading in
  section (a.4). When a call is refused, the skill states that the check was not
  performed. For `s3:GetBucketRequestPayment` it treats Requester Pays as
  undetermined and names the header rule fix in section (a.5) for the failing
  request as a candidate fix, not a confirmed finding: an authenticated request
  from a requester other than the bucket owner sends
  `x-amz-request-payer: requester` in the header of a DELETE, GET, HEAD, POST
  or PUT request, or `x-amz-request-payer=requester` in a signed URL, and an
  anonymous request is replaced by an
  authenticated request, which must also send it unless it is from the bucket
  owner. For `s3:ListAccessPoints` it asks for the
  access point name; a named standard access point is then read or asked for by
  the access point owner rule in section (a.4), and a named Multi-Region or
  Object Lambda Access Point is read the same way.
- Evals: 35 cases in `evals/evals.json` (27 that should trigger the skill and 8
  that should not, 125 assertions). Nine of them, the `live-` cases, run against
  real buckets that the CloudFormation template and files in `evals/fixtures/`
  build in a test account. The skill evaluation tool's structure,
  best-practices and functional results under `evals/` are from runs on
  2026-12-23 (UTC); the functional run covers all 35 cases. Structure
  (`evals/structure/structure-tests-results-v9.json`) scored 100 (12 of 12
  checks passed). Best practices (`evals/best-practices/v10`) scored 100, 100
  and 94 in its three iterations (17, 17 and 16 of 17 checks); the check that
  failed in the third iteration is BP-03, "Detailed reference materials must
  not be in body". Functional (`evals/functional/v14`, three iterations of
  every case, 186 runs): with the skill available, it loaded in 75 of the 81
  runs that should trigger it and in none of the 24 runs that should not. Of
  the 186 runs, 87 started with a reduced context window, 36 of them among
  those 81 runs; the skill loaded in 35 of those 36 and in 40 of the other 45.
  In the 81 runs with the skill available the agent passed 330 of 375
  assertion checks and met the expected output in 73; without the skill it
  passed 188 of the 360 checks the judge graded (it graded none of the 15
  checks of three runs that gave no final response) and met it in 39 of 81.
