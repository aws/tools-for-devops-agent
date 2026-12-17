# Changelog

## [1.0.0] - 2026-12-11

### Added

- Initial release. Read-only Amazon CloudFront operational review across Security, Reliability,
  Performance Efficiency, Operational Excellence, and Cost Optimization, with a severity for
  every finding and an UNKNOWN verdict (with the reason) for checks the API cannot prove.
- One shareable report: a distribution report for a single distribution, or an account report
  for two or more (`assets/report-template.md`, `assets/compact-account-report-template.md`,
  and `assets/account-report-template.md` for the full report on request).
  Customer-facing wording: plain issue names, a "why it matters" line and a docs link for every
  check (`references/check-guide.md`), check IDs only in a `Ref` column, a "Start here" top
  three, and sections named Issues to fix, Needs your confirmation, Could not check, and Passed.
- Account scale: no scoping question for 25 or fewer distributions; above 25, a scoping
  question (IDs, tag, alias or `Comment` pattern, or all). At most 50 distributions per review:
  above 50, "the 50 highest-risk" by a fixed ranking (CRITICAL and HIGH findings, including
  evidence-based ones such as an expiring certificate, an S3 origin CloudFront cannot read, a
  missing bucket or an unhealthy VPC origin; distributions with a custom domain first), the
  rest listed under "Not reviewed", and "next 50" to continue. An alert line reports CRITICAL or
  certificate-expiry conditions on distributions outside the reviewed set.
- Fleet checks from fixed queries (`references/fleet-queries.md`) on enabled distributions;
  disabled distributions are listed once (COST-03); enabled staging copies are rated and paired
  with their primary through `ListContinuousDeploymentPolicies`.
- Origin evidence: S3 origin exposure without OAC/OAI, missing buckets, and VPC origin backing
  health (load balancers, target groups, instances).
- Checks include viewer and origin TLS, plaintext HTTP, OAC versus legacy OAI, AWS WAF
  association, certificate expiry and renewal, origin failover and timeouts, cache-key and
  compression configuration, cache hit rate, 4xx and 5xx error rates (with low-volume caps),
  logging (legacy and standard logging v2), alarm coverage, orphaned VPC origins and continuous
  deployment policies, price class, dedicated IP, and flat-rate pricing plans.
- Computed health status (❌ only with a CRITICAL finding; ⚠️ for HIGH or MEDIUM), and a
  validation pass that places every check in exactly one report section per distribution.
- API quirks and fallbacks documented in `references/api-quirks.md`; severities in
  `references/findings-severity-catalog.md`; metric thresholds in
  `references/metrics-thresholds.md`.
