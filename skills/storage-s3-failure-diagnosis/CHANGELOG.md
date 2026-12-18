# Changelog

## 1.0.0

Initial release.

- Diagnoses an active Amazon S3 failure in one of four families: access-denied
  (403, plus the 400 response to a public ACL under Block Public Access),
  replication failures and stalls including Batch Replication jobs, lifecycle
  rules that do not transition or expire, and request-rate errors (503 SlowDown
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
- Access-denied: reads the enhanced 403 error context first, then walks the
  layers in the order S3 evaluates them, with Block Public Access as a pre-check
  ahead of the policy chain. Covers S3 Access Grants (`s3:GetDataAccess`), access
  points, Requester Pays and cross-account KMS keys.
- Access-denied also covers resource control policies and Block Public Access
  at the access point, bucket and account level, and names each layer the skill
  does not read, such as a cross-account caller's identity policy, so the user
  can supply it instead of a guess.
- Replication: tells V1 from V2 configurations (delete marker replication
  differs between them), lists what does and does not replicate, and covers
  Replication Time Control limits and the Batch Replication roles, manifest and
  job errors.
- Lifecycle: checks the replication-status gate first (lifecycle takes no action
  on `PENDING` or `FAILED` objects, which keep accruing storage cost) and states
  the Object Lock asymmetry beside it: a current version can expire, but a
  noncurrent version under an active retention period or legal hold cannot. Also
  covers the transition conflict precedence, the 128 KB minimum object size for
  transitions, minimum storage durations, directory buckets, and the two timing
  facts every lifecycle finding states (actions can take days or weeks, and the
  clock is the object's `LastModified` timestamp).
- Request rate: covers seven causes of 503 SlowDown (partition throttle,
  same-key PUT throttling, per-object DELETE metering, DNS pinning, cross-region
  COPY bandwidth, KMS throttling, hot object) and judges 500 InternalError
  against the published SLA thresholds for each storage class.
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
  default agent role does not grant (`s3:GetBucketRequestPayment`,
  `s3:ListAccessPoints`) sit in a separate optional statement. On an
  access-denied diagnosis the skill calls `s3:GetBucketRequestPayment` when
  Requester Pays could explain the denial, and `s3:ListAccessPoints` when access
  points matter and none is named. It reads a `GetBucketRequestPayment` result
  by the Payer reading in `references/REFERENCE.md` section (a.5), and a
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
  the access point owner rule in section (a.4), and for a Multi-Region or Object
  Lambda Access Point, whose reads the skill does not call, it asks for the
  configuration and policy.
- Evals: 26 cases in `evals/evals.json` (18 that should trigger the skill and 8
  that should not, 88 assertions), and the skill evaluation tool's structure,
  best-practices and functional results under `evals/`. Structure
  (`evals/structure/structure-tests-results-v5.json`) scored 100 (12 of 12
  checks passed). Best practices (`evals/best-practices/v6`) scored 88, 100 and
  94 in three iterations: BP-03 ("Detailed reference materials must not be in
  body") failed in iterations 1 and 3, and BP-12 ("Templates and outputs must
  not be in body") errored in iteration 1 because the judge returned a `warning`
  verdict, which that test does not allow. Functional (`evals/functional/v10`,
  three iterations of every case): with the skill available, it loaded in 40 of
  the 54 runs that should trigger it and in none of the 24 runs that should not.
  Seventeen of the 132 runs started with a reduced context window, three of them
  among those 54; in the other 51 the skill loaded in 40. In the 54 runs with
  the skill available the agent passed 226 of 264 assertion checks and met the
  expected output in 49; without the skill it passed 144 of 264 and met it in 31
  of 54.
