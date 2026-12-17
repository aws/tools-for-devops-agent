# CloudFront Review — Customer-Facing Check Guide

Loaded at Step 7 by `SKILL.md`, before rendering the report. For every check ID it gives the
**issue name** the report shows (a plain statement of what is wrong), **why it matters** (one
line for the reader), and the **Learn more** page. The catalog decides *whether* and *how
severe*; this file decides *how the finding reads*.

Rules:
- In the report, lead every row with the issue name from this file. Put the check ID only in
  the last column (`Ref`), never as the row's title.
- Use the "Why it matters" text as written, or shorten it; do not add claims it does not make.
- Use only the links in this file. Do not construct or guess documentation URLs.
- For a check with "—" under Learn more, omit the link.

Link keys (all verified pages):

| Key | URL |
|---|---|
| WAF | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-awswaf.html |
| S3ACCESS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html |
| BPA | https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html |
| ORIGINS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistS3AndCustomOrigins.html |
| ORIGINSET | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DownloadDistValuesOrigin.html |
| VIEWERTLS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/secure-connections-supported-viewer-protocols-ciphers.html |
| VIEWERHTTPS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https-viewers-to-cloudfront.html |
| ORIGINHTTPS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-https-cloudfront-to-custom-origin.html |
| CERTREQ | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html |
| CNAME | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-procedures.html |
| SNI | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-https-dedicated-ip-or-sni.html |
| ACMRENEW | https://docs.aws.amazon.com/acm/latest/userguide/managed-renewal.html |
| ACMTROUBLE | https://docs.aws.amazon.com/acm/latest/userguide/troubleshooting-renewal.html |
| FLE | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/field-level-encryption.html |
| PRIVATE | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PrivateContent.html |
| GEO | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/georestrictions.html |
| HEADERS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-response-headers-policies.html |
| EDGE | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/edge-functions.html |
| FAILOVER | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html |
| ERRORS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/troubleshooting-response-errors.html |
| STATUSCODES | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/HTTPStatusCodes.html |
| VPCORIGIN | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html |
| SETTINGS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/distribution-web-values-specify.html |
| CACHEKEY | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/controlling-the-cache-key.html |
| HITRATIO | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cache-hit-ratio.html |
| COMPRESS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/ServingCompressedFiles.html |
| SHIELD | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/origin-shield.html |
| PRICING | https://aws.amazon.com/cloudfront/pricing/ |
| FLATRATE | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html |
| TAGS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/tagging.html |
| ALARMS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/monitoring-using-cloudwatch.html |
| METRICS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/viewing-cloudfront-metrics.html |
| LOGGING | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html |
| RTLOGS | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/real-time-logs.html |
| ROOTOBJ | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/DefaultRootObject.html |
| CD | https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/continuous-deployment.html |

## Security

| Ref | Issue name | Why it matters | Learn more |
|---|---|---|---|
| SEC-01 | No AWS WAF protection | Without a web ACL, nothing at the edge filters common web exploits, bots, or request floods. | WAF |
| SEC-02 | S3 bucket behind the distribution is publicly readable | Anyone can fetch the content straight from S3, bypassing CloudFront and its controls. | S3ACCESS, BPA |
| SEC-03 | S3 bucket ACL grants public access | A public bucket ACL can let anyone list, read, or change objects outside CloudFront. | S3ACCESS, BPA |
| SEC-04 | CloudFront cannot read its S3 origin | The bucket is private but the origin has no origin access control, so viewers likely get 403 errors. | S3ACCESS |
| SEC-05 | S3 origin has no origin access control and may rely on public object ACLs | Objects may be public through object ACLs, or requests may fail with 403. | S3ACCESS, BPA |
| SEC-06 | S3 origin access could not be verified | The permissions to check the bucket were not available, so public exposure is unknown. | S3ACCESS |
| SEC-07 | Origin is an S3 website endpoint | Website endpoints must be public and cannot use origin access control; this is by design. | ORIGINS |
| SEC-08 | S3 origin uses the legacy origin access identity (OAI) | OAI is the legacy method; origin access control (OAC) supports more features, such as SSE-KMS and all Regions. | S3ACCESS |
| SEC-09 | Origin access control does not sign requests | With signing off, CloudFront does not authenticate to the origin, so the bucket must allow access some other way. | S3ACCESS |
| SEC-10 | Viewers can connect with outdated TLS (1.1 or earlier) | Old TLS versions have known weaknesses and fail many compliance baselines. | VIEWERTLS |
| SEC-11 | Viewer TLS policy is older than TLSv1.2_2021 | Newer policies remove weaker ciphers; upgrading is low-risk for most clients. | VIEWERTLS |
| SEC-12 | Plain HTTP allowed for viewers | Traffic over HTTP can be read or altered in transit; redirect it to HTTPS. | VIEWERHTTPS |
| SEC-13 | Custom domain served with the default CloudFront certificate | Viewers on the custom domain get certificate errors. | CNAME |
| SEC-14 | Expired certificate attached | Viewers on any alias get TLS errors; with no alias, the certificate is only clean-up. | CERTREQ |
| SEC-15 | Certificate expires soon and renewal is at risk | When it expires, HTTPS on the custom domain stops working. | ACMTROUBLE |
| SEC-16 | Certificate expires soon (automatic renewal expected) | ACM renews eligible certificates automatically; note the date. | ACMRENEW |
| SEC-17 | Certificate stored in IAM instead of ACM | This review cannot read its expiry, and IAM certificates do not renew automatically. | CERTREQ |
| SEC-18 | CloudFront connects to the origin over plain HTTP | Traffic between CloudFront and the origin crosses the internet unencrypted. | ORIGINHTTPS |
| SEC-19 | Origin uses HTTP by design (S3 website or VPC origin) | S3 website endpoints only support HTTP, and VPC origin traffic stays on the AWS network. | ORIGINS |
| SEC-20 | Origin connection allows SSLv3 | SSLv3 is broken; remove it from the origin's allowed protocols. | ORIGINHTTPS |
| SEC-21 | Origin connection allows TLS 1.0 or 1.1 | Prefer TLS 1.2 to the origin unless the origin cannot support it. | ORIGINHTTPS |
| SEC-22 | Field-level encryption may be needed for sensitive form data | If forms carry PII or card data, field-level encryption protects it end to end. | FLE |
| SEC-23 | Private content not protected by signed URLs or cookies | If content should be restricted, anyone with the URL can fetch it. | PRIVATE |
| SEC-24 | No geographic restrictions | If content has regional or regulatory limits, it is currently served everywhere. | GEO |
| SEC-25 | No security headers added to responses | Headers such as HSTS and X-Content-Type-Options harden browsers against common attacks. | HEADERS |
| SEC-26 | Edge functions change requests or responses | Code at the edge can change security behavior; this review does not read the code. | EDGE |

## Reliability

| Ref | Issue name | Why it matters | Learn more |
|---|---|---|---|
| REL-01 | No origin failover | If the single origin fails, the distribution has nowhere else to fetch content. | FAILOVER |
| REL-02 | Origin failover does not trigger on server errors | Failover only on 403/404 misses the outages that return 500, 502, 503, or 504. | FAILOVER |
| REL-03 | Origin failover configured — behavior unverified | Configuration cannot prove failover works or that the secondary has the same content. | FAILOVER |
| REL-04 | Write requests cannot fail over | POST, PUT, PATCH, and DELETE requests never fail over to the secondary origin. | FAILOVER |
| REL-05 | OPTIONS requests cannot fail over | OPTIONS is allowed but not cached, so it does not fail over. | FAILOVER |
| REL-06 | High server error rate (5xx) | Viewers are receiving server errors from the origin or CloudFront. | ERRORS |
| REL-07 | Origin errors rising over the week | A rising 502/503/504 trend often precedes an outage. | ERRORS |
| REL-08 | Origin S3 bucket does not exist | Requests to that origin fail, and another account could register the bucket name. | ORIGINS |
| REL-09 | VPC origin load balancer is unhealthy | Requests routed to the VPC origin fail or degrade. | VPCORIGIN |
| REL-10 | VPC origin load balancer is in a single Availability Zone | An Availability Zone outage takes the origin down. | VPCORIGIN |
| REL-11 | VPC origin instance is unhealthy | Requests routed to the instance fail. | VPCORIGIN |
| REL-12 | VPC origin health could not be checked | The backing resource could not be described, so its health is unknown. | VPCORIGIN |
| REL-13 | Only one connection attempt to the origin | One failed connection becomes a viewer error, with no retry and no failover. | ORIGINSET |
| REL-14 | Origin responses are close to the read timeout | Slow responses near the timeout turn into 504 errors under load. | ORIGINSET |
| REL-15 | Origin timeouts are still at defaults | The defaults (30 s read, 5 s keep-alive) may not fit the application; confirm them. | ORIGINSET |
| REL-16 | Distribution stuck deploying | A distribution that stays `InProgress` may not be serving its latest configuration. | SETTINGS |
| REL-17 | High client error rate (4xx) | Many requests fail with 4xx, often from access problems (403) or missing objects (404). | STATUSCODES |

## Performance

| Ref | Issue name | Why it matters | Learn more |
|---|---|---|---|
| PERF-01 | Low cache hit ratio | More requests go to the origin, raising latency, origin load, and cost. | HITRATIO |
| PERF-02 | Low cache hit ratio (from logs) | Same as above, estimated from access logs. | HITRATIO |
| PERF-03 | Caching turned off by design | Every request goes to the origin; expected for APIs and dynamic content. | CACHEKEY |
| PERF-04 | Cache hit ratio could not be measured | Additional metrics are off and no queryable logs exist. | METRICS |
| PERF-05 | Responses are not compressed | Uncompressed text, JSON, HTML, CSS, and JavaScript take longer to download and cost more to transfer. | COMPRESS |
| PERF-06 | HTTP/2 and HTTP/3 not enabled | HTTP/1.1 only is slower for modern browsers. | SETTINGS |
| PERF-07 | HTTP/3 not enabled | HTTP/3 improves performance on lossy and mobile networks. | SETTINGS |
| PERF-08 | Origin Shield off on a high-traffic distribution | Origin Shield adds a caching layer that reduces load on the origin. | SHIELD |
| PERF-09 | Slow origin responses | High origin latency slows every cache miss. | METRICS |
| PERF-10 | Cache key includes all cookies or query strings | Every variation becomes a separate cache entry, which lowers the hit ratio. | CACHEKEY |

## Cost

| Ref | Issue name | Why it matters | Learn more |
|---|---|---|---|
| COST-01 | Serving from all edge locations | If viewers are regional, a cheaper price class may give the same experience. | PRICING |
| COST-02 | Low cache hit ratio is raising cost | Cache misses add origin fetch and data transfer charges. | HITRATIO |
| COST-03 | Distribution disabled or unused | Unused distributions add clutter and can carry fixed charges such as dedicated-IP certificates. | SETTINGS |
| COST-04 | Dedicated-IP SSL is billed monthly | Dedicated-IP custom SSL has a fixed monthly charge; SNI is free and supported by modern clients. | SNI, PRICING |
| COST-05 | Paying for additional metrics on an idle distribution | Additional metrics are billed even when there is little traffic. | METRICS |
| COST-06 | Missing cost-allocation tags | Without tags, CloudFront cost cannot be attributed to teams or applications. | TAGS |
| COST-07 | Flat-rate plan may not fit usage | Usage far above or below the plan allowance means a better plan may exist. | FLATRATE |

## Operations

| Ref | Issue name | Why it matters | Learn more |
|---|---|---|---|
| OPS-01 | No alarms on error rates | Errors can go unnoticed until users report them. | ALARMS |
| OPS-02 | No alarms on cache hit ratio or origin latency | Cache and latency regressions can go unnoticed. | ALARMS |
| OPS-03 | Access logging is off | Without logs you cannot investigate errors, abuse, or traffic patterns after the fact. | LOGGING |
| OPS-04 | Logging status could not be checked | The logging delivery APIs were not readable. | LOGGING |
| OPS-05 | Log-based checks not available | Logs are not in a form this review can query. | LOGGING |
| OPS-06 | Additional metrics are off | Cache hit ratio, origin latency, and per-code error rates are not available. | METRICS |
| OPS-07 | No real-time logs | Only needed for distributions that require visibility within seconds. | RTLOGS |
| OPS-08 | Website has no default root object | Requests for the site root (`/`) do not return the home page. | ROOTOBJ |
| OPS-09 | Missing operational tags | Owner, environment, and runbook tags speed up incident response. | TAGS |
| OPS-10 | Unused VPC origin | A VPC origin no distribution uses is clutter and can confuse ownership. | VPCORIGIN |
| OPS-11 | Staging distribution not linked to any primary | Its continuous deployment policy is not attached to a primary, so it receives no traffic and cannot be promoted. | CD |
