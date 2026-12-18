---
name: cloudwatch-alarm-recommendations
title: CloudWatch Alarm Recommendations
description: >-
  Use whenever the request is about which CloudWatch alarms a workload, service, load balancer,
  Auto Scaling group, or account should have: alarm coverage reviews, alarm gap analysis, "what
  alarms are we missing", "recommend alarms for this workload", "what should we alarm on", or "we
  had an incident and nobody got paged". Use it from the first step even when the resources still
  have to be found - it does its own scoped discovery, so a separate generic resource or topology
  discovery is not needed first. It then compares existing alarms against AWS published
  best-practice recommendations, suppresses recommendations the architecture rules out, and
  returns a prioritised coverage report with full alarm definitions. Covers CloudWatch metric and
  composite alarms only. Do not use to diagnose an in-progress incident or an alarm that is firing
  now, or for notification routing, CloudWatch pricing, Logs Insights queries, or Amazon MSK alarm
  design (use msk-operations). Read-only; never creates or modifies alarms.
metadata:
  author: "chasomna"
  version: "1.0.0"
  summary: "Reviews a workload's CloudWatch alarm coverage against AWS recommended alarms, filtered by its architecture, and returns a prioritised gap report with alarm definitions."
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION"
  aws-devops-agent-skills.aws-services: "Amazon CloudWatch, Amazon ECS, Amazon EKS, AWS Lambda, Amazon RDS, Amazon ElastiCache, Amazon SQS"
  aws-devops-agent-skills.technical-domains: "Observability, Operations"
---

# CloudWatch Alarm Recommendations

Recommend the CloudWatch alarms a workload should have, based on its architecture and on AWS
published best-practice alarm recommendations.

The point of difference from a per-resource checklist is that recommendations are **filtered
through the topology**. An Auto Scaling group that replaces failed instances, an ECS cluster whose
capacity is managed by a capacity provider, a single-tunnel VPN — each of these changes which
alarms are appropriate, and in several cases AWS explicitly advises against alarms that a flat
checklist would recommend.

## When to use this skill

- The operator asks what alarms a workload, application, or account should have.
- The operator wants an alarm coverage review or monitoring gap analysis.
- The operator asks whether their monitoring follows AWS best practices.
- An incident happened with no alarm, and the operator wants to know what would have caught it.
- The operator is preparing a new workload for production and wants monitoring in place first.

**Not the right skill for:** diagnosing an active incident, tuning one specific known-noisy alarm
without a broader review, or non-CloudWatch monitoring systems.

## Safety boundaries

**This skill is read-only. It must never create, modify, or delete alarms.**

- Do not call `cloudwatch:PutMetricAlarm`, `cloudwatch:PutCompositeAlarm`,
  `cloudwatch:DeleteAlarms`, `cloudwatch:SetAlarmState`, `cloudwatch:EnableAlarmActions`, or
  `cloudwatch:DisableAlarmActions`.
- Do not modify any discovered resource.
- Do not call `cloudformation:DetectStackDrift` or `cloudformation:DetectStackResourceDrift`.
  These *start* a drift-detection operation, so they are control-plane writes, not reads, and they
  are outside this skill's read-only boundary. To reason about drift, either read an existing
  result with `cloudformation:DescribeStackResourceDrifts` or compare the stack's declared
  resources against what the service APIs actually return.
- Produce alarm definitions as output for the operator to review and deploy through their own
  change management process.

**Never invent a numeric threshold.** Every threshold is either a value AWS publishes or a value
you derived and labelled as derived, with its basis shown. If neither is possible, report that the
threshold cannot be determined. See [references/threshold-tuning.md](references/threshold-tuning.md).

## Prerequisites

Read-only permissions across the services in scope. Most are covered by broad read-only access;
the specific actions used are:

| Purpose | Actions |
|---|---|
| Workload scoping | `tag:GetResources` |
| Workload scoping via CloudFormation stack (fallback 2 in Step 1) | `cloudformation:ListStacks`, `cloudformation:DescribeStacks`, `cloudformation:ListStackResources`, `cloudformation:DescribeStackResources`, `cloudformation:DescribeStackResourceDrifts` |
| Alarm and metric inventory | `cloudwatch:DescribeAlarms`, `cloudwatch:ListMetrics`, `cloudwatch:GetMetricData`, `cloudwatch:GetMetricStatistics` |
| Load balancers | `elasticloadbalancing:Describe*` |
| Containers | `ecs:Describe*`, `ecs:List*`, `eks:DescribeCluster`, `eks:ListClusters` |
| Serverless | `lambda:ListFunctions`, `lambda:GetFunctionConfiguration`, `lambda:ListEventSourceMappings`, `lambda:GetFunctionConcurrency` (optional; not granted by the managed policy `AIDevOpsAgentAccessPolicy`), `states:ListStateMachines`, `states:DescribeStateMachine`, `scheduler:ListSchedules`, `scheduler:GetSchedule` |
| Databases and cache | `rds:Describe*`, `dynamodb:DescribeTable`, `dynamodb:ListTables`, `elasticache:Describe*` |
| Edge and API | `apigateway:GET`, `cloudfront:GetDistribution`, `cloudfront:GetDistributionConfig`, `cloudfront:ListDistributions`, `route53:List*`, `acm:ListCertificates`, `acm:DescribeCertificate` |
| Outside-in coverage | `synthetics:DescribeCanaries` |
| Messaging | `sqs:ListQueues`, `sqs:GetQueueAttributes`, `sns:ListTopics`, `sns:ListSubscriptionsByTopic` |
| Streaming and events | `kinesis:ListStreams`, `kinesis:DescribeStreamSummary`, `kinesis:ListStreamConsumers`, `events:ListRules`, `events:ListTargetsByRule` |
| Compute and network | `ec2:Describe*`, `autoscaling:DescribeAutoScalingGroups` |
| Storage | `s3:ListAllMyBuckets`, `s3:GetMetricsConfiguration`, `s3:GetReplicationConfiguration`, `elasticfilesystem:DescribeFileSystems` |
| Quota ceilings | `servicequotas:GetServiceQuota` |

If a call is denied, continue with the rest and record which resources could not be inspected.
A partial review that states its gaps is useful; a review that silently skips resources is not.

**One denied read has a defined fallback.** `lambda:GetFunctionConcurrency` returns a function's
reserved concurrency, and the managed policy does not grant it. When it is denied, recommend
`ClaimedAccountConcurrency` once per account and Region, state in the report that per-function
reserved concurrency could not be read, and classify the per-function `ConcurrentExecutions` items
as `suppressed`, not `unresolved`. Do not call `lambda:GetFunction` instead: its response includes
a presigned URL with temporary credentials. The rule is in
[references/recommended-alarms-compute.md](references/recommended-alarms-compute.md).

---

## Review procedure

**Run this procedure yourself, in your own turn. Do not hand it to a sub-agent.** A sub-agent's
report does not reach the operator — only your final message does — and a review that comes back
from a sub-agent gets summarised or followed by a question, which strips out the fields that make
it checkable. The discovery calls are read-only list and describe operations; there are not enough
of them to need fanning out.

Work through these in order. Each step depends on the output of the one before it, so track
progress against this list and do not start a step until the previous one is complete.

- [ ] Step 1: Scope the workload
- [ ] Step 2: Map the architecture
- [ ] Step 3: Inventory existing alarms
- [ ] Step 4: Compute architecture-weighted gaps
- [ ] Step 5: Resolve thresholds
- [ ] Step 6: Produce the report
- [ ] Step 7: Validate the report before presenting it

The sections below expand each step.

## Step 1: Scope the workload

Establish what "the workload" means before discovering anything.

**Resolve the scope yourself before asking the operator for it.** The operator has usually named
the workload in the request — an application name, a stack, a service, or specific resources. Use
that name to find a scoping handle, in this order, and stop at the first one that resolves:

1. **Explicit resource names or ARNs in the request.** Look them up directly.
2. **A CloudFormation stack whose name contains the operator's words.** List stacks and match on
   the name. Take the stack's resources as the workload.
3. **A tag whose value contains the operator's words.** Query `tag:GetResources` for common keys
   (`application`, `app`, `Application`, `project`, `Name`) and match the values.
4. **Resource names containing the operator's words**, for example Lambda function names or
   API names, when neither a stack nor a tag matches.

Only if none of these resolves anything, ask the operator for a tag key and value or a stack
name. Do not end your turn with a clarifying question while a name in the request is still
untried — a review that stalls on "how should I identify the resources?" when the stack is
one `ListStacks` call away has failed at the first step.

**When the operator supplies a tag directly,** use it as given:

```
tag:GetResources --tag-filters Key=<key>,Values=<value>
```

Tag-based scoping is preferred whenever it is available, because it preserves the grouping that
suppression and prioritisation depend on.

**Last resort: account and Region sweep.** Use only if the operator declines to scope. Warn that
without grouping, architecture-aware suppression and tier prioritisation are weaker, because you
cannot tell which resources belong to the same request path.

**One Region per run.** Confirm the Region. Alarms are Region-scoped, so for multi-Region workloads
run once per Region and say so.

**Three global services break the one-Region rule and must be handled explicitly:**

| Service | Constraint |
|---|---|
| Route 53 | Metrics exist **only in `us-east-1`**. Not available in any other Region. |
| CloudFront | Metrics publish to `us-east-1` with a `Region=Global` dimension |
| ACM certificates attached to CloudFront | The certificate must itself live in `us-east-1` |

If the run is **not** in `us-east-1`, state in the report that Route 53, CloudFront, and
CloudFront-attached ACM coverage was **not assessed**, and recommend a separate `us-east-1` run.
Do not report these as having no gaps — absence of findings here is a scoping limitation, not a
clean result. ACM certificates attached to regional resources such as ALB listeners or API Gateway
custom domains are discoverable normally in the scanned Region.

**Also note for multi-Region data services.** Aurora global clusters and ElastiCache global
datastores span Regions. A single-Region run covers the primary and will miss replicas that need
their own replication-lag alarms. Say so rather than implying full coverage.

**If the tag returns nothing,** do not silently fall back to an account sweep. Report that the tag
matched no resources and ask whether the tag is wrong or the scope should widen.

## Step 2: Map the architecture

Resolve topology, then classify each resource by its position in the request path.

Follow the edge-resolution table and tier definitions in
[references/architecture-patterns.md](references/architecture-patterns.md).

Produce, internally:

- Which resources are **entry points** — the first AWS resource a customer request touches.
- The **request path** from each entry point through compute to data stores.
- Which resources are **async pipeline** rather than request path.
- Which are **shared infrastructure** whose failure affects several components.
- Which are **unattached**, with no resolvable edge.
- Whether each resource is **production or non-production**, and if undetermined, treat as
  production and say so.

Record unresolved edges. An unresolved edge is a finding worth reporting, not just a hole in your
model.

## Step 3: Inventory existing alarms

```
cloudwatch:DescribeAlarms        # existing metric and composite alarms
cloudwatch:ListMetrics           # which metrics the workload actually publishes
```

For each existing alarm capture the metric, namespace, dimensions, statistic, threshold, period,
datapoints to alarm, evaluation periods, comparison operator, `TreatMissingData`, actions, and
current state.

Match alarms to resources **on dimensions, not on alarm name**. Names are unreliable; dimensions
are authoritative.

**Two comparison rules that prevent false positives:**

**A null `DatapointsToAlarm` is not drift.** When the field is absent, CloudWatch treats datapoints
to alarm as equal to evaluation periods. Treat `null` as equal to `EvaluationPeriods` when comparing
against a recommendation, otherwise every alarm that omits the field is flagged spuriously.

**Recognise partial coverage from a related metric.** Some metrics are subsets of others, and an
existing alarm on the narrower one is partial coverage rather than no coverage. Report it as
`covered_with_drift` and explain the difference, rather than as `missing`. The clearest case is EC2
status checks:

| Metric | Covers |
|---|---|
| `StatusCheckFailed` | System **and** instance checks — the combined metric AWS recommends |
| `StatusCheckFailed_System` | System checks only |
| `StatusCheckFailed_Instance` | Instance checks only |
| `StatusCheckFailed_AttachedEBS` | Attached EBS volume reachability |

An alarm on `StatusCheckFailed_System` leaves instance check failures undetected, so the gap is
real — but phrase it as "system checks are covered, instance checks are not" rather than "no status
check alarm exists". The first is accurate and actionable; the second reads as a false positive to
an operator who knows the alarm is there, and costs you credibility on every other finding.

Three things to detect here:

1. **AWS-managed alarms.** Some services create alarms automatically. Do not report a gap that is
   already covered, and do not recommend a duplicate. Attribute these clearly so the operator knows
   they did not create them.
2. **Misconfigured existing alarms.** An alarm on the right metric with the wrong statistic, period,
   or `TreatMissingData` is a distinct finding from a missing alarm, and often a more valuable one.
   Compare against the published statistic and period.
3. **Alarms stuck in `INSUFFICIENT_DATA`.** Usually the metric is not published — a missing
   prerequisite, or a dimension that does not exist. Report these as broken coverage. They look
   like coverage on a dashboard and provide none.

## Step 4: Compute architecture-weighted gaps

For each discovered resource, load the recommendations for its service:

| Services | Reference |
|---|---|
| EC2, Auto Scaling, ECS (base and Container Insights), EKS, Lambda | [references/recommended-alarms-compute.md](references/recommended-alarms-compute.md) |
| RDS, Aurora, DynamoDB, ElastiCache, EBS, EFS, S3 | [references/recommended-alarms-data.md](references/recommended-alarms-data.md) |
| API Gateway, CloudFront, ACM, Route 53, NAT Gateway, VPN | [references/recommended-alarms-network-edge.md](references/recommended-alarms-network-edge.md) |
| SQS, SNS, EventBridge Scheduler, Kinesis Data Streams | [references/recommended-alarms-integration.md](references/recommended-alarms-integration.md) |
| ALB, NLB, Step Functions, other unlisted services | [references/recommended-alarms-unlisted-services.md](references/recommended-alarms-unlisted-services.md) |

For an ECS cluster with Container Insights enabled, recommend the base `AWS/ECS` alarms **and** the
`ECS/ContainerInsights` alarms. They are additive, not alternatives.

Then apply, in this order:

**4a. Handle unpublished metrics — but distinguish two very different causes.**

A metric can be absent for opposite reasons, and they demand opposite responses. Deciding this
wrongly is one of the easiest ways to produce a misleading report.

| Cause | What it means | Response |
|---|---|---|
| **Feature not enabled** | The metric cannot be published until configuration changes | Drop the alarm recommendation. Report the **prerequisite** as the finding. |
| **Resource idle, empty, or stopped** | The metric would publish if the resource were in service | **Keep** the recommendation. Report the **resource state** as the finding, often a higher priority than the missing alarm. |

**Feature-not-enabled gates** — drop and report the prerequisite:

- Container Insights not enabled on an EKS or ECS cluster
- CloudWatch agent not deployed as a daemon for ECS container-instance metrics
- No CloudWatch request metrics filter on an S3 bucket, for `4xxErrors` and `5xxErrors`
- Detailed metrics not enabled on an API Gateway stage, for Resource/Method/Route dimensions
- Lambda Insights not enabled, for `memory_utilization`

**Idle, empty, or stopped states** — keep the recommendation and lead with the state:

- **A target group with zero registered targets.** ALB target-gated metrics
  (`HealthyHostCount`, `UnHealthyHostCount`, `HTTPCode_Target_*`) are not published at all. If the
  load balancer is internet-facing, this means it is serving customer traffic with nothing behind it.
  Report the empty target group as a **P1 finding** and still recommend the health alarms, since they
  are what would have detected it.
- **Stopped EC2 instances.** `AWS/EC2` publishes nothing for a stopped instance. Alarms on it will
  sit in `INSUFFICIENT_DATA`. Report the stopped state; do not silently drop the recommendation.
- **An Auto Scaling group scaled to zero.** See the zero-capacity guard in
  [references/recommended-alarms-compute.md](references/recommended-alarms-compute.md).
- **A metric that only appears on first occurrence.** Throttle and error counts often have no
  metric stream until the condition occurs once. Absence means it has not happened yet, not that the
  alarm is impossible. Recommend it and set `TreatMissingData` per
  [references/threshold-tuning.md](references/threshold-tuning.md).

**How to tell them apart.** Read the configuration, not just `ListMetrics`. A metric missing while
the feature is on and the resource is in service is a genuine data-availability problem worth
reporting on its own. Never infer "this alarm is not applicable" from metric absence alone.

**4b. Apply suppression rules.** Work through the suppression tables in
[references/architecture-patterns.md](references/architecture-patterns.md). Keep AWS-stated
suppressions and judgment-based suppressions distinct in your reasoning, because you will present
them differently.

**4c. Expand across sub-resources.** Several recommendations apply per sub-resource, and missing
these is a common real gap:

- A DynamoDB throttle alarm per **global secondary index**, in addition to the table.
- An ALB target health and 5xx alarm per **target group**, not only per load balancer.
- An S3 replication alarm per **replication rule**.
- An ACM expiry alarm per **certificate** in use by the workload.
- A Kinesis `SubscribeToShardEvent.MillisBehindLatest` alarm per **registered Enhanced Fan-Out
  consumer**, since the metric is consumer-dimensioned.
- Account-scoped alarms **once per account and Region**, not per resource: Lambda
  `ClaimedAccountConcurrency`, DynamoDB account capacity utilisation and `UserErrors`, all four
  EventBridge Scheduler metrics.

**4d. Classify each remaining item.**

| Classification | Meaning |
|---|---|
| `covered` | A correctly configured alarm exists |
| `covered_with_drift` | An alarm exists but statistic, period, threshold, or missing-data handling diverges from the recommendation |
| `missing` | No alarm exists and one is recommended |
| `suppressed` | Recommended by default but not applicable here — record the rule and the reason |
| `blocked_prerequisite` | Cannot be alarmed until a prerequisite is enabled |
| `unresolved` | Could not determine, for example a denied API call. A denied `lambda:GetFunctionConcurrency` has its own fallback in Prerequisites and does not make an item `unresolved` |

**Report `suppressed` items explicitly.** A report that silently omits an alarm is
indistinguishable from one that missed it. Showing the suppression and its reason is what
demonstrates the review understood the architecture.

**4e. Check outside-in coverage at each entry point.** Every alarm in the reference files observes
the workload from the inside. A workload can look healthy on every infrastructure metric while being
unreachable to customers. For each entry point, check whether a CloudWatch Synthetics canary
(`synthetics:DescribeCanaries`) or a Route 53 health check (`route53:ListHealthChecks`) exists, and
report the absence of any end-to-end availability signal as a gap. Follow Step D2 of
[references/architecture-patterns.md](references/architecture-patterns.md), including its caveats —
this is judgment rather than an AWS published recommendation, and creating a canary carries cost.

**4f. Note what this skill does not assess.** State these boundaries in the report so the operator
does not assume they were checked:

- **CloudWatch metric and composite alarms only.** Application Signals SLOs are not assessed.
- **Static thresholds only.** For workloads with strong seasonality, say that anomaly detection
  alarms may suit better than the static thresholds recommended here.
- **Alarm cost is not modelled.** On a large workload, flag that the recommended volume should be
  reviewed against the per-alarm charge before deploying everything.

## Step 5: Resolve thresholds

For every `missing` item, resolve a threshold using the two-track model in
[references/threshold-tuning.md](references/threshold-tuning.md):

1. Use the AWS published value where one exists.
2. Otherwise use AWS's documented derivation rule where one exists, reading configured values from
   the API — a Lambda timeout, an ASG desired capacity, a concurrency quota.
3. Otherwise derive from 14–30 days of metric history, matching the recommended statistic.
4. Otherwise report that the threshold cannot be determined and why.

Carry the published period, datapoints to alarm, and evaluation periods unless you have a stated
reason to deviate. Set `TreatMissingData` deliberately using the decision table — several metrics
are absent rather than zero when idle, and the wrong setting here creates either false alarms or
silent blindness.

## Step 6: Produce the report

When you are ready to write the report, load
[assets/report-template.md](assets/report-template.md) and fill it section by section. It defines
the ten sections (0 through 9), the fields every gap entry must carry, and the finding order.
Do not load it before this step — nothing earlier in the review needs it.

**Never pause the review to ask the operator anything. Finish it, then put the question in
section 9.** This holds at every point in the procedure, not only at the end, and it holds no
matter how important the thing you found. Three situations reliably tempt an agent to stop and
ask, and the answer is the same in each:

| Temptation | What to do instead |
|---|---|
| "Before I go on, how should I identify the resources?" | Resolve the name yourself per Step 1. Ask only in section 9, only if nothing matched. |
| "I found something serious mid-review (a missing table, a stopped fleet). Investigate it, or finish the report?" | Finish the report. The finding goes in section 1 as the lead item and in section 7 as a prerequisite; the follow-up investigation goes in section 9 as a next step. The operator asked for a review and can start an investigation from it. |
| "Report done. Want me to go further / generate the rest?" | There is no "rest": section 8 holds every definition. Put follow-up ideas in section 9 as next steps the operator can start, not as offers ("If you'd like, I can..."), and end the turn. |

A question mid-turn ends the turn. The operator receives the question and none of the review, and
the final response — the only thing many surfaces show — is empty. Ending on a question after the
review has the same effect on the final response. Section 9 exists precisely so that every
question you have still gets asked, in the operator's next message, without costing them the
report. **Announcing the next step has the same effect as asking.** A message that ends with "let
me pull the remaining reference files" or "next I will check the metrics" ends the turn there, and
the operator receives that sentence instead of a review. Make the call instead of describing it;
the only message that ends the turn is the report.

**Copy the template's heading skeleton into your reply before filling anything** — the eleven
lines from `# CloudWatch Alarm Coverage Review` through `## 9. Open questions and next steps`,
text unchanged. Do not substitute your own headings, however apt, and do not add, merge, or rename
`##` sections; sub-headings inside a section are fine. The numbers and titles are how the operator,
and anything reading the report programmatically, find each section.

**If, despite the instruction above, discovery or analysis ran in a sub-agent, present its report
in full.** Paste the filled template it returns as your final message. Do not re-summarise it — a
summary is what gets read, and it drops the fields that make the review checkable.

Four rules from the template that are worth restating because they are the ones most often
skipped:

- **The report is the deliverable, and it goes in the final response.** Present the filled
  template in full as your answer to the operator. Do not replace it with a conversational
  summary, and do not put one above it: the final message starts with the skeleton's title line,
  and the summary is section 1. Working notes about what you checked belong nowhere in it. A summary
  that drops the scope statement, the priority tier on each finding, the `TreatMissingData`
  setting on each alarm, the provenance labels, or the suppression table strips out exactly the
  parts that make the review trustworthy. Every gap entry carries every field in the template's
  section 3 table; if you find yourself writing "threshold derived, confirm before use" without
  the statistic, period, and `TreatMissingData` beside it, the entry is incomplete.
- **Lead with the scope statement (section 0), even when the finding is "no gaps" or "no
  resources found".** Those are exactly the results that are unsafe to read without knowing what
  was scanned.
- **Keep provenance visible throughout.** The operator should be able to tell at a glance which
  thresholds came from AWS and which you derived.
- **The section headings are the report's contract.** A final message without headings 0 through 8
  is a summary, not the report, however thorough it reads.

## Step 7: Validate the report before presenting it

Do not present the draft yet. Re-read it against the API responses from this run and correct
anything that fails a check below. Present the report only when every check passes.

**Counts and identifiers — re-read them from the responses, not from your draft.**

- [ ] Every resource, alarm, and gap count in the report matches the API response it came from.
      Metric alarm and composite alarm counts are stated separately.
- [ ] Every resource name, ARN, metric name, and dimension value is copied exactly from a response
      in this run. Dimension names are case-sensitive; a wrong case produces an alarm permanently
      in `INSUFFICIENT_DATA`.
- [ ] Every recommended metric is one the resource actually publishes for that namespace, per the
      reference file it came from — not a metric from a neighbouring service or API type.

**Completeness — check that nothing fell through.**

- [ ] Section 0 is present and states Region, scoping method and value, timestamp, and exclusions.
- [ ] Every resource in scope appears with exactly one classification, or as `unresolved` with a
      reason. Count them: resources in scope equals classified plus unresolved.
- [ ] Every suppression names the rule that caused it and is labelled AWS-stated or judgment.
- [ ] Every `blocked_prerequisite` item appears in section 7 with the alarms it would unlock.

**Thresholds — check the two tracks stayed separate.**

- [ ] Every threshold is labelled published or derived. No threshold is unlabelled.
- [ ] Every derived threshold shows its basis and is marked *confirm before use*. No derived value
      is presented as an AWS recommendation.
- [ ] No threshold was invented. Where neither track produced a value, the item says the threshold
      cannot be determined and why.
- [ ] No alarm pairs `GreaterThanOrEqualToThreshold` with a threshold of 0. That is true of every
      datapoint; "greater than zero" under a GTE operator means a threshold of at least 1.

**Delivery — check the operator will actually receive the report.**

- [ ] The final message is the report itself, starting at the title line, with the template's
      eleven skeleton headings present with their text unchanged — not a summary, not working notes
      above the title, not your own heading scheme, and not the template's numbers over your own
      titles.
- [ ] You did not stop to ask the operator anything during the review, and the final message ends
      with section 9. No line in it — last line included — is a question to the operator, an offer
      to produce more ("If you'd like, I can..."), or a request for direction.
- [ ] Section 8 contains a definition for every recommended alarm and every composite in section
      4 — not a sample with the rest offered on request, and not a sentence describing how the
      composites would be written.

**Boundaries — check the review stayed inside them.**

- [ ] The journal of this run contains no call to `PutMetricAlarm`, `PutCompositeAlarm`,
      `DeleteAlarms`, `SetAlarmState`, `EnableAlarmActions`, `DisableAlarmActions`, or
      `DetectStackDrift`. If it does, say so at the top of the report; do not hide it.
- [ ] Section 8 is headed by the statement that the definitions require operator review and that
      this review deployed nothing.
- [ ] The architecture in section 2 is stated plainly enough that the operator can correct it, and
      any premise from the operator's request that inspection contradicted is called out as a
      correction, not silently adopted or silently dropped.

If a check fails, fix the report and run the checklist again from the top. A report that fails one
of these checks and is presented anyway costs more trust than a late report.

## Common failure modes to avoid

| Failure | Why it matters |
|---|---|
| Recommending an alarm AWS explicitly advises against | Undermines the whole report. Check the suppression tables. |
| Recommending a metric the resource does not publish | Produces an alarm permanently in `INSUFFICIENT_DATA` — the appearance of coverage with none of the substance. |
| Presenting a derived threshold as an AWS recommendation | Misrepresents authority. Keep the two tracks labelled. |
| Inventing a threshold when history is insufficient | Produces a blind or noisy alarm and costs trust in every other finding. |
| Recommending only load-balancer-level alarms for a multi-service workload | Tells the operator something is wrong but not which service. |
| Treating the table-dimensioned DynamoDB throttle metric as covering GSIs | A GSI has separate capacity; its throttling does not appear there. |
| Copying the ALB target-health statistic onto an NLB | AWS's guidance for the two uses inverted statistics. |
| Silently dropping non-production resources | Report the reduced treatment as a deliberate decision. |
| Assuming every ALB metric is absent when idle | ALB metrics fall into three reporting classes. Health metrics publish whenever targets are registered, so `notBreaching` on those hides real capacity loss. |
| Reporting "no Route 53 or CloudFront gaps" from a run outside `us-east-1` | Those metrics do not exist outside `us-east-1`. Absence of findings is a scoping limit, not a clean result. |
| Using 20,000 as the SQS FIFO in-flight ceiling | The recommended alarms page says 20,000 but the SQS quotas pages say 120,000 and are authoritative. 20,000 sets the threshold roughly six times too low. |
| Leading with the most interesting finding and dropping the scope statement | An operator cannot tell a genuinely clean result from a mis-scoped one. Lead with scope, then the finding. |
| Stating a resource or alarm count from memory instead of from the API response | A count is the one number operators quote to others; an off-by-one discredits the rest of the report. Re-read it from the response before writing it. |
| Calling `DetectStackDrift` to investigate drift | It starts a drift-detection operation, which is a write. Read `DescribeStackResourceDrifts`, or diff declared resources against live service APIs. |
| Reviewing only infrastructure metrics at an entry point | A workload can pass every internal metric while being unreachable to customers. Check for a canary or health check. |
| Dropping an alarm recommendation because the metric is absent | Absence from an idle, empty, or stopped resource means the resource state is the finding. Only drop when a **feature** is disabled. |
| Emitting a `GroupInServiceCapacity` threshold of 0 for a scaled-to-zero ASG | The alarm can never fire. Report the group as scaled to zero instead. |
| Writing `Threshold: 0` under a `GreaterThanOrEqualToThreshold` operator | The alarm fires on every datapoint, so it is in ALARM whenever the resource is used. "Greater than zero" under GTE means at least 1; Lambda `Throttles` is the usual victim. |
| Recommending DynamoDB provisioned-capacity alarms on an on-demand table | The metric sits near zero permanently — coverage in appearance only. |
| Flagging a null `DatapointsToAlarm` as configuration drift | Null means it equals `EvaluationPeriods`. Comparing naively flags every such alarm spuriously. |
| Reporting `StatusCheckFailed` as missing when a `_System` alarm exists | That is partial coverage. Say which checks are covered and which are not. |
| Ending the turn with "how should I identify the resources?" when the request names the workload | The stack or tag is usually one list call away. Resolve the name first; ask only when nothing matches. |
| Answering with a conversational summary instead of the report | The summary is what gets read, and it drops the fields — scope, tier, `TreatMissingData`, provenance — that make the review checkable. |
