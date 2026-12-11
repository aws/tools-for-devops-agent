<!-- File: cloudfront-review-<account-id>-<YYYY-MM-DD>.md. The COMPACT account report, the default
when two or more distributions are in scope. Written for the person who owns the distributions,
not for the reviewer: plain issue names from the check guide, the check ID only in the `Ref`
column, and severity shown as Critical / High / Medium / Low / Info. Every section below is
required, in this order; the "←" notes are instructions, not output. Use the full account report
(assets/account-report-template.md) only when the user asks for the "full report". -->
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
