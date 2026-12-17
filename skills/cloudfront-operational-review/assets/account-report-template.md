# CloudFront Operational Review — Account <account-id>

<!-- File: cloudfront-review-<account-id>-<YYYY-MM-DD>.md. The FULL account report, used when
the user asks for the "full report" with two or more distributions in scope (otherwise use the
compact report in assets/compact-account-report-template.md). Compact rules: in Check Coverage, list in one line the checks evaluated on every
in-scope distribution with no findings; when no distribution has metric datapoints, Fleet
Metrics is one line stating that and the last-traffic date; each deep dive is at most five
lines. Every section below is required, in this order. A section with nothing to report
says "None" or "not applicable — <reason>". Never abbreviate a list of distribution IDs. -->

Account: <account-id> | Service: Amazon CloudFront (global) | Date: <YYYY-MM-DD> | Window: 7 days

## Scope

| Item | Value |
|------|-------|
| Distributions in account | <N total> (enabled <n>, disabled <n>, staging <n>) |
| Selection rule | <user-named IDs / tag `Key=Value` / pattern `<pattern>` / all / unattended — default scope> |
| In scope | <M> |
| Rated set | <R> enabled (incl. <s> staging, each marked "staging of `<primary>`") — the denominator for every "n of"; disabled reported under COST-03 |
| Deep-dive rule | <all (10 or fewer) / 10 top-ranked (11–25) / none — fleet checks only ("all", 26–50, or the 50 highest-risk above 50)> |
| Deep-dive set | <IDs> — rule: <all in scope / 10 worst-ranked + user-named> |
| Out of scope | <N − M> distributions, by selection rule (listed in Appendix B) |
| Pillars | <all five / user-directed subset> |

## Executive Summary

- Overall: ✅ Healthy (no Critical, High, or Medium) / ⚠️ Needs attention (worst is High or Medium) / ❌ Action required (any Critical)
- Findings by severity (distribution × check): CRITICAL <n> · HIGH <n> · MEDIUM <n> · LOW <n> · INFO <n> · INSPECT <n> · UNKNOWN <n>
- Top fleet risks: <up to 5 check IDs, each with the count of affected distributions "<a> of <evaluated>">
- Coverage: <fleet checks evaluated on <x> of <M>; deep-dive checks on <d> of <M>>

## Check Coverage

One row per check ID in the catalog. "Evaluated" is the number of in-scope distributions
the check was actually rated on. A claim about "all distributions" or "account-wide" is allowed
only where Evaluated = In scope.

| Issue | Tier | Evaluated / In scope | Not evaluated (count — reason) | Fail or finding count | Ref |
|---|---|---|---|---|---|
| | | | | | |

## Distribution Inventory

Every in-scope distribution, one row each, sorted by rank. No row may be omitted.

| Rank | Distribution ID | Aliases | Enabled | Env (evidence) | WAF | Min TLS | Viewer policy | Origins (types) | Logging (legacy / v2 / real-time) | Add'l metrics | Worst severity | # CRIT+HIGH | Deep dive |
|------|-----------------|---------|---------|----------------|-----|---------|---------------|-----------------|-----------------------------------|---------------|----------------|-------------|-----------|
|      |                 |         |         |                |     |         |               |                 |                                   |               |                |             |           |

## Shared Resources

| Item | Value |
|------|-------|
| ACM certificates (distinct, from `DescribeCertificate`) | <count> — <ARN suffix · status · NotAfter · used by IDs>; the count equals the rows listed |
| IAM server certificates | <count / none> |
| OACs / legacy OAIs | <counts, and which distributions use OAIs> |
| VPC origins | <ID · backing resource · referenced by IDs, or "orphaned"> |
| Cache / origin-request / response-headers policies (custom) | <counts> |
| Real-time log configs | <count> |
| Standard logging v2 delivery sources | <count, destination types> |
| Alarms on `AWS/CloudFront` | <count by type: metric, metric-math, composite> |

## Fleet Findings by Pillar

All five pillar subsections are required, in this order, even with no findings: Security,
Reliability, Performance, Cost Optimization, Operational Excellence. Each starts with
"Checks evaluated: <check IDs>". One row per check ID that produced a finding, listing **every**
affected distribution ID. Severity is the catalog severity; non-production annotations go in
the last column and never lower the severity.

### Security

| Issue | Severity | Affected (count of evaluated) | Affected distribution IDs | Evidence (API field = value) | Recommendation | Non-production among affected | Learn more | Ref |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

### Reliability

(same table)

### Performance

(same table)

### Cost Optimization

(same table)

### Operational Excellence

(same table)

## Manual Inspection Recommended

| Issue | Distribution IDs | What the API shows | What to inspect, and how | Ref |
|---|---|---|---|---|
| | | | | |

## Fleet Metrics (7-Day)

| Distribution ID | Requests (Sum) | BytesDownloaded (Sum) | 4xx % | 5xx % | Total error % | CacheHitRate | p95 OriginLatency |
|-----------------|----------------|-----------------------|-------|-------|---------------|--------------|-------------------|
|                 |                |                       |       |       |               | <value / "add'l metrics off"> | <value / "add'l metrics off"> |

## Deep Dives

One subsection per deep-dive distribution, in rank order. Each subsection holds, from the
[distribution report](report-template.md): Configuration Snapshot, deep-dive findings (Tier D
checks: WAF rule types, log analysis, log-derived cache hit ratio, tags, change notes), and
Log Analysis. Fleet findings are not repeated; reference their check IDs.

### <rank>. <distribution-id> — <aliases>

## Cost Summary

- Pricing model per distribution: pay-as-you-go, or flat-rate plan `<tier>` (from `pricingplanmanager.ListSubscriptions`)
- Account-level CloudFront cost, latest full month, with the top usage types (Cost Explorer). "Main cost driver" is named from usage types only.
- Usage drivers per distribution: see Fleet Metrics
- Per-distribution cost: only from resource-level billing data, with its source; otherwise
  "not available without resource-level billing data". Never split account cost proportionally.
- Top 3 cost-optimization opportunities (check IDs and affected IDs)

## Limitations and Unknowns

| Issue | Distribution IDs | API attempted | Error / reason | Status | Ref |
|---|---|---|---|---|---|
|  |  |  |  | UNKNOWN — manual verification required |  |

## Priority Matrix

| # | Issue | Severity | Pillar | Affected IDs | Effort | Impact | Learn more | Ref |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Next Steps

Within each severity, production distributions first, then non-production. Each finding
appears under the bucket of its own catalog severity, with that label only.

- Immediate (CRITICAL — 24–48 hours; HIGH — 1 week): <list>
- Short-term (MEDIUM — 30 days): <list>
- When convenient (LOW): <list>
- Inspect manually (INSPECT): <list>
- Verify manually (UNKNOWN): <list>
- Follow-up options: <statements, for example "Deep-dive any distribution outside the set by naming it." — never a question or an offer>

## Appendix A — Reference Links

Same links as the [distribution report](report-template.md) appendix.

## Appendix B — Out-of-scope distributions

<IDs excluded by the selection rule, or "None">
