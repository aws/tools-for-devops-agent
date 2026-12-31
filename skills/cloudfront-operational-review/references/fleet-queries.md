# CloudFront Review — Fleet Queries and Reads

Loaded by `SKILL.md` at Step 1. It holds the exact calls, projections, and JMESPath filters
for every review, from one distribution to a whole account, so fleet checks come from the API
rather than from reading rows.

## Rules for every query and read

- **Batch independent calls.** Issue the calls in each section in parallel, in as few turns
  as possible; record one `API | error` line per failed call.
- **Exact projections, no distillation.** Use the JMESPath filters below on the API call. If
  the tool wraps the response (for example under an account key), apply the expression to
  the API response object. Test a projection once on one page if unsure; do not iterate on
  syntax more than twice — return the raw field list instead.
- **No retries on `AccessDenied` or on a call the tool blocks.** Record the error and move on.
  Retry throttling once.
- **Run independent calls in parallel.** Per-bucket and per-distribution calls have no
  dependencies on each other.
- **Every per-resource result must carry its own ID.** Parallel results can come back in any
  order, so matching them by call order can attribute one distribution's configuration to
  another. Use `GetDistribution` (not `GetDistributionConfig`) with a projection
  that starts with the ID, for example
  `Distribution.{id:Id,logging:DistributionConfig.Logging.{en:Enabled,b:Bucket},origins:DistributionConfig.Origins.Items[].DomainName}`;
  for S3 calls, record the bucket name with each result. If a result has no ID, re-run that
  call alone before using it. A deep-dive origin projection must include both
  `S3OriginConfig.OriginAccessIdentity` and `OriginAccessControlId`; a field you did not
  project is unknown, not empty.
## Configuration projections (Step 2)

`cloudfront.ListDistributions` in `us-east-1`, once per projection (paginate `Marker` if
`IsTruncated`). Return the four result sets as-is.

```
P1 basics:   DistributionList.Items[].{id:Id,en:Enabled,stg:Staging,status:Status,dom:DomainName,aliases:Aliases.Items,comment:Comment,waf:WebACLId,price:PriceClass,http:HttpVersion,ipv6:IsIPV6Enabled,cert:ViewerCertificate.{def:CloudFrontDefaultCertificate,acm:ACMCertificateArn,iam:IAMCertificateId,ssl:SSLSupportMethod,min:MinimumProtocolVersion},geo:Restrictions.GeoRestriction.RestrictionType,lmt:LastModifiedTime}
P2 origins:  DistributionList.Items[].{id:Id,o:Origins.Items[].{id:Id,dom:DomainName,s3:S3OriginConfig!=null,oai:S3OriginConfig.OriginAccessIdentity,oac:OriginAccessControlId,proto:CustomOriginConfig.OriginProtocolPolicy,ssl:CustomOriginConfig.OriginSslProtocols.Items,read:CustomOriginConfig.OriginReadTimeout,ka:CustomOriginConfig.OriginKeepaliveTimeout,vpc:VpcOriginConfig.VpcOriginId,shield:OriginShield.Enabled,attempts:ConnectionAttempts,hdrs:CustomHeaders.Items[].HeaderName}}
P3 groups:   DistributionList.Items[].{id:Id,g:OriginGroups.Items[].{id:Id,codes:FailoverCriteria.StatusCodes.Items,members:Members.Items[].OriginId}}
P4 behaviors: DistributionList.Items[].{id:Id,d:DefaultCacheBehavior.{t:TargetOriginId,vpp:ViewerProtocolPolicy,m:AllowedMethods.Items,cm:AllowedMethods.CachedMethods.Items,c:Compress,cp:CachePolicyId,orp:OriginRequestPolicyId,rhp:ResponseHeadersPolicyId,tkg:TrustedKeyGroups.Enabled,fa:FunctionAssociations.Items[].EventType,lfa:LambdaFunctionAssociations.Items[].EventType,rtl:RealtimeLogConfigArn},b:CacheBehaviors.Items[].{p:PathPattern,t:TargetOriginId,vpp:ViewerProtocolPolicy,m:AllowedMethods.Items,cm:AllowedMethods.CachedMethods.Items,c:Compress,cp:CachePolicyId,rhp:ResponseHeadersPolicyId,tkg:TrustedKeyGroups.Enabled}}
```

`hdrs` returns header **names** only, so header values never enter the conversation.
## Account-level reads (Step 3)

- `ListCachePolicies`, once with `Type=custom` and once with `Type=managed` (MaxTTL decides
  whether a behavior caches; managed policies include CachingDisabled), projection: `CachePolicyList.Items[].CachePolicy.{id:Id,name:CachePolicyConfig.Name,max:CachePolicyConfig.MaxTTL,h:CachePolicyConfig.ParametersInCacheKeyAndForwardedToOrigin.HeadersConfig.HeaderBehavior,ck:CachePolicyConfig.ParametersInCacheKeyAndForwardedToOrigin.CookiesConfig.CookieBehavior,qs:CachePolicyConfig.ParametersInCacheKeyAndForwardedToOrigin.QueryStringsConfig.QueryStringBehavior,gz:CachePolicyConfig.ParametersInCacheKeyAndForwardedToOrigin.EnableAcceptEncodingGzip,br:CachePolicyConfig.ParametersInCacheKeyAndForwardedToOrigin.EnableAcceptEncodingBrotli}`; `gz`/`br` feed PERF-05), `ListOriginAccessControls` (projection `OriginAccessControlList.Items[].{id:Id,signing:SigningBehavior,type:OriginAccessControlOriginType}` for SEC-09), `ListOriginRequestPolicies`, `ListResponseHeadersPolicies`, `ListFieldLevelEncryptionConfigs`, `ListCloudFrontOriginAccessIdentities`, `ListKeyGroups`, `ListFunctions`, `ListRealtimeLogConfigs`, `ListContinuousDeploymentPolicies` (projection `ContinuousDeploymentPolicyList.Items[].ContinuousDeploymentPolicy.{id:Id,en:ContinuousDeploymentPolicyConfig.Enabled,stg:ContinuousDeploymentPolicyConfig.StagingDistributionDnsNames.Items}` for staging pairing), `ListVpcOrigins` (then `GetVpcOrigin` per VPC origin → `VpcOrigin.VpcOriginEndpointConfig.Arn`) — counts, IDs, and the fields named.
- VPC origin backing health, for each VPC origin an in-scope distribution references: in the
  backing resource's region, `elasticloadbalancing.DescribeLoadBalancers` (state, Availability
  Zones) and `DescribeTargetGroups` + `DescribeTargetHealth` for an ALB/NLB, or
  `ec2.DescribeInstanceStatus` (`IncludeAllInstances=true`) for an instance (REL-09–REL-12).
- `acm.DescribeCertificate` for each distinct `ACMCertificateArn` (derive from
  `DistributionList.Items[].ViewerCertificate.ACMCertificateArn`, deduplicated). Projection:
  `Certificate.{arn:CertificateArn,status:Status,after:NotAfter,type:Type,elig:RenewalEligibility,renew:RenewalSummary.RenewalStatus,inuse:InUseBy}`.
- `logs.DescribeDeliverySources`, `DescribeDeliveries`, `DescribeDeliveryDestinations`
  (`us-east-1`): rows of distribution ARN → destination type, log group, `outputFormat`.
- `cloudwatch.DescribeAlarms` (`AlarmTypes` = `MetricAlarm`, `CompositeAlarm`), filter:
  `{metric:MetricAlarms[?Namespace=='AWS/CloudFront' || length(Metrics[?MetricStat.Metric.Namespace=='AWS/CloudFront'] || `[]`) != `0`].{n:AlarmName,m:MetricName,d:Dimensions,mm:Metrics[].MetricStat.Metric.Dimensions},composite:CompositeAlarms[].{n:AlarmName,r:AlarmRule}}`.
- `cloudwatch.ListMetrics` (`Namespace=AWS/CloudFront`, `MetricName=CacheHitRate`): distribution
  IDs listed. This shows only metrics with data in the last two weeks, so it is a hint for
  which additional-metric searches to run, not the OPS-06 verdict — the per-distribution reads reads the
  subscription itself.
## Metrics and cost (Step 3)

One `cloudwatch.GetMetricData` in `us-east-1`, 7-day window, with **one `SEARCH` expression per
metric** — each returns a series for every distribution, labeled with its ID, so 5 queries
cover the whole fleet. Do not build per-distribution queries.

```
[{"Id":"req","Expression":"SEARCH('{AWS/CloudFront,DistributionId,Region} MetricName=\"Requests\"', 'Sum', 604800)"},
 {"Id":"bytes","Expression":"SEARCH('{AWS/CloudFront,DistributionId,Region} MetricName=\"BytesDownloaded\"', 'Sum', 604800)"},
 {"Id":"e4","Expression":"SEARCH('{AWS/CloudFront,DistributionId,Region} MetricName=\"4xxErrorRate\"', 'Average', 604800)"},
 {"Id":"e5","Expression":"SEARCH('{AWS/CloudFront,DistributionId,Region} MetricName=\"5xxErrorRate\"', 'Average', 604800)"},
 {"Id":"tot","Expression":"SEARCH('{AWS/CloudFront,DistributionId,Region} MetricName=\"TotalErrorRate\"', 'Average', 604800)"}]
```

Only for distributions with a monitoring subscription (Step 4), add searches for
`CacheHitRate` and the 401/403/404/502/503/504 `ErrorRate` metrics (Average), and
`OriginLatency` with `p95`. Each `SEARCH` returns at most 500 series; above 500 distributions,
split the search by ID prefix (`DistributionId=E1`) or by an explicit list
(`DistributionId=("E1…" OR "E2…")`) so each search stays under 500. A distribution
missing from the results, or with an empty `Values` list, has "no datapoints". If every
distribution is empty for 7 days, run the `req` search once more over 30 days with `Period`
86400 and report the latest datapoint date ("no requests in 7 days; last traffic
<date>"), so an idle fleet is reported with context.

`ce.GetCostAndUsage`: latest full month, `MONTHLY`, Service = "Amazon CloudFront", grouped by
`USAGE_TYPE`. Return usage type → cost and usage quantity.

The 7-day trend for REL-07 (6-hour periods) is a deep-dive read (Step 6): the same `5xxErrorRate`
search, or the 502/503/504 searches, with `Period` 21600, restricted to the deep-dive set.
## S3 origin evidence (Step 3)

Derive buckets in one call: `ListDistributions` with the "S3 REST origins without OAC/OAI"
filter below. Only these REST origins need S3 calls; website endpoints (`s3-website`) and
origins with OAC or OAI need none.

**Bucket name and region from the origin domain.** Strip, in this order, the first suffix that
matches: `.s3.<region>.amazonaws.com`, `.s3-<region>.amazonaws.com` (legacy dash form),
`.s3.amazonaws.com`. The region is the `<region>` part; `.s3.amazonaws.com` means resolve the
region with `s3.GetBucketLocation` (an empty `LocationConstraint` is `us-east-1`). If the domain
is an access point (`.s3-accesspoint.`) or a Multi-Region Access Point (`.mrap.` /
`.accesspoint.s3-global.`), it is not a bucket name: do not call the bucket APIs; rate the
origin SEC-06 UNKNOWN — "access point origin; bucket evidence not collected".

Per bucket, in parallel, **in the bucket's region**: `GetBucketPolicyStatus`,
`GetPublicAccessBlock`, `GetBucketOwnershipControls`, `GetBucketAcl` (only if ownership is not
`BucketOwnerEnforced`), and `ListBuckets` (`Prefix` = bucket, any region). Once per owner
account: `s3control.GetPublicAccessBlock`. Do not read the bucket policy document.

Record each result as `bucket | API | outcome`, where outcome is the value read or the exact
error code. Classify errors with the API quirks list before rating: `NoSuchBucketPolicy`,
`NoSuchPublicAccessBlockConfiguration`, and `OwnershipControlsNotFoundError` are negative
answers; `PermanentRedirect`, `AuthorizationHeaderMalformed`, or `IllegalLocationConstraintException`
mean the call went to the wrong region — re-run it once in the bucket's region; only
`AccessDenied`, throttling, and timeouts are UNKNOWN. A tool that reports a call as "failed"
without the error code is not evidence either way: re-run it alone to get the code.

## Per-distribution reads (Step 4)

For every in-scope distribution, in parallel:
- `cloudfront.GetDistribution` projected to
  `Distribution.{id:Id,logging:DistributionConfig.Logging.{en:Enabled,b:Bucket},root:DistributionConfig.DefaultRootObject,cdp:DistributionConfig.ContinuousDeploymentPolicyId}`
  — legacy logging (it matters where Step 3 found no v2 delivery), the default root object
  (OPS-08), and the continuous deployment policy that pairs a primary with its staging copy.
  `Logging.Enabled=true` requires a bucket, so `en=true` with an empty `b` is an inconsistent
  read: re-run that distribution's call alone once; if it is still inconsistent, rate OPS-03
  UNKNOWN — "`Logging.Enabled=true` with no bucket returned". Never explain it away;
- `cloudfront.GetMonitoringSubscription` (`NoSuchMonitoringSubscription` = disabled). Its
  response carries no ID, so record the ID from the call you made, one call per result. This
  is the OPS-06 verdict.

**Staging pairing.** From `ListContinuousDeploymentPolicies` (Step 3), each policy lists its
`StagingDistributionDnsNames`; the staging distribution is the one whose `DomainName` matches,
and the primary is the one whose `cdp` equals the policy ID. Give each staging distribution its own
Inventory row marked "staging of `<primary>`", and the same mark wherever its ID appears. Never
recommend deleting a staging distribution as unused (COST-03) without naming its primary and
policy: an idle staging copy is often idle by design. A staging distribution with no matching
policy is listed as "staging, primary not identified".

## Fleet check queries — rate from these, never by reading rows

Run these as JMESPath filters on `cloudfront.ListDistributions` (`us-east-1`). They are
written without `&`, `<`, or `>` (conditions are chained with `|`), because some tool
interfaces HTML-escape those characters. Copy them exactly. If a filter still errors and the
error shows `&amp;`, `&lt;`, or `&gt;`, restore the character and retry once. Each returns the
affected distribution IDs, so counts and membership come from the API, not from scanning or
counting rows in your reasoning. Run them in parallel. If one errors, simplify it once (drop
the `CacheBehaviors` clause and run that part separately); do not hand-scan instead.

**Rated set.** Severity-bearing checks are rated on **enabled** distributions — a disabled
distribution serves no viewers, so most filters begin with `DistributionList.Items[?Enabled]`.
Disabled distributions are reported once, under COST-03. Enabled **staging** distributions stay
in the rated set: they are billed (a dedicated-IP certificate on a staging copy is charged like
any other), receive the traffic share the continuous deployment policy routes to them, and their
configuration can differ from the primary's. Mark every staging ID in a list as
"`<ID>` (staging of `<primary>`)" so readers do not count it as a separate workload. The exceptions, which run on every
distribution, are marked "(all distributions)". Every count's denominator is the rated set
unless the check says otherwise.

### Counts and sets

Counts:
```
{total:length(DistributionList.Items),enabled:length(DistributionList.Items[?Enabled]),disabled:length(DistributionList.Items[?!Enabled]),staging:length(DistributionList.Items[?Staging]),rated:length(DistributionList.Items[?Enabled])}
```

Rated set (enabled, staging included):
```
DistributionList.Items[?Enabled].Id
```

Deep-dive candidates (enabled, non-staging):
```
DistributionList.Items[?Enabled] | [?!Staging].Id
```

Disabled (COST-03, all distributions):
```
DistributionList.Items[?!Enabled].Id
```

Staging (all distributions; pair with the primary in Step 4):
```
DistributionList.Items[?Staging].{id:Id,dom:DomainName,en:Enabled}
```

### Security

SEC-01 no WAF:
```
DistributionList.Items[?Enabled] | [?WebACLId==''].Id
```

SEC-12 allow-all (default behavior):
```
DistributionList.Items[?Enabled] | [?DefaultCacheBehavior.ViewerProtocolPolicy=='allow-all'].Id
```

SEC-12 allow-all (other behaviors):
```
DistributionList.Items[?Enabled] | [?length(CacheBehaviors.Items[?ViewerProtocolPolicy=='allow-all'] || `[]`) != `0`].Id
```

SEC-10 weak TLS, custom certificate:
```
DistributionList.Items[?Enabled] | [?ViewerCertificate.CloudFrontDefaultCertificate!=`true`] | [?contains(['SSLv3','TLSv1','TLSv1_2016','TLSv1.1_2016'], ViewerCertificate.MinimumProtocolVersion)].Id
```

SEC-11 TLS 2018/2019, custom certificate:
```
DistributionList.Items[?Enabled] | [?ViewerCertificate.CloudFrontDefaultCertificate!=`true`] | [?contains(['TLSv1.2_2018','TLSv1.2_2019'], ViewerCertificate.MinimumProtocolVersion)].Id
```

SEC-13 alias on the default certificate:
```
DistributionList.Items[?Enabled] | [?Aliases.Quantity != `0`] | [?ViewerCertificate.CloudFrontDefaultCertificate==`true`].Id
```

SEC-17 IAM certificate:
```
DistributionList.Items[?Enabled] | [?ViewerCertificate.IAMCertificateId!=null].Id
```

Certificates in use (SEC-14/15/16, all distributions — SEC-14 rates disabled ones LOW):
```
DistributionList.Items[?ViewerCertificate.ACMCertificateArn!=null].{id:Id,arn:ViewerCertificate.ACMCertificateArn,en:Enabled,aliases:Aliases.Quantity}
```

SEC-08 legacy OAI:
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?S3OriginConfig.OriginAccessIdentity!=null] | [?S3OriginConfig.OriginAccessIdentity!='']) != `0`].Id
```

SEC-18 http-only custom origin:
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?CustomOriginConfig.OriginProtocolPolicy=='http-only'] | [?!contains(DomainName,'s3-website')] | [?VpcOriginConfig==null]) != `0`].Id
```

SEC-18 match-viewer origin with an allow-all behavior. JMESPath cannot join a behavior to its
origin, so this filter returns the pieces and you make the one join it needs: a distribution
is affected when an allow-all behavior's target (`t`) is a match-viewer origin ID (`mv`) **or**
an origin group (`g`) whose members include a match-viewer origin ID. List each affected
behavior (path pattern, target) in the finding; a distribution where no allow-all behavior
reaches a match-viewer origin is not affected.
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?CustomOriginConfig.OriginProtocolPolicy=='match-viewer']) != `0`] | [?DefaultCacheBehavior.ViewerProtocolPolicy=='allow-all' || length(CacheBehaviors.Items[?ViewerProtocolPolicy=='allow-all'] || `[]`) != `0`].{id:Id,mv:Origins.Items[?CustomOriginConfig.OriginProtocolPolicy=='match-viewer'].Id,g:OriginGroups.Items[].{id:Id,members:Members.Items[].OriginId},d:{t:DefaultCacheBehavior.TargetOriginId,vpp:DefaultCacheBehavior.ViewerProtocolPolicy},b:CacheBehaviors.Items[?ViewerProtocolPolicy=='allow-all'].{t:TargetOriginId,p:PathPattern}}
```

SEC-07 / SEC-19 S3 website origin:
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?contains(DomainName,'s3-website')]) != `0`].Id
```

SEC-20 SSLv3 to origin. `OriginSslProtocols` is required even on `http-only` origins, where it
is never used, so those origins are excluded (they are rated by SEC-18 / SEC-19):
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?CustomOriginConfig!=null] | [?CustomOriginConfig.OriginProtocolPolicy!='http-only'] | [?contains(CustomOriginConfig.OriginSslProtocols.Items || `[]`,'SSLv3')]) != `0`].Id
```

SEC-21 TLSv1 / TLSv1.1 to origin (same exclusion):
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?CustomOriginConfig!=null] | [?CustomOriginConfig.OriginProtocolPolicy!='http-only'] | [?contains(CustomOriginConfig.OriginSslProtocols.Items || `[]`,'TLSv1') || contains(CustomOriginConfig.OriginSslProtocols.Items || `[]`,'TLSv1.1')]) != `0`].Id
```

SEC-24 geo restriction none (INSPECT):
```
DistributionList.Items[?Enabled] | [?Restrictions.GeoRestriction.RestrictionType=='none'].Id
```

SEC-25 no response headers policy (default behavior):
```
DistributionList.Items[?Enabled] | [?DefaultCacheBehavior.ResponseHeadersPolicyId=='' || DefaultCacheBehavior.ResponseHeadersPolicyId==null].Id
```

SEC-26 edge functions (any behavior):
```
DistributionList.Items[?Enabled] | [?DefaultCacheBehavior.FunctionAssociations.Quantity != `0` || DefaultCacheBehavior.LambdaFunctionAssociations.Quantity != `0` || length(CacheBehaviors.Items[?FunctionAssociations.Quantity != `0` || LambdaFunctionAssociations.Quantity != `0`] || `[]`) != `0`].Id
```

S3 REST origins without OAC/OAI (the S3 origin evidence, all distributions — a public bucket is
exposed whether or not the distribution is enabled):
```
DistributionList.Items[].{id:Id,en:Enabled,b:Origins.Items[?S3OriginConfig!=null] | [?S3OriginConfig.OriginAccessIdentity=='' || S3OriginConfig.OriginAccessIdentity==null] | [?OriginAccessControlId=='' || OriginAccessControlId==null] | [].DomainName} | [?length(b) != `0`]
```

### Reliability

REL-02 / REL-03 origin groups:
```
DistributionList.Items[?Enabled] | [?OriginGroups.Quantity != `0`].{id:Id,codes:OriginGroups.Items[].FailoverCriteria.StatusCodes.Items}
```

REL-04 / REL-05 methods on origin-group behaviors:
```
DistributionList.Items[?Enabled] | [?OriginGroups.Quantity != `0`].{id:Id,groups:OriginGroups.Items[].Id,d:{t:DefaultCacheBehavior.TargetOriginId,m:DefaultCacheBehavior.AllowedMethods.Items,cm:DefaultCacheBehavior.AllowedMethods.CachedMethods.Items},b:CacheBehaviors.Items[].{p:PathPattern,t:TargetOriginId,m:AllowedMethods.Items,cm:AllowedMethods.CachedMethods.Items}}
```

REL-13 single connection attempt, no origin group:
```
DistributionList.Items[?Enabled] | [?OriginGroups.Quantity == `0`] | [?length(Origins.Items[?ConnectionAttempts == `1`]) != `0`].Id
```

REL-14 / REL-15 origin timeouts — custom **and** VPC origins (both carry read and keep-alive
timeouts; S3 REST origins have none):
```
DistributionList.Items[?Enabled] | [].{id:Id,c:Origins.Items[?CustomOriginConfig!=null].{o:Id,read:CustomOriginConfig.OriginReadTimeout,ka:CustomOriginConfig.OriginKeepaliveTimeout},v:Origins.Items[?VpcOriginConfig!=null].{o:Id,read:VpcOriginConfig.OriginReadTimeout,ka:VpcOriginConfig.OriginKeepaliveTimeout}} | [?length(c) != `0` || length(v) != `0`]
```

REL-15 origins on a default timeout (read 30 s or keep-alive 5 s; a VPC origin that omits the
field is on the default) — the INSPECT list:
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?CustomOriginConfig.OriginReadTimeout == `30` || CustomOriginConfig.OriginKeepaliveTimeout == `5`]) != `0` || length(Origins.Items[?VpcOriginConfig!=null] | [?VpcOriginConfig.OriginReadTimeout == `30` || VpcOriginConfig.OriginReadTimeout == null || VpcOriginConfig.OriginKeepaliveTimeout == `5` || VpcOriginConfig.OriginKeepaliveTimeout == null]) != `0`].Id
```

REL-16 not Deployed (all distributions):
```
DistributionList.Items[?Status!='Deployed'].{id:Id,status:Status,modified:LastModifiedTime}
```

### Performance

PERF-05 compression off on a behavior:
```
DistributionList.Items[?Enabled] | [?DefaultCacheBehavior.Compress==`false` || length(CacheBehaviors.Items[?Compress==`false`] || `[]`) != `0`].{id:Id,default:DefaultCacheBehavior.Compress,paths:CacheBehaviors.Items[?Compress==`false`].PathPattern}
```

PERF-05 compression on, but the cache policy disables it. CloudFront compresses only when the
behavior has `Compress=true` **and** its cache policy enables Gzip or Brotli. From the cache
policy reads (Step 3), take the IDs of policies with `gz` and `br` both false, substitute them
for `<NO_COMPRESS_IDS>` (quoted, comma-separated), and run:
```
DistributionList.Items[?Enabled] | [?length([DefaultCacheBehavior][?Compress==`true`] | [?contains([<NO_COMPRESS_IDS>], CachePolicyId)]) != `0` || length(CacheBehaviors.Items[?Compress==`true`] | [?contains([<NO_COMPRESS_IDS>], CachePolicyId)] || `[]`) != `0`].{id:Id,d:DefaultCacheBehavior.CachePolicyId,paths:CacheBehaviors.Items[?Compress==`true`] | [?contains([<NO_COMPRESS_IDS>], CachePolicyId)].PathPattern}
```
If no policy qualifies, skip this filter: it has no findings. Leave policies with `MaxTTL` 0
(for example the managed CachingDisabled) **out** of `<NO_COMPRESS_IDS>`: those behaviors are
uncached by design, and the only way to get compression there is to cache, which is not a
recommendation this review can make. They are rated PERF-03 (below) instead.

PERF-03 uncached by design — every behavior is uncached. Substitute `<NO_CACHE_IDS>` with the
IDs of cache policies (custom and managed) whose `max` is 0, quoted and comma-separated (use
`''` if there are none). Legacy behaviors with no cache policy count by their own `MaxTTL`.
These distributions are excluded from PERF-01, PERF-04, COST-02, and the compression variant
of PERF-05:
```
DistributionList.Items[?Enabled] | [?contains([<NO_CACHE_IDS>], DefaultCacheBehavior.CachePolicyId) || DefaultCacheBehavior.MaxTTL == `0`] | [?length(CacheBehaviors.Items[?!contains([<NO_CACHE_IDS>], CachePolicyId)] | [?MaxTTL != `0`] || `[]`) == `0`].Id
```

PERF-10 legacy cache settings (default behavior with no cache policy, `MaxTTL` > 0, and all
cookies or all query strings forwarded — `QueryString=true` with no `QueryStringCacheKeys`
forwards and caches on every query string):
```
DistributionList.Items[?Enabled] | [?DefaultCacheBehavior.CachePolicyId=='' || DefaultCacheBehavior.CachePolicyId==null] | [?DefaultCacheBehavior.MaxTTL != `0`] | [?DefaultCacheBehavior.ForwardedValues.Cookies.Forward=='all' || length([DefaultCacheBehavior.ForwardedValues][?QueryString==`true`] | [?QueryStringCacheKeys.Quantity==`0` || QueryStringCacheKeys==null]) != `0`].{id:Id,ck:DefaultCacheBehavior.ForwardedValues.Cookies.Forward,qs:DefaultCacheBehavior.ForwardedValues.QueryString}
```

PERF-06 HTTP/1.1 only:
```
DistributionList.Items[?Enabled] | [?contains(['http1.1','HTTP1_1'], HttpVersion)].Id
```

PERF-07 no HTTP/3:
```
DistributionList.Items[?Enabled] | [?contains(['http2','HTTP2'], HttpVersion)].Id
```

PERF-08 Origin Shield off on every origin — intersect with the top-quartile set (below); only
those IDs are findings:
```
DistributionList.Items[?Enabled] | [?length(Origins.Items[?OriginShield.Enabled==`true`]) == `0`].Id
```

### Cost and operations

COST-01 PriceClass_All (INSPECT):
```
DistributionList.Items[?Enabled] | [?PriceClass=='PriceClass_All'].Id
```

COST-04 dedicated-IP SSL (`vip`, or legacy `static-ip`):
```
DistributionList.Items[?Enabled] | [?ViewerCertificate.CloudFrontDefaultCertificate!=`true`] | [?contains(['vip','static-ip'], ViewerCertificate.SSLSupportMethod)].Id
```

OPS-10 VPC origins referenced (all distributions):
```
DistributionList.Items[].Origins.Items[].VpcOriginConfig.VpcOriginId
```

### Top-quartile set (PERF-08, OPS-06)

From the `req` search, take the rated-set distributions with datapoints, sort by 7-day
`Requests` sum descending (ties by ID), and keep the first `ceil(n/4)`, where `n` is the number
with datapoints. Then drop any with fewer than 10,000 7-day `Requests`: a quartile of a test
fleet is not a high-traffic set. List the set and the cutoff in the report. If the set is empty,
PERF-08 has no findings and OPS-06 stays LOW — say so.

Enum values may come back in either API casing (`http2` or `HTTP2`); the filters above
accept both where it matters. If a filter on an enum returns nothing, check the casing once
with a projection before concluding "no findings".

**Filter results are authoritative.** Do not recount or re-derive a filter's result by
reading rows: counting by reading is slower and error-prone. In the report, copy a
filter-backed list exactly as the filter returned it — never "approximate", never from
memory; if you no longer have the result, re-run the filter.

Checks with no filter here are rated from the configuration projections and account-level
reads, never by re-reading rows per distribution: SEC-09 from the OAC list, SEC-22/23 and
REL-01 apply to every distribution in the rated set (INSPECT or INFO until the user confirms),
PERF-10 from the cache policies, OPS-07 from real-time log configs, OPS-08 from the
per-distribution reads, REL-17 from the `e4` and `req` searches, OPS-11 from the continuous
deployment policies and the Step 4 `cdp` values. Use the same filter result wherever the count appears (Scope,
Executive Summary, pillar tables), so the numbers agree.
## Scope filter — apply to every result

When the scope is narrower than the account (named IDs, a tag, a pattern, or the 50-distribution
cap), every filter still runs on `ListDistributions`; intersect its result with the in-scope IDs
before rating. Substitute `<SCOPE_IDS>` (quoted, comma-separated) and append:
- to a filter that returns IDs: `` | [?contains([<SCOPE_IDS>], @)] ``
- to a filter that returns objects with `id`: `` | [?contains([<SCOPE_IDS>], id)] ``

Account-level checks (OPS-10, OPS-11, certificates no in-scope distribution uses) are reported
only when they touch an in-scope distribution or the account as a whole; say which.

## Scope-cap ranking (more than 50 selected) — deterministic

Run after Steps 2–3 (it needs the inventory query and the `req` metric search), before any
Step 4 read:
1. Candidates: the selected distributions that are **enabled** (disabled ones are listed under
   "Not reviewed" with "disabled", plus COST-03 from the Disabled filter on the account).
2. Order by: (a) a CRITICAL signal from Step 3 evidence — SEC-14 on a distribution with
   aliases, SEC-02 or SEC-03 from the S3 evidence — first; (b) the **total HIGH count**
   descending: `high_config` (inventory query) **plus** one for each evidence-based HIGH the
   account-level reads already show for that distribution — SEC-15 (certificate expiring with
   renewal at risk), SEC-04 and SEC-05 (S3 evidence), REL-08 (missing bucket), REL-09 and
   REL-11 (VPC origin health); (c) has at least one alias (a custom domain usually means a
   customer-facing workload); (d) 7-day `Requests` descending, no datapoints last;
   (e) distribution ID ascending.
3. Take the first 50. "Next 50" = positions 51–100 of the same order.
State the rule and the cut-off position in the Scope line. Do not substitute judgment for this
order.

## Inventory and ranking query — one call, no hand tally

One `ListDistributions` call with this filter returns every row of the Distribution Inventory
plus `high_config`, the count of configuration HIGH conditions (SEC-01, SEC-12, SEC-10) per
distribution. Use it for the Inventory and the ranking; never tally severities per
distribution in your reasoning. Add by hand the CRITICAL and HIGH findings that need other evidence, as listed under
"Deep-dive candidates by tier" below — for example SEC-04 (rows with `s3_no_access` whose bucket has Block Public Access on) and SEC-15 (from
ACM) — which affect a handful of distributions.

```
DistributionList.Items[].{id:Id,en:Enabled,stg:Staging,aliases:Aliases.Items,waf:WebACLId!='',defcert:ViewerCertificate.CloudFrontDefaultCertificate,min:ViewerCertificate.MinimumProtocolVersion,vpp:DefaultCacheBehavior.ViewerProtocolPolicy,http:HttpVersion,norig:length(Origins.Items),s3_no_access:length(Origins.Items[?S3OriginConfig!=null] | [?S3OriginConfig.OriginAccessIdentity=='' || S3OriginConfig.OriginAccessIdentity==null] | [?OriginAccessControlId=='' || OriginAccessControlId==null]) != `0`,high_config:length([length([Enabled, WebACLId==''][?@]) == `2`, DefaultCacheBehavior.ViewerProtocolPolicy=='allow-all' || length(CacheBehaviors.Items[?ViewerProtocolPolicy=='allow-all'] || `[]`) != `0`, length([ViewerCertificate.CloudFrontDefaultCertificate!=`true`, contains(['SSLv3','TLSv1','TLSv1_2016','TLSv1.1_2016'], ViewerCertificate.MinimumProtocolVersion)][?@]) == `2`][?@])}
```

**Deep-dive candidates by tier, without tallying.** Append
`` | [?en] | [?!stg] | [?high_config == `3`].id `` (then `` `2` ``, `` `1` ``, `` `0` ``) to the query above to
get enabled, non-staging IDs at each tier. `high_config` counts only the configuration HIGH
checks (SEC-01, SEC-12, SEC-10). Before filling slots, move a distribution to the top if it
has any CRITICAL finding (SEC-02, SEC-03, SEC-14 with aliases, REL-06 above 5%), and up one
tier for each evidence-based HIGH (SEC-04, SEC-05, SEC-15, REL-06, REL-08, REL-09, REL-11).
Then fill the deep-dive slots (`SKILL.md` Step 5) from the highest tier down, breaking ties with steps 3–5 of the
`SKILL.md` Step 5 rule. Do not re-walk distributions in your reasoning to recount tiers.
The result depends only on account-level data, so it is reproducible run to run.
