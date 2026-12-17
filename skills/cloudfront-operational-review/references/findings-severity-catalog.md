# CloudFront Findings & Severity Catalog

Organized by AWS Well-Architected pillar. Used by `SKILL.md` Steps 4 and 7. Each row gives a
check ID, the check, the condition, the **evidence required** before the severity applies,
the severity, and the **Tier**: **F** = fleet (rated for every in-scope distribution), **D** =
deep-dive (rated only for the deep-dive set; "not evaluated — outside deep-dive set"
elsewhere). Cite the check ID in every finding. Checks are rated on the **rated set** (enabled
distributions, staging copies included and marked) unless the fleet query is marked "all
distributions".

Severities are starting points. **Escalate** for tier-1 or regulated (PCI, HIPAA) workloads.
The numeric thresholds (the 1,000-request floor on REL-06 and REL-17, the 10,000-request floor
on the top-quartile set, the 5xx and 4xx bands) are defaults chosen for a general audience;
change them here if your traffic profile differs, and the review applies the new values.
**Never lower** a severity for a non-production environment: annotate the finding
"non-production (`<evidence>`)" and order it after production items in Next Steps.

Every finding carries exactly one label from the table below. Compound labels ("HIGH (needs
validation)", "MEDIUM–HIGH") are not allowed; a range in a row ("LOW–MEDIUM") means pick one
using the row's condition. A finding that matches no row is INSPECT with "no catalog row".

If the required evidence cannot be collected (`AccessDenied`, unreadable bucket, origin in
another account, a subagent batch that returned nothing), report the check as **UNKNOWN —
manual verification required**, naming the API and error. The configuration-absent codes
listed in `SKILL.md` Known API quirks (for example, `NoSuchBucketPolicy`) mean the feature is
not configured: record a negative result, not UNKNOWN. `NoSuchBucket` on an origin bucket is a
missing origin (REL-08). Do not substitute a CloudFront-config inference for missing origin
evidence.

## Severity Definitions

| Severity | Definition | SLA |
|----------|------------|-----|
| CRITICAL | Immediate risk to availability, security, or data integrity | 24–48 hours |
| HIGH | Significant gap that could lead to incidents | 1 week |
| MEDIUM | Notable improvement opportunity | 30 days |
| LOW | Minor optimization or hardening | When convenient |
| INFO | Observation, no action required | N/A |
| INSPECT | Data collected, but the API cannot prove the outcome — manual inspection recommended | Inspect, then re-rate |
| UNKNOWN | Evidence could not be collected | Manual verification |

**INSPECT vs UNKNOWN.** UNKNOWN means a call failed or was not made. INSPECT means the calls
succeeded but the answer depends on application requirements or runtime behavior the API
does not expose. Every INSPECT finding says what to inspect and how.

## Security

| ID | Check | Condition | Evidence required | Severity | Tier |
|---|---|---|---|---|---|
| SEC-01 | WAF web ACL attached | `WebACLId` empty on an enabled, internet-facing distribution | `WebACLId` | HIGH (CRITICAL for auth'd/sensitive apps) | F |
| SEC-02 | S3 REST origin: bucket policy classified as public | REST origin (`S3OriginConfig`) with no OAC/OAI, `GetBucketPolicyStatus.IsPublic=true`, and `RestrictPublicBuckets` is not true at bucket or account level | `s3.GetBucketPolicyStatus`, `s3.GetPublicAccessBlock`, `s3control.GetPublicAccessBlock` (bucket owner account) | CRITICAL — word it "bucket policy classified as public; effective access is public unless an organization-level Block Public Access policy applies" | F |
| SEC-03 | S3 REST origin: bucket ACL grants public access | No OAC/OAI, ACLs enabled (`ObjectOwnership` not `BucketOwnerEnforced`), a `GetBucketAcl` grant to `AllUsers` or `AuthenticatedUsers`, and `IgnorePublicAcls` is not true at bucket or account level | `s3.GetBucketOwnershipControls`, `s3.GetBucketAcl`, the Block Public Access calls | CRITICAL — name what the grant permits (`READ` = public object listing, `WRITE` = public write, `WRITE_ACP` or `FULL_CONTROL` = anyone can change the ACL); same organization-level caveat | F |
| SEC-04 | S3 REST origin without OAC/OAI, no public path | Policy not public (or `RestrictPublicBuckets=true`) **and** public ACLs cannot apply (ACLs disabled, or `IgnorePublicAcls=true` at bucket or account level) — CloudFront cannot authenticate, so requests likely fail with 403 | All of the above | HIGH (availability) — confirm with 403ErrorRate or logs | F |
| SEC-05 | S3 REST origin without OAC/OAI, object ACLs unchecked | Policy not public (or `RestrictPublicBuckets=true`), no public bucket-ACL grant, ACLs enabled, and `IgnorePublicAcls` not true at bucket or account level — objects can still be public through object ACLs | All of the above, plus 403ErrorRate (additional metrics) or the log 403 share | HIGH (availability) when the 403 evidence shows requests failing; otherwise UNKNOWN — "object ACLs not checked" | F |
| SEC-06 | S3 REST origin, evidence incomplete | Any bucket, ACL, or account-level call returns `AccessDenied`, or the bucket is owned by another account, or the bucket calls were not made — and the readable evidence does not already settle the check | Error from the call, or `s3.ListBuckets` | UNKNOWN — name the API and error. Never HIGH from "no OAC/OAI" alone | F |
| SEC-07 | S3 website endpoint origin | Custom origin with an `s3-website` domain | Origin type | INFO — OAC/OAI cannot be used with website endpoints by design; the bucket must allow public reads. Recommend a REST origin with OAC only if website features (redirects, index documents) are not needed | F |
| SEC-08 | Origin Access Control | REST origin using legacy OAI instead of OAC | Origin config | MEDIUM | F |
| SEC-09 | OAC signing disabled | OAC attached with `SigningBehavior=never` | `ListOriginAccessControls` | MEDIUM | F |
| SEC-10 | TLS minimum protocol | `MinimumProtocolVersion` ≤ `TLSv1.1_2016` on a custom certificate | Viewer certificate | HIGH | F |
| SEC-11 | TLS minimum protocol | `MinimumProtocolVersion` = `TLSv1.2_2018/2019` (not 2021 or later) | Viewer certificate | LOW | F |
| SEC-12 | Viewer protocol policy | `allow-all` (plain HTTP permitted) on any behavior | Cache behaviors | HIGH | F |
| SEC-13 | Custom SSL certificate | Alternate domain name (CNAME) on a distribution that uses the default `*.cloudfront.net` certificate — CloudFront now requires a certificate covering the alias when one is added, so this appears only on legacy configurations | Aliases + viewer certificate | MEDIUM | F |
| SEC-14 | Viewer certificate expired | ACM `Status=EXPIRED`, or `NotAfter` in the past, attached to a distribution | `acm.DescribeCertificate` + `Enabled` + `Aliases` | CRITICAL on an enabled distribution with aliases (viewers on the alias get TLS errors). LOW on an enabled distribution with no aliases (viewers use the `*.cloudfront.net` certificate; clean-up) or on a disabled distribution | F |
| SEC-15 | Viewer certificate expiring, renewal at risk | `NotAfter` within 30 days **and** (`Type=IMPORTED`, or `RenewalEligibility=INELIGIBLE`, or `RenewalSummary.RenewalStatus` is `PENDING_VALIDATION` or `FAILED`) | `acm.DescribeCertificate` | HIGH | F |
| SEC-16 | Viewer certificate expiring, managed renewal | `NotAfter` within 30 days, `Type=AMAZON_ISSUED`, `RenewalEligibility=ELIGIBLE`, renewal not failed | `acm.DescribeCertificate` | INFO — ACM renews eligible certificates; note the date | F |
| SEC-17 | IAM-stored viewer certificate | `ViewerCertificate.IAMCertificateId` set | Viewer certificate | INSPECT — expiry not read by this review; check the IAM server certificate's expiration, and consider moving to ACM | F |
| SEC-18 | Origin protocol policy plaintext | Custom origin (not S3 website, not VPC origin) with `OriginProtocolPolicy=http-only`, or `match-viewer` on a behavior whose viewer protocol policy is `allow-all` — CloudFront-to-origin traffic crosses the internet unencrypted | Origin config + cache behaviors | MEDIUM; HIGH when the user confirms the distribution carries authenticated or sensitive data | F |
| SEC-19 | Origin protocol policy, S3 website or VPC origin | `http-only` to an S3 website endpoint (HTTP is its only protocol) or to a VPC origin (traffic stays on the AWS network) | Origin type | INFO — report it on its own row, even when it lists the same IDs as SEC-07 | F |
| SEC-20 | Origin SSL protocols | `OriginSslProtocols` includes `SSLv3` on a custom origin whose `OriginProtocolPolicy` is not `http-only` (the field is required but unused on `http-only` origins) | Origin config | MEDIUM | F |
| SEC-21 | Origin SSL protocols | `OriginSslProtocols` includes `TLSv1` or `TLSv1.1` on a custom origin whose `OriginProtocolPolicy` is not `http-only` (and not only those because the origin needs them) | Origin config | LOW | F |
| SEC-22 | Field-level encryption | Sensitive form fields (PII/PCI) without FLE | User-confirmed data classification | MEDIUM when confirmed; otherwise INSPECT — confirm whether forms carry PII/PCI | F |
| SEC-23 | Signed URLs / cookies | Private content without `TrustedKeyGroups` | User-confirmed private content | MEDIUM when confirmed; otherwise INFO | F |
| SEC-24 | Geo restriction | Geo/regulatory-locked content with `RestrictionType=none` | User-confirmed requirement | LOW when confirmed and content is not regulated, MEDIUM when regulated; otherwise INSPECT — confirm whether geo or regulatory limits apply | F |
| SEC-25 | Security response headers | No response headers policy (HSTS, X-Content-Type-Options) | Cache behaviors | LOW | F |
| SEC-26 | Lambda@Edge / Functions | Edge functions associated with viewer-request/response events that may alter security behavior | Function associations | INSPECT — code is not read; confirm what the function changes | F |

Block Public Access applies the most restrictive of bucket, account, and organization settings
([S3 Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)).

## Reliability

| ID | Check | Condition | Evidence required | Severity | Tier |
|---|---|---|---|---|---|
| REL-01 | Origin failover absent | Single origin, no origin group, on a distribution the user marks critical | Origins + origin groups | MEDIUM (HIGH for tier-1); INFO when criticality is unconfirmed | F |
| REL-02 | Failover status codes | Origin group omits 500/502/503/504 from `FailoverCriteria.StatusCodes` | Origin group config | MEDIUM | F |
| REL-03 | Failover configured | Origin group present with 5xx codes | Origin group config | INSPECT — configuration cannot prove failover triggers or that the secondary serves the same content; inspect the secondary origin's health and content, or test in a non-production copy | F |
| REL-04 | Failover vs allowed methods | Behavior targeting an origin group allows POST/PUT/PATCH/DELETE — those requests never fail over | `AllowedMethods` on the behavior | MEDIUM for write-heavy/API behaviors; INFO otherwise. Never report failover as a full reliability pass for such behaviors | F |
| REL-05 | OPTIONS failover | `AllowedMethods` includes OPTIONS but `CachedMethods` excludes it — OPTIONS will not fail over | `CachedMethods` | LOW | F |
| REL-06 | 5xx error rate | `5xxErrorRate` 7-day avg > 0.5% (LOW), > 1% (HIGH), > 5% (CRITICAL) | Default metric + 7-day `Requests` | LOW / HIGH / CRITICAL by the band. The 7-day Average is an unweighted mean of per-minute rates, so a few failed requests on a quiet distribution inflate it: with fewer than 1,000 `Requests` in 7 days, cap at LOW and state the request count | F |
| REL-07 | Origin error trend | Custom-origin 502/503/504 rising over 7 days | Additional metrics or logs | HIGH | D |
| REL-08 | S3 origin bucket missing | Any bucket call for an origin bucket returns `NoSuchBucket` | Error from the S3 call | HIGH — origin requests fail, and another account can re-register the bucket name | F |
| REL-09 | VPC origin backing health | Backing ALB/NLB has unhealthy targets, or load balancer is not `active` | `elbv2.DescribeLoadBalancers`, `DescribeTargetHealth` in the backing region | HIGH | F |
| REL-10 | VPC origin single-AZ | Backing load balancer spans one Availability Zone | `DescribeLoadBalancers.AvailabilityZones` | MEDIUM | F |
| REL-11 | VPC origin EC2 health | Backing instance state is not `running`, or `InstanceStatus`/`SystemStatus` is impaired | `ec2.DescribeInstanceStatus` (`IncludeAllInstances=true`) | HIGH | F |
| REL-12 | VPC origin evidence unavailable | Backing resource could not be described | Error from ELB/EC2 calls | UNKNOWN — `GetVpcOrigin` alone identifies the resource but not its health | F |
| REL-13 | Connection settings | `ConnectionAttempts=1` with no failover | Origin config | MEDIUM | F |
| REL-14 | Origin timeouts, latency evidence | p95 `OriginLatency` within 20% of `OriginReadTimeout` | Origin config + p95 OriginLatency | MEDIUM | F |
| REL-15 | Origin timeouts, no evidence | Custom or VPC origin on a default timeout (read 30 s or keep-alive 5 s) with no p95 OriginLatency to compare | Origin config (`CustomOriginConfig` or `VpcOriginConfig`) | INSPECT — "using default (<value>); confirm against application behavior". N/A for S3 REST origins | F |
| REL-16 | Distribution status | Stuck `InProgress` well beyond the deploy window | `GetDistribution.Status` | MEDIUM | F |
| REL-17 | 4xx error rate | `4xxErrorRate` 7-day avg > 10% | Default metric + 7-day `Requests` | MEDIUM; LOW with fewer than 1,000 `Requests` in 7 days (unweighted mean, as REL-06). Say which codes are known: 401/403/404 rates exist only with additional metrics; otherwise "code breakdown not available". Where SEC-04/SEC-05 applies, cite it as the likely cause rather than a second root cause | F |

## Performance

| ID | Check | Condition | Evidence required | Severity | Tier |
|---|---|---|---|---|---|
| PERF-01 | Cache hit ratio | `CacheHitRate` 7-day avg < 95% (LOW), < 90% (MEDIUM), < 80% (HIGH) on a distribution where at least one behavior caches; label mixed distributions per metrics-thresholds Notes | Additional metric | LOW / MEDIUM / HIGH by the band | F |
| PERF-02 | Cache hit ratio, log-derived | Same thresholds from the log-derived approximation | Step 5 log query | MEDIUM / HIGH | D |
| PERF-03 | Cache hit ratio, uncached by design | No behavior caches (`MaxTTL` 0) | Cache policies | INFO | F |
| PERF-04 | Cache hit ratio unavailable | Additional metrics off and no queryable logs (or outside deep-dive set), on a distribution not rated PERF-03 | Monitoring subscription + Step 5 outcome | UNKNOWN | F |
| PERF-05 | Compression | `Compress=false` on a behavior that serves text, JSON, HTML, CSS, or JavaScript — known from its path pattern (`*.js`, `*.css`, `*.html`, `/api/*`) or user confirmation; or `Compress=true` with a cache policy that disables both Gzip and Brotli (CloudFront then does not compress). Behaviors on a `MaxTTL` 0 policy are not rated here — see PERF-03 | Cache behaviors + cache policies (`EnableAcceptEncodingGzip`, `EnableAcceptEncodingBrotli`) | MEDIUM when the content type is known; INSPECT — "confirm content type" — when `Compress=false` and the content type is not known | F |
| PERF-06 | HTTP version | HTTP/1.1 only | Distribution config | MEDIUM | F |
| PERF-07 | HTTP version | `HttpVersion` is `http2` (no HTTP/3) | Distribution config | LOW | F |
| PERF-08 | Origin Shield | Custom or S3 origin on a distribution in the top-quartile set (fleet queries) of rated-set `Requests` without Origin Shield | Origins + Requests | LOW; MEDIUM when PERF-01 also fails | F |
| PERF-09 | Origin latency | p95 `OriginLatency` > 500 ms (> 1500 ms: HIGH) | Additional metric (p95) | MEDIUM / HIGH | F |
| PERF-10 | Cache key hygiene | Custom cache policy on a behavior that caches (`MaxTTL` > 0) puts all cookies (`CookieBehavior=all`) or all query strings (`QueryStringBehavior=all`) in the cache key, or whitelists more than 10 headers (cache policies allow only `none` or `whitelist` for headers); or a behavior on legacy cache settings (no cache policy) that forwards all cookies or all query strings with `MaxTTL` > 0. Managed policies are not flagged | `ListCachePolicies` (full policy config), or the behavior's `ForwardedValues` | MEDIUM | F |

## Cost Optimization

Report account-level cost plus per-distribution usage drivers. Do not compute a per-distribution
dollar figure unless resource-level billing data (`GetCostAndUsageWithResources` or the usage
report's `Resource` column) provides it. Name a "main cost driver" only from Cost Explorer usage
types.

| ID | Check | Condition | Evidence required | Severity | Tier |
|---|---|---|---|---|---|
| COST-01 | Price class | `PriceClass_All` for a region-limited audience (pay-as-you-go only) | Price class + user-confirmed audience | MEDIUM when confirmed; otherwise INSPECT — confirm viewer geography | F |
| COST-02 | Cache hit ratio → cost | Low cache hit ratio raising origin fetch and data transfer (behaviors that cache only) | PERF-01 or PERF-02 | MEDIUM; UNKNOWN wherever PERF-01 is UNKNOWN (PERF-04) — never "no finding" | F |
| COST-03 | Unused distribution | `Enabled=false`, or `Requests` 7-day sum ≈ 0 on an enabled distribution | Default metric; "no datapoints" counts as ≈ 0 only with Cost Explorer showing near-zero CloudFront usage (see SKILL.md Known API quirks) | MEDIUM; UNKNOWN when traffic cannot be established | F |
| COST-04 | Dedicated-IP custom SSL | `ViewerCertificate.SSLSupportMethod` is `vip` (or legacy `static-ip`) on a custom certificate — billed a monthly charge per distribution ([pricing](https://aws.amazon.com/cloudfront/pricing/)) | Viewer certificate | MEDIUM — recommend `sni-only` unless the user confirms non-SNI clients must be served. Not the "main cost driver" unless Cost Explorer usage types show it | F |
| COST-05 | Additional metrics on idle | Monitoring subscription on a near-zero-traffic distribution | Monitoring subscription + Requests | LOW | F |
| COST-06 | Cost-allocation tags | Missing `Environment`, `Owner`, `CostCenter`, `Application` | Tags | LOW | D |
| COST-07 | Flat-rate plan fit | Distribution in a flat-rate plan with usage far above or below the tier allowance | `pricingplanmanager.ListSubscriptions` + Requests/BytesDownloaded | INFO when within allowance, LOW when far above or below it. Do not present per-GB or per-request savings for flat-rate distributions | F |

## Operational Excellence

| ID | Check | Condition | Evidence required | Severity | Tier |
|---|---|---|---|---|---|
| OPS-01 | CloudWatch alarms | No metric, metric-math, or composite alarm covers `5xxErrorRate` / `TotalErrorRate` | `DescribeAlarms` (Metric + Composite) | MEDIUM | F |
| OPS-02 | CloudWatch alarms | No alarm covers p95 `OriginLatency` / `CacheHitRate` — **only when additional metrics are enabled** | `DescribeAlarms` + monitoring subscription | MEDIUM | F |
| OPS-03 | Standard logging | Legacy `Logging.Enabled=false` **and** no v2 delivery source/delivery for the distribution | `GetDistribution` `Logging.Enabled` + `Logging.Bucket` + `logs.DescribeDeliverySources` / `DescribeDeliveries` | MEDIUM. `Enabled=true` with no bucket after one re-read is UNKNOWN, never assumed on or off | F |
| OPS-04 | Standard logging, v2 unreadable | Legacy logging off and delivery-source calls return `AccessDenied` | Error from logs calls | UNKNOWN | F |
| OPS-05 | Log signals unavailable | Destination is S3 or Firehose, legacy logging only, output not JSON, or the Logs Insights query is denied | `DescribeDeliveries` / `DescribeDeliveryDestinations`, or the query error | UNKNOWN — name the reason; rely on CloudWatch metrics | D |
| OPS-06 | Additional metrics | Monitoring subscription disabled | `GetMonitoringSubscription` (read per distribution; `ListMetrics` alone misses idle distributions) | LOW; MEDIUM on a distribution in the top-quartile set (fleet queries) of rated-set `Requests` | F |
| OPS-07 | Real-time logs | Absent for a high-value distribution needing sub-minute visibility (Kinesis Data Streams) | `RealtimeLogConfigArn` + `ListRealtimeLogConfigs` + user-confirmed high-value distributions | LOW when the user names a high-value distribution without real-time logs; otherwise INFO, one account-level row ("no high-value distribution confirmed; `<n>` real-time log configs") | F |
| OPS-08 | Default root object | Not set on a website distribution — one with an S3 website-endpoint origin (`s3-website`) as the default behavior's target, or one the user confirms serves a website | Distribution config | LOW. Every other distribution is N/A for OPS-08 (no INSPECT row): a missing root object on an API or media distribution is not a defect | F |
| OPS-09 | Operational tags | Missing `Environment`, `Owner`, `Runbook`, `OnCall` | Tags | LOW | D |
| OPS-11 | Orphaned continuous deployment policy | A policy from `ListContinuousDeploymentPolicies` whose ID no distribution's `ContinuousDeploymentPolicyId` carries — its staging distribution receives no traffic and cannot be promoted | `ListContinuousDeploymentPolicies` + Step 4 `cdp` on every distribution | LOW — name the policy ID and its staging distribution; attach it to the intended primary or delete the policy and the staging copy | F |
| OPS-10 | Orphaned VPC origin | A VPC origin from `ListVpcOrigins` that no distribution in the account references | `ListVpcOrigins` + full `ListDistributions` inventory | LOW — clean up or document; report the VPC origin ID and its backing resource | F |

## Best-Practices Checklist (quick pass/fail)

### Security
- [ ] WAF web ACL attached to internet-facing distributions (`WebACLId`)
- [ ] `MinimumProtocolVersion` ≥ `TLSv1.2_2021`; viewer certificate valid and renewable
- [ ] `ViewerProtocolPolicy` = `redirect-to-https` or `https-only`
- [ ] Custom origins use `https-only` with TLSv1.2+
- [ ] S3 REST origins use **OAC** with signing enabled; bucket policy not public, no public ACL, Block Public Access on (bucket or account)
- [ ] S3 website origins identified as such (OAC not applicable)
- [ ] Custom domains use an ACM certificate (not the default cert), SNI unless non-SNI clients are required
- [ ] Response headers policy adds HSTS + security headers

### Reliability
- [ ] Origin groups configured for critical distributions, with 5xx failover codes (behavior inspected)
- [ ] Failover-dependent behaviors serve GET/HEAD/OPTIONS (POST/PUT never fail over)
- [ ] VPC origin backing target healthy and multi-AZ (verified with ELB/EC2 APIs)
- [ ] `5xxErrorRate` within error budget (< 0.5%)

### Performance
- [ ] `CacheHitRate` ≥ 95%
- [ ] Compression enabled on compressible content types
- [ ] `HttpVersion` = `http2and3`
- [ ] Cache key excludes unneeded headers, cookies, and query strings
- [ ] p95 `OriginLatency` within the origin's expected range

### Cost Optimization
- [ ] Price class matches audience geography (pay-as-you-go)
- [ ] Flat-rate plan tier matches observed usage
- [ ] No enabled-but-idle distributions; no dedicated-IP SSL without need
- [ ] Cost-allocation tags applied

### Operational Excellence
- [ ] Alarms (metric, metric-math, or composite) on `5xxErrorRate` and `TotalErrorRate`
- [ ] Standard logging enabled (legacy or v2)
- [ ] Monitoring subscription enabled where cache/latency visibility is needed
- [ ] No orphaned VPC origins
- [ ] Operational tags present
