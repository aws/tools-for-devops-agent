# Report template — CloudWatch alarm coverage review

Fill every section. Sections 4, 5, 7, and 9 may legitimately be empty; when they are, say so
explicitly rather than omitting the heading — an omitted section is indistinguishable from one you
forgot.

The filled template is the final message. It starts with the title line — no working notes, preface,
or summary above it; the summary is section 1 — and the turn ends with section 9. Nothing follows
it: no closing question, no offer to produce more, no request for direction — and nothing inside the
report is phrased as one either, section 0's exclusions and section 9 included.

Order gap findings by the priority model in `references/architecture-patterns.md`: unalarmed
production entry points first, then request-path and shared dependencies, then async pipelines,
then misconfigured alarms, then non-production and unattached resources.

Keep provenance visible throughout. The operator should be able to tell at a glance which
thresholds came from AWS and which you derived.

## Heading skeleton — copy these eleven lines into your reply first, then fill under each

```markdown
# CloudWatch Alarm Coverage Review — [workload name]
## 0. Scope statement
## 1. Summary
## 2. Architecture as understood
## 3. Prioritised gaps
## 4. Composite alarm recommendations
## 5. Existing alarms with drift
## 6. Suppressed recommendations
## 7. Prerequisites to enable
## 8. Deployable definitions
## 9. Open questions and next steps
```

Keep the heading text exactly as written; do not rename, merge, add, or reorder `##` sections.
Sub-headings (`###`) inside a section are fine. Content that tempts a new section already has a
home: the lead finding is the first bullet of section 1, environment classification and unattached
resources belong in section 2, and composite alarms go in section 4, not under section 3.

---

# CloudWatch Alarm Coverage Review — [workload name]

## 0. Scope statement

State, in this order:

- **Account** and **Region**. One Region per run.
- **Scoping method** and its value — the tag key and value, the stack name, the explicit ARNs, or
  "account sweep" with the warning that grouping was lost.
- **Run timestamp**.
- **What was excluded**, and why. If the run was not in `us-east-1`: "Route 53, CloudFront, and
  CloudFront-attached ACM certificates were not assessed — these require a separate `us-east-1`
  run." Name any other Region the workload was found to span. Name any resource that could not be
  inspected because a call was denied.

This section is required even when the finding is "no gaps" or "no resources found". Those are
exactly the results that are unsafe to read without knowing what was scanned. Without it, an
operator will read a single-Region report as account-wide.

Example: "Scope: eu-west-1, tag `Application=checkout`, 2026-08-31T09:14Z. Route 53, CloudFront,
and CloudFront-attached ACM certificates were not assessed — these require a separate us-east-1
run. Resources in other Regions are not included."

## 1. Summary

- Resources in scope, by service.
- Existing alarms, stated as **metric alarms** and **composite alarms** separately — `DescribeAlarms`
  returns them in two lists and a blended total is unverifiable.
- Counts by classification: `covered`, `covered_with_drift`, `missing`, `suppressed`,
  `blocked_prerequisite`, `unresolved`.
- The three or four findings that matter most, in plain language, each with its priority tier.

## 2. Architecture as understood

- **Entry points** — the first AWS resource a customer request touches.
- **Request paths** from each entry point through compute to data stores.
- **Async pipelines**, **shared infrastructure**, and **unattached** resources.
- **Environment classification** per resource, noting any resource treated as production because
  its environment could not be determined.
- **Unresolved edges**, each stated as a finding.

State the topology plainly enough that the operator can correct it before acting on any
recommendation built from it.

## 3. Prioritised gaps

One entry per `missing` and `covered_with_drift` item, grouped by priority tier. For each:

| Field | Content |
|---|---|
| Resource | Name or ARN, and its tier |
| Metric | Namespace and metric name |
| Dimensions | Exact dimension names and values |
| Statistic | As published, or as derived with the reason |
| Threshold | Value, labelled **published** or **derived**; derived values show their basis and are marked *confirm before use* |
| Period | Seconds |
| Datapoints / evaluation periods | `M` of `N` |
| Comparison operator | |
| `TreatMissingData` | The setting and the one-line reason for it |
| Detects | The failure this alarm surfaces, in operator terms |

## 4. Composite alarm recommendations

One composite per customer-facing entry point, per Step D of `references/architecture-patterns.md`,
combining the customer-impact children only. State which alarms remain diagnostic children that
should not page directly.

## 5. Existing alarms with drift

For each `covered_with_drift` item: the field that differs, the published value, the current value,
and why the difference matters. If none, state "None — no existing alarm on this workload's resources
diverges from the recommendation" or "None — no existing alarms".

## 6. Suppressed recommendations

| Recommendation | Rule | Reason |
|---|---|---|
| The alarm that was not recommended | **AWS-stated** or **Judgment** — keep these labelled distinctly | The architecture fact that excluded it |

A report that silently omits an alarm is indistinguishable from one that missed it. This table is
what demonstrates the review understood the architecture.

## 7. Prerequisites to enable

| Prerequisite | Unlocks |
|---|---|
| The feature to turn on, the resource to restore, or the permission to grant | The alarms that become possible once it is in place |

## 8. Deployable definitions

CloudFormation or CLI form for **every** recommended alarm and composite, headed by a visible
statement that they **require operator review before deployment** and that this review deployed
nothing. Do not include a sample and offer the rest on request — the operator cannot deploy an
offer. Where many alarms share a shape (for example `Errors` across eight Lambda functions), one
definition followed by the list of resource names it applies to is acceptable, provided the
resource-specific values are all present.

## 9. Open questions and next steps

Questions you would otherwise have stopped to ask the operator, and follow-up investigations that
fall outside this review's scope. Write them here instead of ending the turn on them; the operator
answers in their next message. Typical entries: whether a resource found in a degraded state is in
that state intentionally; whether a workload with no recent traffic is still in service; a second
Region that needs its own run; a permission that, if granted, would close an `unresolved` item.

Write each entry as a question the operator can answer or a next step they can start, not as an
offer of further work from you. "If you'd like, I can check whether the group was scaled down
recently" becomes "Check CloudTrail for the change that set desired capacity to zero — it decides
whether this is a parked environment or an unplanned change." The report is complete when this
section ends.

If there are none, write "None."
