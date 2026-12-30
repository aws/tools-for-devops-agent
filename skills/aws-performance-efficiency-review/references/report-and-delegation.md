# Report template and delegation

Read this file before writing the final answer (Step 8) and before handing any work to a sub-agent or parallel task.

## Report template

The user-facing answer always has this structure, in chat and in investigations. Prose may be short; the tables are never replaced by prose or a numbered list. When sub-agents gathered the evidence, the final answer carries forward the PERF ID, cost direction and verification metric they returned.

```
Assumptions: <defaults used, or the intake answers: target, peak, constraints>

## Targets
| Target | Measured value (unit, window) | Met |
|---|---|---|
| <target from intake or default> | <value with unit, window, source call> | yes | no |

## Summary
Verdict: <Healthy | Degraded | Critical> against <target or baseline>.
Cause: <one sentence> (<Confirmed | Likely | Unconfirmed>), or "None: every target is met."
Trusted Advisor: read (<on-path flags, each confirmed or dismissed by the workload's metrics, or "no on-path flags">) | not read (<cause Confirmed from workload metrics | unavailable: error>)

| Rank | Change | Cost direction | Verification metric | PERF ID |
|---|---|---|---|---|
| 1 | <change that removes the cause> | <saves | neutral | adds cost> | <metric, expected value> | PERFxx-BPyy |
| 2 | ... | ... | ... | ... |
| 3 | <masking or interim change, labelled> | ... | ... | ... |

## Request path
| Hop | Resource type | p99 (unit) | Own-time share | Budget share | Discovered by |

## Bottleneck
Resource, evidence (metric, statistic, window, value with unit, threshold, source call), label.
Symptom onset <UTC> and cause-signal onset <UTC>.
Magnitude check: <predicted> against <measured>, with the arithmetic.
Mechanism linking the resource to the user-facing symptom.
Why the first fix ranks above any capacity change.

## Hypotheses considered
| Hypothesis | Evidence for | Evidence against | Status (Confirmed, Likely, Unconfirmed, Ruled out by timing, scope, history or magnitude) |
| attempts per originating request = (served + rejected or throttled attempts) / originating requests, <window>; rejection metric: <name from metrics-by-service.md, or "no rejection metric exists for this dependency"> | <value, path-membership read> | ... | ... |

## Findings
| ID | Severity | Resource | Well-Architected area | Finding | Evidence (metric or field, value with unit, window, source call) |
(on a Healthy path, each row is a growth-headroom, right-sizing or telemetry row labelled "no current breach")

## Recommendations
| Rank | Change | Expected effect | Effort | Cost direction | Risk | Verification metric | PERF ID |
(or "None" when the Verdict is Healthy and no growth-headroom, right-sizing or telemetry row labelled "no current breach" exists)

## Telemetry gaps
| Capability to enable | What the review could then measure | Cost direction (pricing page link) | Change needed (enable step; agent read permission) | PERF ID |
One row per source on the request path that could not be read, with the call that failed and its error class in the second column when a call failed. Columns and per-capability text: `telemetry-sources.md`.

## Next review
Validating test and alarm changes.
```

### Rules for the template

- **Targets first.** The Targets table is always present, one row per target from intake or from the defaults in the Assumptions line (`SKILL.md`, Step 1.4), each with the measured value, its unit, its window and the call that returned it. Healthy governs the verdict and the cause only. If every row is met, the Verdict is Healthy, the Summary cause line says None, no cause is labelled Confirmed or Likely, and the Summary table has no fix row. Findings and Recommendations may still carry growth-headroom, right-sizing and telemetry rows, each labelled "no current breach"; Recommendations says None only when none of those exist. A met target is met however small the margin: do not downgrade the verdict to "marginal", "at risk" or "close to the limit", and answer "what to change first" with "nothing now". When every target is met and the stated growth is flat, propose no change to capacity, concurrency, a limit, a timeout or a consumer count: not as an optional step, not as "if you want the throttles gone", not as "the first change I'd make anyway". Name instead, under Next review, the measured value that would justify the change (for example an error rate or a p99 at a stated threshold). With stated growth, such a change is a growth-headroom row that carries the growth figure. A few throttles, errors or retries inside a met target are listed under Hypotheses as Unconfirmed with their count and window, never labelled Likely or Confirmed, and never given as the reason for a change. Monitoring-only suggestions (an alarm on the Next review threshold) are allowed and are labelled "no current breach". A signal the user mentions (for example "throttles on the pricing function") is tied to one resource by a path-membership read before it is used; if that read puts it on a sibling path, say so in one sentence. Request path and Bottleneck are kept to one line. Hypotheses is kept in full, with the attempts-per-originating-request row and its path-membership read, whenever a dependency showed throttling, rejections or latency above baseline; otherwise it is one line. Telemetry gaps and Next review (the metric and threshold that would make the verdict fail) always follow. A sibling or twin path is never a finding of the reviewed path; if the sibling breaches its own target, say so in one sentence under Next review and leave it out of Findings.
- **Summary always present.** The Summary block is always present, in a short chat answer and in a Healthy report alike.
- **Trusted Advisor line.** Always present, in the Summary. "not read" is allowed only when the cause is Confirmed from the workload's own metrics and the question is not about right-sizing, under-provisioning or scaling (`SKILL.md`, Step 4.7); in every other case Trusted Advisor is read before the report, or the line says it is unavailable with the error.
- **Hypotheses.** For any dependency whose throttling or rejection metric is above zero, or whose latency is above baseline, the attempts-per-originating-request row is present with its window, the name of the rejection metric (or "no rejection metric exists for this dependency") and its path-membership read (`diagnosis-rules.md`, Retry amplification and Path membership before ratios). A caller-to-dependency ratio or attribution without that read sits in this table as Unconfirmed, never in Findings. A twin or peer comparison is a like-for-like control, not a path member, and needs no membership read.
- **Findings.** Every number carries its metric or field name and the call or query that returned it (`diagnosis-rules.md`, Cite the call). A value read once in this run may be carried across sections unchanged.
- **Recommendations.** Every row has a cost direction (saves, neutral, adds cost) and a PERF ID from `well-architected-mapping.md`. Quantify the expected effect where the evidence allows, for example the predicted post-change duration from the magnitude check. Express verification windows relative to the change time (the 30 minutes before against the 30 minutes after), never as a fixed past timestamp.
- **Ranking.** Rank recommendations by impact on the target and effort. The change that removes a Confirmed cause ranks first. Masking or capacity changes (raising the slow component's own execution timeout, such as a function timeout; provisioned or reserved concurrency; a larger instance, more instances or tasks, autoscaling, read replicas; a larger downstream limit) rank below it, labelled interim or masking, with the reason in the Risk column. Resizing a caller's client timeout from the dependency's measured p99 is the fix for retry amplification, not masking. When the Confirmed cause is a capacity shortfall at legitimate load, the capacity change is the fix; when cold starts are Confirmed, provisioned concurrency is the fix; when a credit or burst cap is Confirmed, changing the instance class or credit mode to remove it is the fix, not masking. Each recommendation is its own row and its own command; never combine a masking change with the real fix (see `diagnosis-rules.md`, Masking fixes). Cutting the business workload is never a row.
- **Intake answers.** When intake answers were given, the Assumptions line states the target, the peak and the constraints, and the Bottleneck or Recommendations section shows the sizing arithmetic against the target (for example required concurrency = target rate x per-request duration, plus headroom for stated growth). Flag any recommendation that would break a stated constraint.
- **Labels.** Each cause has exactly one label, the same in every section.
- **Telemetry gaps.** Every row names a concrete metric or dimension the capability would add, carries a cost direction (included, neutral, adds cost) with the pricing page link and never a price, and names both the enable step for the customer and the read permission the agent needs. Rank by how much of the open question the gap would close; a capability the path does not use is not a row. Investigation experiences (CloudWatch investigations, CloudWatch Omni) are not telemetry and appear, ranked last, only when the customer has no investigation workflow (`telemetry-sources.md`).

### Severity

- **Critical.** The target is breached now and a saturated hot-path resource explains it.
- **High.** The target is at risk within the expected growth or next peak, or a hot-path resource saturates intermittently.
- **Medium.** Inefficiency without user impact today: overprovisioning, missing scaling policies, missing hot-path telemetry.
- **Low.** Hygiene and small improvements.

### Next review

Name the test that would validate the fix when one fits: load (expected peak), stress (breaking point), soak (slow degradation such as leaks), spike (sudden surge) or benchmark (A/B of a change). For alarms, prefer SLO burn-rate alarms and alarms per fault boundary (per Availability Zone, per operation) over single raw thresholds; use composite alarms to cut noise, anomaly detection where a static threshold does not fit, a runbook for every alarm, and a performance regression gate in CI/CD.

## Reconcile before sending

Run this check on the final answer, including any findings, root-cause cards and mitigation plans you produced:

1. Each cause carries one label everywhere. Remove or rewrite any telemetry gap that a later step resolved.
2. No two findings both claim to be the fundamental cause. Delete placeholder or stale findings.
3. No claim comes from another investigation, another workload or memory unless it was checked on this workload in this window.
4. Every recommendation row has a cost direction, a verification metric and a PERF ID.
5. The Targets table is present and agrees with the Verdict. Healthy governs the verdict and the cause only: every row met means Healthy, cause None, no cause labelled Confirmed or Likely, and no fix row in the Summary table. Any Findings or Recommendations row on a Healthy path is a growth-headroom, right-sizing or telemetry row labelled "no current breach"; Recommendations says None only when none of those exist. On a Healthy path the verdict is not softened by a small margin, no row or sentence raises capacity, concurrency, a limit, a timeout or a consumer count unless it is a growth-headroom row with its growth figure (under flat growth there is none, optional ones included), no cause is labelled Likely or Confirmed, and "what to change first" is answered "nothing now". No row of Findings or Recommendations is about a sibling or twin path.
6. Every number in Findings has its metric or field name and source call (a value read once in this run may be carried across sections unchanged). Every caller-to-dependency ratio or attribution names its path-membership read, or sits under Hypotheses as Unconfirmed; a twin or peer comparison is a control and needs none. Every dependency with throttling, rejections or latency above baseline has its attempts-per-originating-request row, naming the rejection metric or stating that none exists, Healthy verdict included.
7. Hygiene scan (below) passes.
8. The Trusted Advisor line is present. If it says "not read (cause Confirmed from workload metrics)", the cause is Confirmed from workload metrics and the question is not about sizing; otherwise go back to Step 4.7 and read it.
9. A Confirmed cause that names a setting, limit or size cites the describe or get calls that read its current value in this run from the resource's own configuration and the twin's, if any. A flag, change record, old recommendation, memory or log line is not that read. Without them, or if one failed, the label is at most Likely; the report names the missing or failed call.

## Report hygiene

Never print account IDs, full ARNs, private endpoint hostnames, VPC, subnet or security group IDs, private IP addresses, database resource IDs, secret names, IAM role, user or session names, or API IDs. This applies to the answer, findings, finding descriptions, the investigation summary, root-cause text, mitigation plans and example commands. A change event's actor (the user, role or session that made it) is never quoted; name the event and its time instead (for example "an `UpdateStack` call at <time> UTC"). Refer to resources by name and use placeholders such as `<account-id>`, `<db-endpoint>` or `<function-name>` in commands. Before sending, scan the text for 12-digit numbers, `arn:`, and dotted IPv4 addresses, and replace any match.

## Delegation

In chat the reader of this file is usually the sub-agent: another agent wrote its task (it describes the user in the third person and gives no way to ask the user) and condenses the sub-agent's report before the user sees it. That sub-agent follows `SKILL.md` itself and writes the full report template above. When this agent delegates part of the work, the agent it delegates to may not open `SKILL.md`, so the task text is all it knows: copy the rules that shape its output into it. Include this block, edited to the task:

```
Scope: account <named>, Region <named>. Do not search other Regions or accounts.
Units: state the unit next to every value; compute utilization against the real limit.
Failed calls: report the error class, retry once, use a fallback source; a cause
  resting on a failed read is Likely, not Confirmed.
Proof: for each candidate cause give onset time, a magnitude check with arithmetic,
  and evidence for and against. Rule changes out by timing, scope, history or
  magnitude; report only change events you read.
Twin: if a peer runs the same code, diff its configuration and request shape and
  compare the same metrics. A twin or sibling path is a like-for-like control,
  never a path member; its own breaches are never a finding of the reviewed path.
Path: before dividing one resource's counts by another's, or attributing a
  dependency's throttles, rejections or latency to a caller, name the
  configuration or trace read that puts both on the same request path; without
  it, report the comparison as Unconfirmed and do not compute the ratio. A twin
  or peer comparison is a control, not a path member, and needs no such read.
Source: every number carries its metric or field name and the call or query that
  returned it; a value read once in this task may be reused unchanged; re-read
  only on contradiction, and never take a value from memory, an earlier run or
  a different window.
Caches: no cache or hit-ratio claim unless a cache exists in configuration or code.
Hygiene: no account IDs, ARNs, IPs, role or principal names in the output.
Return: findings with metric, statistic, window, value and unit, source call, and
  a label; the measured value for each target given in the task.
```

For any task that proposes fixes or mitigation steps, add:

```
Fixes: rank by impact on the target and effort; the change that removes the cause
  ranks first. Rank masking changes (raising the slow component's own execution
  timeout such as a function timeout, provisioned or reserved concurrency, more
  capacity such as a larger instance, autoscaling or read replicas, a larger
  downstream limit) below it, labelled masking with the reason, as separate
  steps, never in the same command. Resizing a caller's client timeout from the
  dependency's measured p99, inside the caller's own deadline, is the fix for
  retry amplification, not masking. For a dependency whose throttling or
  rejection metric is above zero or whose latency is above baseline, give
  attempts per originating request = (served + rejected or throttled attempts) /
  originating requests (for Lambda: (Invocations + Throttles) / caller requests)
  with its window and the name of the rejection metric, or state that none
  exists for this dependency, before any capacity step; above 1 the caller's
  timeout and retry policy come first and capacity is masking, unless the
  originating demand at one attempt already exceeds capacity. For each step give
  cost direction, a verification metric with the expected value, and a PERF ID.
  Check downstream capacity before raising a consumer cap. Do not propose cutting
  business load. If every target in the task is met, return no fix; return any
  growth-headroom, right-sizing or telemetry observation labelled "no current
  breach".
```

When the results return, keep their PERF IDs, cost directions and verification metrics in the final answer, and apply the Reconcile check before sending.
