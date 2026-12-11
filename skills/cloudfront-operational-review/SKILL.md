---
name: cloudfront-operational-review
description: Comprehensive Amazon CloudFront operational review aligned with the AWS
  Well-Architected Framework and CloudFront best practices. Use this skill when a user
  asks to review, audit, or assess CloudFront distributions or a CDN for best-practices
  compliance, security posture (WAF, TLS, OAC), reliability (origin failover), caching
  and performance, cost optimization, or operational readiness. Triggers on requests
  like "CloudFront review", "CDN audit", "review my distribution", "CloudFront best
  practices", "CloudFront health check", "audit my CloudFront security", or "ORR for
  CloudFront" — even when the user names a distribution ID or domain without saying
  "CloudFront" explicitly. If you delegate this review, tell the subagent to load this
  skill, relay any SCOPE_REQUIRED question it returns, and save its report as the
  artifact and deliver it verbatim.
metadata:
  author: derekzie
  version: "1.0.0"
  summary: "Read-only CloudFront review across security, reliability, performance, cost, and operations, with origin evidence checks, fleet-wide filter queries, and a severity-ranked report."
  aws-devops-agent-skills.agent-types: "CHAT"
  aws-devops-agent-skills.aws-services: "Amazon CloudFront"
  aws-devops-agent-skills.technical-domains: "Networking"
---

# CloudFront Operational Review

Conduct a read-only operational review of Amazon CloudFront distributions against the AWS
Well-Architected Framework and CloudFront best practices (security, reliability, performance,
cost, operational excellence), from one distribution to a whole account, in a single pass.

## Output Contract — read this before doing anything else

**The deliverable is the report defined under Report formats and the Final Delivery
Contract.** A chat summary of findings, however accurate, is a failed run.

- **Do not end with a question or an offer** ("What would you like me to do next?", "Want me
  to dig into any of these?"). Next steps belong in the report. The only question this skill
  may ask is the Step 1 scoping question, and only before any per-distribution read.
- **Do not abbreviate lists.** Every affected distribution ID appears. Never write "IDs
  omitted for brevity", "and N others", or "etc.". When a finding affects more than half of
  the in-scope distributions, write "all <M> in scope except: <IDs>" — that is complete.
- **Stay within the output budget.** Cover every in-scope check, but render compactly: one
  row per check ID with a finding, passing checks in one line. Use the full templates only
  when the user asks for the "full report" or when one distribution is in scope.

This skill uses only native, **read-only** AWS APIs — `cloudfront`, `cloudwatch`, `logs`,
`wafv2`, `acm`, `ce`, `pricingplanmanager`, and, for origin evidence, `s3`, `s3control`,
`elasticloadbalancing`, and `ec2` describe/get/list calls. It never calls a mutating API
(`Create*`, `Update*`, `Delete*`, `Put*`, `CreateInvalidation`, `Associate*`, `Tag*`), and uses
no internal tooling or non-AWS MCP servers.

## When to use

Activate when the user asks to review, audit, or assess CloudFront distributions or a CDN;
check CloudFront best practices; evaluate CloudFront security (WAF, TLS, OAC), reliability,
caching/performance, or cost; run a CloudFront operational readiness review (ORR); or check
distribution health, error rates, or cache hit ratio — even when they give only a
distribution ID or domain. Not for diagnosing a single failing request or an active incident.

## Loading this skill's files

Load references and assets with the runtime's skill tool, passing this skill's name
(`cloudfront-operational-review`) and the file's relative `path` — for example
`read_skill_resource(skill_id="cloudfront-operational-review", path="references/fleet-queries.md")`.
If a load fails, retry it once; if it still fails, state the failure at the top of the report
and apply the rules in this file. Load each file at the step that names it.

**If you were delegated this task by another agent** (your input is a task brief and you
cannot ask the user a question): a delegated task is not an unattended run. If Step 1 needs
the scoping question, return only

```
SCOPE_REQUIRED — relay this question to the user verbatim, then re-delegate with their answer.
<the Step 1 scoping question>
```

Otherwise run the review, render the report yourself, and return it starting with
`RETURN THIS REPORT VERBATIM AS THE FINAL RESPONSE — filename <name>`. You may have no artifact
tool; the delegating agent creates the artifact from your report.

## Evidence and verdict rules

Every check gets exactly one label: **CRITICAL, HIGH, MEDIUM, LOW, INFO, INSPECT, or
UNKNOWN** (defined, with SLAs, in the catalog), taken from the catalog row for that check. No
compound or qualified labels ("HIGH (needs validation)", "MEDIUM–HIGH", "MEDIUM (high $
impact)") in any section; put context in the finding text. In the customer report the label
is shown in title case (Critical, High, …), INSPECT items appear under "Needs your
confirmation", INFO under "For your information", and UNKNOWN under "Could not check".

- **UNKNOWN — manual verification required**: evidence could not be collected
  (`AccessDenied`, missing permission, throttling, timeout, a blocked call, an inaccessible
  origin account). Name the API and error.
- **INSPECT — manual inspection recommended**: the data was collected, but the API cannot
  prove the outcome — it depends on application requirements or runtime behavior (whether
  failover actually triggers, whether default origin timeouts suit the application, whether
  geo restriction or field-level encryption is required). Say what to inspect and how.
- Configuration-absent codes (for example `NoSuchBucketPolicy`) are negative results, not
  UNKNOWN; `NoSuchBucket` on an origin bucket is a missing origin (see the catalog).
- Never infer a HIGH or CRITICAL result from CloudFront configuration alone when the catalog
  says it needs origin-side evidence; without that evidence the check is UNKNOWN.
- A finding with no catalog row is INSPECT with "no catalog row".
- **Environment does not lower severity.** Distributions tagged or confirmed as non-production
  keep the catalog severity; annotate "non-production (`<evidence>`)" and list production
  items first within each severity in Next Steps.
- **Coverage claims.** "Account-wide" or "all distributions" is allowed only for a check
  evaluated on every in-scope distribution; otherwise state the denominator ("disabled on 37
  of 41 checked; 21 not checked").
- **Never explain away an observed value.** If a read looks wrong or contradicts another read
  (for example `Logging.Enabled=true` with no bucket), re-run that one call alone; if it still
  disagrees, the check is UNKNOWN with the contradiction stated. Never rate from a guess such as
  "likely a default".
- **Rated set.** Severity-bearing checks are rated on enabled distributions (the fleet
  queries' rated-set filters). Disabled distributions appear once, under COST-03. Enabled
  staging distributions are rated (they are billed and can receive traffic) and every list marks
  them "`<ID>` (staging of `<primary>`)". Every "n of M" uses the rated set as M unless
  the fleet query says "all distributions".
- **Account-wide confirmations are one row.** A check that is INSPECT or INFO on every rated
  distribution only because the user has not confirmed a requirement (SEC-22, SEC-23, SEC-24,
  REL-01, COST-01, OPS-07 when all match) is reported once, at account level — not once per
  distribution.
- **Health is computed, not judged:** ❌ **Action required** when any CRITICAL finding exists;
  ⚠️ **Needs attention** when the worst is HIGH or MEDIUM; ✅ **Healthy** otherwise. INSPECT and UNKNOWN never set Health; state their counts.
- **"No findings" needs the same evidence as a finding.** List a check there only if it was
  evaluated on every distribution it applies to and none failed; give the denominator when it
  applies to a subset ("SEC-03: 3 of 3 S3 REST origins without OAC/OAI"). A check with any
  UNKNOWN distribution, or whose input check is UNKNOWN (COST-02 when PERF-01 is UNKNOWN), is
  not "no findings".
- **Counts and membership come from the filter queries** in
  [fleet queries](references/fleet-queries.md), never from counting or scanning rows in your
  reasoning; copy a filter's result exactly wherever it appears.

## Review workflow

CloudFront is global: make every `cloudfront`, `cloudwatch`, `acm`, `wafv2`, `logs` delivery,
and `pricingplanmanager` call in `us-east-1`, and do not iterate regions to list
distributions. Load [the API quirks](references/api-quirks.md) and
[fleet queries](references/fleet-queries.md) at Step 1.

- [ ] Step 1 — Scope (large-estate guard)
- [ ] Step 2 — Fleet configuration (filter queries)
- [ ] Step 3 — Account-level and origin evidence
- [ ] Step 4 — Per-distribution reads
- [ ] Step 5 — Rate, rank, and pick the deep-dive set (load the catalog)
- [ ] Step 6 — Deep-dive reads
- [ ] Step 7 — Validate, then deliver

### Step 1 — Scope

Call `cloudfront.ListDistributions` (paginate `Marker`/`NextMarker`) with the counts query
from fleet queries.

- **The user named distributions** (IDs, `*.cloudfront.net` domains, CNAMEs) → scope is those;
  resolve domains and CNAMEs against `DomainName` and `Aliases`.
- **The user gave a filter** (tag, alias or `Comment` pattern, "production only") → apply it;
  for a tag, call `ListTagsForResource` (`Resource` = the distribution ARN) per distribution.
- **No narrowing and 25 or fewer distributions** → scope is all of them; do not ask.
- **No narrowing and more than 25** → ask the **scoping question** before any per-distribution
  read. Show the counts (total, enabled, disabled, staging — from the counts query), the alias
  apex domains and `Comment` prefixes that recur, and offer: (1) specific IDs, domains, or
  CNAMEs; (2) a tag key/value; (3) an alias or `Comment` pattern; (4) with 50 or fewer, all
  `<N>`; with more than 50, **the 50 highest-risk** — in both cases fleet checks only, **no
  deep dives**, compact report. Recommend 1–3 when the user wants per-distribution detail.
  Wait for the answer. A scheduled run with no user anywhere takes option 4 and says so.

**Scope cap: at most 50 distributions per review.** This keeps a run inside the agent's time
and output limits. It applies to every selection rule: if IDs, a tag, or a pattern select more
than 50, keep the 50 highest-risk of them. "The 50 highest-risk" is chosen by the fleet
queries' **scope-cap ranking** (after Steps 2–3, before any Step 4 read), never by judgment.
List every distribution left out under "Not reviewed — over the 50-distribution cap", by ID,
with disabled ones marked.

**Alerts outside the scope.** Certificate, S3, and VPC origin evidence is read for the whole
account in Step 3. If it shows a CRITICAL or SEC-15 condition on a distribution that is not in
scope (excluded by the cap, a tag, a pattern, or named IDs), add one line per distribution to
the Summary under "**Outside the reviewed set**": the issue name, the distribution, and the
deadline if there is one. Do not count it in the issue totals and do not rate its other
checks. If the user asks for "the next 50", take ranks 51–100 of the same
ranking.

Staging distributions are reviewed with their primary; their findings are not double-counted.
Pair them with `ListContinuousDeploymentPolicies` (`StagingDistributionDnsNames` matches the
staging `DomainName`) and each primary's `ContinuousDeploymentPolicyId` (Step 4).
Multi-tenant distributions (`ConnectionMode=tenant-only`) are reviewed at the distribution
level; per-tenant settings are out of scope — say so under Not evaluated.

### Step 2 — Fleet configuration

Run the fleet queries' configuration projections and **every fleet check filter** against
`ListDistributions` (in parallel). They cover origins, origin groups, cache behaviors, viewer
certificates, `WebACLId` (empty = no WAF; do not call `wafv2.GetWebACLForResource`), price
class, HTTP version, restrictions, status, and staging. Then run the inventory and ranking
query. Keep only the filter results and the inventory rows, not raw payloads.

### Step 3 — Account-level and origin evidence

Run these once (details and projections in fleet queries), in parallel:

- **Account lists:** cache policies (custom and managed), origin request and response headers
  policies, OACs (with `SigningBehavior`), OAIs, field-level encryption configs, key groups,
  functions, real-time log configs, continuous deployment policies, VPC origins (`GetVpcOrigin` →
  `VpcOrigin.VpcOriginEndpointConfig.Arn`). A VPC origin no distribution references is
  orphaned (check against the full inventory).
- **Standard logging v2:** `logs.DescribeDeliverySources`, `DescribeDeliveries`,
  `DescribeDeliveryDestinations` — destination type and `outputFormat` per distribution.
  Logging status combines the legacy `Logging` block **and** v2 deliveries; real-time logs
  are reported separately.
- **Certificates:** `acm.DescribeCertificate` once per distinct `ACMCertificateArn` (`Status`,
  `NotAfter`, `Type`, `RenewalEligibility`, `RenewalSummary.RenewalStatus`, `InUseBy`).
  Count certificates only from this list.
- **Metrics:** one `cloudwatch.GetMetricData` with the fleet queries' `SEARCH` expressions
  (namespace `AWS/CloudFront`, dimensions `DistributionId` + `Region=Global`, 7 days).
  Additional metrics (CacheHitRate, per-code error rates, p95 OriginLatency) only for
  distributions with a monitoring subscription. Interpret with
  [metric thresholds](references/metrics-thresholds.md).
- **Alarms:** `cloudwatch.DescribeAlarms` (`MetricAlarm`, `CompositeAlarm`). A distribution is
  covered when a metric alarm, a metric-math alarm's `Metrics[].MetricStat`, or a composite
  alarm's `AlarmRule` references it. `DescribeAlarmsForMetric` omits the last two.
- **S3 origin evidence**, deduplicated by bucket, for REST origins (`S3OriginConfig`) with
  neither OAC nor OAI (from the fleet filter; website endpoints need none):
  `s3.GetBucketPolicyStatus` (`IsPublic`); `s3.GetPublicAccessBlock`, and unless the bucket
  sets both `RestrictPublicBuckets` and `IgnorePublicAcls`, `s3control.GetPublicAccessBlock`
  for the owner account (confirm the owner with `s3.ListBuckets`, `Prefix` = bucket);
  `s3.GetBucketOwnershipControls`, and unless `BucketOwnerEnforced`, `s3.GetBucketAcl`
  (grants to `AllUsers` / `AuthenticatedUsers`). Do not read the policy document. Call each
  bucket in its own region, record the exact error code per call, and classify it with the API
  quirks before rating (a wrong-region redirect is re-run, not UNKNOWN).
- **VPC origin backing health**, for VPC origins an in-scope distribution references, in the
  backing resource's region: ELBv2 `DescribeLoadBalancers`, `DescribeTargetGroups`,
  `DescribeTargetHealth`, or `ec2.DescribeInstanceStatus` with `IncludeAllInstances=true`.
- **Cost:** `pricingplanmanager.ListSubscriptions` (flat-rate plans; if blocked, UNKNOWN and
  wording as pay-as-you-go), then `ce.GetCostAndUsage` for the latest full month, Service =
  "Amazon CloudFront", grouped by `USAGE_TYPE`. Report the account total and top usage types;
  name a "main cost driver" only from usage types. No per-distribution dollars unless
  resource-level billing data (`GetCostAndUsageWithResources` or the usage report's
  `Resource` column) provides them. No per-GB or per-request savings for flat-rate
  distributions.

### Step 4 — Per-distribution reads

For every in-scope distribution, in parallel: `cloudfront.GetDistribution` projected to its
ID, legacy `Logging.Enabled` **and** `Logging.Bucket`, `DefaultRootObject`, and
`ContinuousDeploymentPolicyId`, and
`cloudfront.GetMonitoringSubscription` (`NoSuchMonitoringSubscription` = disabled). Every
result must carry its distribution ID; record the ID of each call. These are the only
per-distribution calls outside the deep dive.

### Step 5 — Rate, rank, and pick the deep-dive set

Load [the findings and severity catalog](references/findings-severity-catalog.md). Rate every
fleet-tier check (Tier = F) for every in-scope distribution from the Step 2–4 results, across
all five pillars.

**Deep-dive set:** every in-scope distribution when there are 10 or fewer; 10 when there are
11–25; none when the user chose "all" above 25 (plus any the user named). Candidates are
enabled, non-staging distributions unless named. Rank by: (1) worst severity across all fleet
checks; (2) number of CRITICAL+HIGH findings; (3) 7-day `Requests`, skipped when no
distribution has 7-day datapoints; (4) having a WAF web ACL or a v2 CloudWatch Logs JSON
delivery; (5) distribution ID, alphabetically. Use the fleet queries' tier procedure; do not
pick by narrative. Deep-dive checks outside the set are "not evaluated — outside deep-dive set".

### Step 6 — Deep-dive reads (deep-dive set only)

- **WAF rules:** `wafv2.GetWebACL` (`Scope=CLOUDFRONT`, `us-east-1`, name and ID from the
  `WebACLId` ARN); report rule names and types only.
- **Tags:** `ListTagsForResource`.
- **Logs:** only from a v2 delivery to CloudWatch Logs in JSON — the one Logs Insights query
  in metric thresholds ("Log query"). Otherwise log signals are UNKNOWN with the reason; with
  no additional metrics either, "cache hit ratio: UNKNOWN — no additional metrics and no
  queryable logs".
- **Trend (REL-07):** the fleet queries' 5xx or 502/503/504 searches with `Period=21600`.
- **Change context:** `LastModifiedTime`; if CloudTrail is available, `UpdateDistribution`,
  WAF, and ACM changes in the last 14 days; otherwise say so.

### Step 7 — Validate, then deliver

Load [the customer-facing check guide](references/check-guide.md) and render every finding
with its issue name, "why it matters" line, and Learn more link from that file. Then confirm
before delivering, and fix any mismatch:

- every label is one of the seven and matches its catalog row in every section; Health follows
  the computed rule;
- every check ID in "No findings" was evaluated on all distributions it applies to, with no
  UNKNOWN;
- **every fleet-tier (F) check ID in the catalog appears in exactly one place for each
  distribution it applies to** — Findings, INSPECT, Not evaluated, or No findings — or on an
  "N/A: `<IDs>`" line under No findings with the reason. A check that was settled (pass) goes
  to No findings, never to Not evaluated; Not evaluated holds only UNKNOWN and out-of-scope
  items. List any F-tier ID you cannot place, and place it before delivering;
- every finding cites a check ID and observed data; no HIGH/CRITICAL origin finding rests on
  CloudFront config alone; blocked or denied checks are UNKNOWN with the API named;
- every count equals its filter result and agrees across sections; every affected ID list
  is complete;
- logging status is consistent (a v2 delivery is never "no logging"); OriginLatency is labeled
  p95; no CacheHitRate/OriginLatency alarm is recommended without additional metrics;
- no custom-header value, WAF match string, key material, cookie, query-string, or client IP
  value appears; log findings are aggregates;
- every row leads with the check guide's issue name; check IDs appear only in the `Ref`
  column; every link comes from the check guide;
- no more than 50 distributions are in scope, and every excluded one is listed; any CRITICAL or
  SEC-15 condition outside the scope appears under "Outside the reviewed set";
- every staging distribution carries † wherever its ID appears, and no primary does;
- the report follows Report formats and the filename is exact.

## Report formats

**Filename:** `cloudfront-review-<distribution-id>-<YYYY-MM-DD>.md` for one distribution,
`cloudfront-review-<account-id>-<YYYY-MM-DD>.md` for two or more.

**One distribution:** the [distribution report](assets/report-template.md), every section.

**Two or more — compact report (default).** Written for the person who owns the
distributions, not for the reviewer: plain issue names from the check guide, the check ID only
in the `Ref` column, and severity shown as Critical / High / Medium / Low / Info.

```
# CloudFront Operational Review — Account <account-id> — <YYYY-MM-DD>

**Scope:** <one plain sentence: what was reviewed and why — e.g. "The 50 highest-risk of 62
distributions (fleet checks only; 12 not reviewed, listed below)">
**Reviewed:** <R> enabled distributions (incl. <s> staging, marked †) · <d> disabled listed for clean-up · window: last 7 days

## Summary
**Overall: <✅ Healthy / ⚠️ Needs attention / ❌ Action required>**
- **<n> issues to fix:** Critical n · High n · Medium n · Low n   ← one per issue row, not per distribution
- **<n> items need your confirmation** · **<n> checks could not run** (see below)

**Outside the reviewed set:** <only when an out-of-scope distribution has a CRITICAL or SEC-15 condition: issue name — distribution — deadline; not counted above>

### Start here
1. **<issue name>** — <affected: "1 distribution" / "52 of 53"> — <why it matters, one line>
2. …   ← up to 3, most severe first; a CRITICAL or HIGH with a deadline (certificate expiry) comes first

## Issues to fix
| # | Issue | Severity | Affected | What we found | What to do | Learn more | Ref |   ← most severe first; "Affected" = "n of R" plus the IDs (or "all R except: <IDs>")

## Needs your confirmation
| # | Question for you | Distributions | How to check | Ref |   ← INSPECT items, phrased as a question ("Do any forms carry card or personal data?")

## For your information
| Observation | Distributions | Ref |   ← INFO items

## Could not check
| What | Distributions | Why | How to enable | Ref |   ← UNKNOWN items; "How to enable" names the permission, setting, or feature (e.g. "turn on additional metrics")

## Passed
<issue names that were checked and passed, with denominators where a check covers a subset; then "Not applicable: <names> — <reason>">

## Distributions reviewed
| Distribution | Aliases | Notes | Worst severity | Critical + High |   ← every in-scope distribution; Notes = "staging of <ID>", "disabled", "multi-tenant"

## Not reviewed
<"over the 50-distribution cap: <IDs>" and any out-of-scope items; omit if none>

## Cost
<last full month total, main cost driver (usage type), pricing model, whether per-distribution cost is available>

## Next steps
**This week (Critical, High):** <numbered actions, each naming the distributions>
**This month (Medium):** …
**When convenient (Low):** …
<last line: follow-up options as statements, no question>
```

**"Full report" on request:** the [account report](assets/account-report-template.md), every
section.

## Final Delivery Contract

1. Create one artifact with the exact filename. If you cannot create artifacts (a delegated
   subagent), return the report as described under "Loading this skill's files".
2. In the same turn, return the report in the final response: verbatim for the compact or
   distribution report; for a full account report, the filename plus its Scope, Executive
   Summary, Priority Matrix, and Next Steps verbatim.
3. End with Next Steps. Do not ask a question or offer to dig in, and do not call a follow-up
   or ask-user tool after it.

**Scoped requests** ("just check WAF", "security only") narrow what is checked, not the
format: render the report, mark out-of-scope pillars "not in scope (user-directed)".

## Known API quirks

[The API quirks](references/api-quirks.md) list them. If that file cannot be loaded, these
still apply: every `cloudfront`, `cloudwatch` (`Region=Global`), `acm`, `wafv2`, and `logs`
delivery call goes to `us-east-1`; `ListDistributions` omits the legacy `Logging` block;
`NoSuch*` / `*NotFound*` errors are negative answers, while `AccessDenied`, throttling,
timeouts, and blocked calls are UNKNOWN.

## Data source boundaries

Read-only describe/get/list calls, plus at most one bounded Logs Insights query per
deep-dive distribution. No mutating calls, no internal tooling, no non-AWS MCP servers.

**Scope limitations — state them, do not overclaim:** control-plane configuration and
CloudWatch metrics only (no requests through a distribution, no origin contact, no edge
function code); point-in-time; large estates may need scoping to stay within the run budget.

Redaction: the report is meant to be shared. Never reproduce origin custom-header values, WAF
match strings or regex patterns, key material, or cookie, query-string, or client IP values.
Report header names, rule names, and counts.
