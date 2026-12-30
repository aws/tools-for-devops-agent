# S3 Failure Diagnosis - Request Rate, 503 and 500

## (d) Request-Rate, 503 SlowDown, and 500 InternalError

Sources: CloudWatch `5xxErrors`, `4xxErrors`, request metrics per prefix.

`5xxErrors` and `4xxErrors` are request metrics ("The AWS/S3 namespace
includes the following request metrics.", [metrics-dimensions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/metrics-dimensions.html)),
which a bucket publishes only after opt-in: "To learn how to opt in to getting
these metrics, see CloudWatch metrics configurations."
([cloudwatch-monitoring](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudwatch-monitoring.html)).
On a general purpose bucket (directory bucket: c.2 in lifecycle.md), read
`ListBucketMetricsConfigurations` first ("To use this operation, you must
have permissions to perform the s3:GetMetricsConfiguration action.",
[ListBucketMetricsConfigurations](https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListBucketMetricsConfigurations.html)),
which `AIDevOpsAgentAccessPolicy` version 19 allows. With no configuration, or
if the read is refused, say the metric check was not performed and ask the user
for the client's error counts.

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

Plus an orthogonal rule, this skill's own (no saved AWS page states it): a
**reproducible** 500 (the same object returning 500 consistently) is worth
raising **regardless of rate**. AWS says: "If you continue to receive a high
amount of 5xx status error rates, then contact AWS Support. Include multiple
Amazon S3 request ID pairs for requests that fail with a 5xx status error
code." ([http-5xx-errors-s3](https://repost.aws/knowledge-center/http-5xx-errors-s3)).

Severity mapping:

- Sustained rate above the applicable threshold, **or** a reproducible 500:
  High or Critical, and a support case is warranted.
- Below threshold and non-reproducible: **Low** - retry with backoff, this is
  expected. Say so plainly: there is nothing to fix and no case to open.

**503 SlowDown** ("Please reduce your request rate") with rising `5xxErrors`
routes to (d.2).

**A 503 on an Expedited restore is not SlowDown.** A 503 with the code
`GlacierExpeditedRetrievalNotAvailable` on a `RestoreObject` request with the
Expedited tier is a retrieval capacity error. [RestoreObject API
reference](https://docs.aws.amazon.com/AmazonS3/latest/API/API_RestoreObject.html):
"Returned if there is insufficient capacity to process the Expedited request.
This error applies only to Expedited retrievals and not to S3 Standard or Bulk
retrievals." [How do I troubleshoot an HTTP 500 or 503 error from Amazon
S3?](https://repost.aws/knowledge-center/http-5xx-errors-s3) gives the
remedies: "Use provisioned capacity units to make sure that there's Expedited
retrieval capacity available on demand.", "You can also use Standard or Bulk
retrieval options." and "You can retry the retrieval." Do not route it to
(d.2).

### (d.2) Seven causes and candidates of 503 SlowDown and related throttling, with their remedies

Do not stop at hot prefix. Prefix sharding is not the fix for causes 2, 3, 5
and 6. For cause 7, the page's remedies are the version target and the
lifecycle rule that cause quotes.

1. **Index or partition throttle** (general purpose bucket; directory bucket:
   c.2 in lifecycle.md). [Optimizing
   performance](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html):
   "Amazon S3 supports at least 3,500 PUT/COPY/POST/DELETE or 11,000 GET/HEAD
   requests per second per partitioned prefix and automatically scales to higher
   request rates as your traffic grows." Exceeding this on one prefix causes SlowDown even when the
   bucket overall is lightly loaded. Fix: distribute keys across more prefixes.
2. **Concurrent requests to the same key.** [How do I troubleshoot an HTTP 500
   or 503 error from Amazon
   S3?](https://repost.aws/knowledge-center/http-5xx-errors-s3): "In some
   scenarios, rapid concurrent requests to the same key can result in a 503
   response. In these scenarios, it's a best practice to retry failed
   requests." The requests go to one key, so spreading keys across prefixes does
   not change them. Fix: retry the failed requests.
3. **DNS and a single IP address.** [Performance design patterns for Amazon
   S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html):
   "DNS queries for Amazon S3 cycle through a large list of IP endpoints. But
   caching resolvers or application code that reuses a single IP address do not
   benefit from address diversity and the load balancing that follows from it."
   The page does not name 503 for this, so give it as a candidate when the
   clients sit behind a caching resolver or reuse one address. The page names
   netstat as a way to see the addresses in use, and: "When you retry a request,
   we recommend using a new connection to Amazon S3 and performing a fresh DNS
   lookup."
4. **Cross-Region copy bandwidth.** The article named in cause 2 says S3 might
   send a "503 Slow Down" response "if your requests exceed the bandwidth that's
   available to you to copy across AWS Regions." Relevant when
   a migration or backfill copies across Regions. The article lists four
   general actions for 5xx errors (a retry mechanism, a gradual increase in
   request rates, distributing objects across multiple prefixes, and monitoring
   5xx responses), and none is specific to cross-Region bandwidth.
5. **AWS Key Management Service (AWS KMS) request quota.** [Request quotas (AWS KMS Developer
   Guide)](https://docs.aws.amazon.com/kms/latest/developerguide/requests-per-second.html):
   "These requests count toward your quota, so AWS KMS throttles the requests if
   you exceed a combined total of 5,500 (or 10,000 or 50,000 depending upon your
   AWS Region) uploads or downloads per second of S3 objects encrypted with
   SSE-KMS." For Cross-Region Replication, [Replicating encrypted objects
   (SSE-S3, SSE-KMS, DSSE-KMS,
   SSE-C)](https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-config-for-kms-objects.html)
   says: "you might experience throttling (HTTP 503 Service Unavailable errors).
   Throttling occurs when the number of AWS KMS transactions per second exceeds
   the current quota." Outside replication, these pages do not name the error S3
   returns, so give KMS as a candidate when the objects use SSE-KMS. Recommend
   **S3 Bucket Keys** first: [Reducing the cost of SSE-KMS with Amazon S3 Bucket
   Keys](https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucket-key.html)
   says a bucket-level key works "by decreasing the request traffic from Amazon
   S3 to AWS KMS". Then a KMS quota increase: the quotas page says "All AWS KMS
   request quotas are adjustable, except for the AWS CloudHSM key store request
   quota."
6. **Hot object.** [Performance design patterns for Amazon
   S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html):
   "If an application generates high request rates (typically sustained rates
   of over 5,000 requests per second to a small number of objects), it might
   receive HTTP 503 slowdown responses." Prefix sharding does not spread
   requests for one object. Fix: the page's next sentence, "If these errors
   occur, each AWS SDK implements automatic retry logic using exponential
   backoff."; and for repeated reads, a cache, from the same page: "If a
   workload is sending repeated GET requests for a common set of objects, you
   can use a cache such as Amazon CloudFront or Amazon ElastiCache to optimize
   performance."
7. **Objects with millions of versions** (versioning-enabled bucket).
   [Troubleshooting
   versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/troubleshooting-versioning.html):
   "If a versioning-enabled bucket contains objects with millions of versions,
   an increase in 503 Service Unavailable errors can occur." Give it as a
   candidate when `GetBucketVersioning` shows `Enabled` and the workload
   overwrites the same keys. The page: "To determine which objects have
   millions of versions, use S3 Inventory." `ListBucketInventoryConfigurations`
   (IAM action `s3:GetInventoryConfiguration`, allowed by
   `AIDevOpsAgentAccessPolicy` version 19) shows whether the bucket has an
   inventory; the report itself is object data, so ask the user for it, and
   mark the check **not performed** if it is not supplied. Fix, from the same
   page: "We recommend storing less than one hundred thousand versions for each
   object." and "Enable a lifecycle rule to expire the previous versions of
   objects."

**`DeleteObjects`:** the pages above do not say how a `DeleteObjects` request
counts against the per-prefix request rate, so state no per-object figure for
it. [DeleteObjects API
reference](https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteObjects.html):
"The request can contain a list of up to 1,000 keys that you want to delete."

### (d.3) Scaling behavior that changes the recommendation

On a general purpose bucket (directory bucket: c.2 in lifecycle.md), [Performance design
patterns for Amazon
S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance-design-patterns.html)
says: "Amazon S3 automatically scales in response to sustained new request
rates, dynamically optimizing performance. While Amazon S3 is internally
optimizing for a new request rate, you will receive HTTP 503 request responses
temporarily until the optimization completes." For a workload that jumps to its
peak, the same page advises to "gradually increase your traffic over time
rather than immediately jumping to peak rates" and, on a 503, to "implement
retry logic with exponential backoff". The SDK [Retry
behavior](https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html)
page says its standard mode "retries failed requests using exponential backoff
with jitter", for behavior that, the page says, "requires opting in until it
becomes the default behavior".
Always confirm backoff with jitter is implemented before recommending a
key-scheme change.

**Fix output:** name which of the seven causes the evidence supports, give that
cause's own remedy (not prefix sharding by default), and confirm
backoff-with-jitter.
