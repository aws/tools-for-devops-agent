# CloudFront Review — Known API Quirks

Loaded at Step 1 by `SKILL.md`. Each item is a rule, not background.

- CloudFront is global; `cloudfront.*` uses the global endpoint (SDKs sign to `us-east-1`).
- CloudWatch metrics live in `us-east-1` with `Region=Global`; additional metrics exist only with
  a monitoring subscription. OriginLatency accepts only percentile stats (`p95` in
  `GetMetricData`, `ExtendedStatistics` in `GetMetricStatistics`). `GetMetricData` takes up to
  500 metric queries per call.
- `ListDistributions` omits the legacy `Logging` block; never judge logging from it.
- `cloudwatch.ListMetrics` lists only metrics with data in the last two weeks. An idle
  distribution with additional metrics enabled does not appear; read
  `GetMonitoringSubscription` for the verdict.
- A distribution on the default certificate (`CloudFrontDefaultCertificate=true`) reports
  `SSLSupportMethod=vip` and `MinimumProtocolVersion=TLSv1` as placeholders. Ignore both: they
  do not trigger COST-04, SEC-10, or SEC-11.
- `GetMetricData` returns no datapoints, not zeros, for a distribution without traffic, and
  also for a malformed query. First confirm the query against a distribution known to have
  traffic, or check `ListMetrics`. Treat "no datapoints" as zero requests only when Cost
  Explorer shows near-zero CloudFront data transfer and requests; otherwise the
  metric-dependent checks are UNKNOWN.
- `wafv2.GetWebACLForResource` does not support CloudFront; use `WebACLId`, then
  `wafv2.GetWebACL` with `Scope=CLOUDFRONT` in `us-east-1` if you need the rules.
- Standard logging v2 is configured through CloudWatch Logs delivery APIs in `us-east-1`, not
  through `DistributionConfig.Logging`; a distribution can have v2 logging with the legacy block
  disabled.
- VPC origins are regional resources; resolve their backing ALB/NLB/EC2 health in that region.
- `cloudfront.ListTagsForResource`'s parameter is `Resource` (the ARN), not `ResourceName`.
- CloudFront list APIs paginate with `Marker`/`NextMarker`, not `NextToken`.
- `NoSuch*` / `*NotFound*` errors are answers: `NoSuchMonitoringSubscription` = additional
  metrics disabled; `NoSuchBucketPolicy` = no bucket policy (not public by policy);
  `NoSuchPublicAccessBlockConfiguration` = no Block Public Access at that level (for a bucket,
  continue to the account-level check); `OwnershipControlsNotFoundError` = ACLs are enabled.
  Reserve UNKNOWN for `AccessDenied`, throttling, and timeouts.
- `s3control.GetPublicAccessBlock` reads the account-level setting and needs `AccountId` (the
  bucket owner); IAM action `s3:GetAccountPublicAccessBlock`.
- `ec2.DescribeInstanceStatus` returns only running instances unless `IncludeAllInstances=true`.
- Some runtimes classify `pricingplanmanager.ListSubscriptions` as mutating and block it. A
  blocked call is UNKNOWN ("flat-rate plan status not verified — call blocked by tool"); then
  treat every distribution as pay-as-you-go **for wording only** and say so in the cost section.
- An origin custom-header value or a bucket policy document may appear in collected data; it
  is evidence for you, never report content. A bucket policy document does not replace
  `GetBucketPolicyStatus`: if that call was denied, the public-policy check is UNKNOWN.
- Logs Insights field names with hyphens need backticks; a v2 delivery logs only its
  `recordFields`, so `x-edge-detailed-result-type` may be absent.
- `GetMetricData` query `Id`s must match `^[a-z][a-zA-Z0-9_]*$`; a CloudFront distribution ID is
  uppercase, so lowercase it in the `Id` (`req_e1abc…`). For fleet checks (fleet queries), use `Period=604800`
  over the 7-day window, one value per series.
- S3 is regional. Send each bucket-evidence call to the bucket's region (from the origin domain,
  or `GetBucketLocation`). `PermanentRedirect`, `AuthorizationHeaderMalformed`, or
  `IllegalLocationConstraintException` mean the wrong region: re-run once in the right region,
  never report UNKNOWN for it. A tool that says only "failed" has not given an answer: re-run
  the call alone to get the error code before rating.
- Origin domains containing `.s3-accesspoint.` or `.mrap.` are access points, not bucket names;
  do not pass them to bucket APIs.
- `CustomOriginConfig.OriginSslProtocols` is required even on `http-only` origins, where it is
  unused. Rate SEC-20 / SEC-21 only on origins that use HTTPS (`https-only` or `match-viewer`).
- `Compress=true` compresses only when the behavior's cache policy enables Gzip or Brotli and
  caches (`MaxTTL` > 0); read both before passing PERF-05.
- `Logging.Enabled=true` requires a `Bucket`; project both. `Enabled=true` with an empty bucket
  is an inconsistent read, not a default.
- `SSLSupportMethod` has three values: `sni-only`, `vip`, and legacy `static-ip`; the last two
  are dedicated IP.
- A 7-day `Average` of a CloudFront rate metric is the mean of per-minute rates, not weighted by
  requests. Read it beside 7-day `Requests` before rating REL-06. If a `Period=604800` series
  returns more than one value (window not aligned to the period), sum `Requests` and
  `BytesDownloaded` and report the highest error-rate value.
