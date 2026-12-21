# Architecture-Aware Alarm Recommendation

A per-resource checklist produces a long, flat list where an unalarmed development queue looks the
same as an unalarmed payment API, and where three alarms fire for one failure. This file is how
you turn a resource inventory into recommendations that reflect how the workload is actually
wired.

Four things change once you know the topology:

1. **Some recommended alarms should be suppressed** because something upstream or automatic
   already covers the failure.
2. **Severity follows position in the request path**, not resource type.
3. **The customer-facing entry point deserves a composite alarm**, so one failure produces one
   signal instead of one per tier.
4. **Non-production resources warrant different treatment** from production.

**Provenance is labelled throughout.** Rules marked **AWS-stated** come from AWS documentation and
you can present them as such. Rules marked **judgment** are engineering reasoning — sound, but
present them as recommendations the operator should sanity-check, not as AWS guidance.

---

## Step A — Build the topology

Resource discovery gives you nodes. These calls give you edges. Only follow the ones relevant to
what you actually found.

| Edge to resolve | Call |
|---|---|
| Workload membership | `tag:GetResources` with the operator's tag filter |
| Load balancer → target groups | `elasticloadbalancing:DescribeTargetGroups` (filter by `LoadBalancerArn`) |
| Target group → targets and type | `elasticloadbalancing:DescribeTargetHealth`, plus `TargetType` from the target group (`instance`, `ip`, `lambda`, `alb`) |
| Load balancer → routing and certificates | `elasticloadbalancing:DescribeListeners`, `elasticloadbalancing:DescribeRules` |
| ECS service → target group | `ecs:DescribeServices` → `loadBalancers[].targetGroupArn` |
| ECS service → launch type and capacity providers | `ecs:DescribeServices`, `ecs:DescribeClusters`, `ecs:DescribeCapacityProviders` |
| Auto Scaling group → instances, target groups, health check type | `autoscaling:DescribeAutoScalingGroups` |
| Lambda → event sources | `lambda:ListEventSourceMappings` (SQS, Kinesis, DynamoDB Streams) |
| Lambda → timeout, memory, VPC | `lambda:GetFunctionConfiguration` |
| API Gateway → backend integration | `apigateway:GET` (`GetIntegration`) (REST), `apigateway:GET` (API Gateway V2 `GetIntegrations`) (HTTP, WebSocket) |
| CloudFront → origins | `cloudfront:GetDistributionConfig` → `Origins` |
| Route 53 → alias targets | `route53:ListResourceRecordSets` |
| SNS topic → subscriber protocols | `sns:ListSubscriptionsByTopic` |
| SQS queue → DLQ, FIFO status | `sqs:GetQueueAttributes` (`RedrivePolicy`, `FifoQueue`) |
| EventBridge rule → targets | `events:ListRules`, `events:ListTargetsByRule` |
| Step Functions → task resources | `states:DescribeStateMachine` (the definition names its integrations) |
| RDS → engine, Multi-AZ, storage auto scaling, serverless | `rds:DescribeDBInstances`, `rds:DescribeDBClusters` |
| DynamoDB → GSIs, streams, global tables | `dynamodb:DescribeTable` |

**Do not stall on an incomplete graph.** Partial topology still beats none. If an edge cannot be
resolved — a target IP that maps to nothing you discovered, an integration pointing outside the
tag scope — record it as unresolved and continue. Say which edges you could not resolve in the
output, because an unresolved edge may itself be the finding.

---

## Step B — Classify each resource by position

| Tier | Meaning | Examples |
|---|---|---|
| **Entry point** | First AWS resource a customer request touches | CloudFront distribution, public ALB, API Gateway stage, Route 53 health-checked endpoint |
| **Request-path compute** | Serves customer requests synchronously | ECS service behind a target group, Lambda behind API Gateway, EC2 in an ASG behind an ALB |
| **Request-path data** | Read or written during a customer request | RDS instance an app tier connects to, DynamoDB table, ElastiCache cluster |
| **Async pipeline** | Processes work after the response is returned | SQS queue, SNS topic, EventBridge rule, Step Functions state machine, Lambda on an event source mapping |
| **Shared infrastructure** | Supports many components, often invisible until it fails | NAT gateway, ACM certificate, Site-to-Site VPN, PrivateLink endpoint |
| **Unattached** | Discovered but no resolvable edge | Queue with no consumer, target group with no targets, table nothing references |

**Unattached resources are a finding, not a gap.** A queue with no consumer or a target group with
no registered targets may be abandoned. Recommending alarms on abandoned resources adds cost and
noise. Report them separately and ask before recommending coverage.

---

## Step C — Suppress redundant recommendations

This is the step that most changes the output. Each rule below removes a recommendation that a
flat checklist would have produced.

### AWS-stated suppressions

| Condition | Suppress | Why |
|---|---|---|
| ECS cluster with EC2 capacity provider managed scaling on, or Fargate associated with capacity providers | `CPUReservation`, `MemoryReservation` | AWS states these are not recommended — capacity is managed automatically |
| RDS instance with storage auto scaling enabled | `FreeStorageSpace` | AWS states this is not recommended; storage grows on its own |
| RDS instance class changes frequently | `DatabaseConnections` | AWS states this is not recommended; changing class changes the connection ceiling |
| Aurora, any engine | `EBSIOBalance%` | AWS states not recommended for Aurora |
| Aurora PostgreSQL | `EBSByteBalance%` | AWS states not recommended for Aurora PostgreSQL |
| Serverless DB instance | `DBLoad` | AWS states not applicable |
| Aurora Serverless v2 or higher | `FreeLocalStorage` | AWS scopes this to non-Serverless-v2 Aurora |
| Site-to-Site VPN with one tunnel | `TunnelState` (both variants) | AWS states the alarm is **always** in ALARM on single-tunnel VPNs |
| API without predictable, consistent traffic | API Gateway `Count`, `MessageCount` | AWS states traffic-drop alarms are not recommended for such APIs |
| HTTP API already alarmed on `Latency` | `IntegrationLatency` | AWS marks it optional for HTTP APIs, since `Latency` recommendations exist |
| Every EventBridge Scheduler schedule has a working DLQ | `InvocationDroppedCount` | AWS states dropped invocations land in the DLQ, making the alarm unnecessary |
| DynamoDB table uses `PAY_PER_REQUEST` billing | `AccountProvisionedRead/WriteCapacityUtilization` | No provisioned capacity exists to utilise; the metric sits near zero permanently |
| Kinesis stream uses on-demand capacity mode | `WriteProvisionedThroughputExceeded` | AWS scopes the alarm to provisioned-mode streams, where shard count sets the ceiling |
| Container Insights not enabled on an EKS cluster | All `ContainerInsights` alarms | The metrics are not published; the alarm would sit in `INSUFFICIENT_DATA` |
| No CloudWatch request metrics filter on an S3 bucket | `4xxErrors`, `5xxErrors` | The `FilterId` dimension requires a configured filter |
| Detailed metrics not enabled on an API Gateway stage | Resource/Method/Route-dimensioned variants | Those dimensions are not published |
| Target group `TargetType` is `lambda` | ALB `TargetConnectionErrorCount`, `TargetTLSNegotiationErrorCount` | Docs state these do not apply to Lambda targets |

### Judgment-based suppressions

Present these as reasoning, not as AWS guidance.

**EC2 instance in an Auto Scaling group with EC2 health checks.** The group replaces instances that
fail health checks, so a per-instance `StatusCheckFailed` page asks a human to respond to something
already being handled. Recommend `GroupInServiceCapacity` on the group as the alarm that pages —
it catches the case that actually needs a human, where replacement is failing or too slow — and
treat per-instance status checks as diagnostic rather than paging. If the group's health check type
is `ELB` rather than `EC2`, target health at the load balancer is the more direct signal.

**Application tier behind a load balancer.** Target health and target 5xx at the load balancer
already tell you the tier cannot serve requests. Per-task or per-instance CPU and memory alarms
explain *why* but duplicate the *what*. Recommend the load balancer alarms as paging signals and
the resource utilisation alarms as diagnostic context, and say which is which in the output.

**Async consumer with a dead-letter queue.** When a DLQ is configured, alarm on DLQ depth as the
actionable signal rather than on every consumer error. Transient errors that succeed on retry are
expected; a message reaching the DLQ means retries are exhausted and work is stalled. Without a
DLQ, the consumer error metric is all you have, so it becomes the primary alarm.

**Layered edge — CloudFront in front of an ALB.** Both will show errors for the same customer-facing
failure. Recommend both, because they distinguish edge problems from origin problems, but combine
them so one incident produces one page. See Step D.

---

## Step D — Composite alarm at the entry point

For each entry point, recommend one composite alarm that combines the tier-level alarms along its
request path with `OR`, and route notifications from the composite rather than from each child.
Children stay in place for diagnosis; only the composite pages.

Worked example for a public ALB fronting an ECS service backed by RDS:

```
Composite: checkout-service-customer-impact
  ALARM when ANY of:
    - ALB HealthyHostCount below required minimum        (no capacity to serve)
    - ALB HTTPCode_ELB_5XX_Count above normal            (load balancer cannot route)
    - ALB HTTPCode_Target_5XX_Count above normal         (application failing)
    - ALB TargetResponseTime percentile above SLA         (application too slow)
```

The RDS and ECS utilisation alarms are deliberately **not** children. They are causes, not customer
impact, and including them makes the composite fire for conditions the customer never sees.

Two reasons this matters beyond noise reduction. It gives the operator a single alarm whose meaning
is "customers are affected", which is what an on-call rotation should be woken for. And it makes
the child alarms safe to tune aggressively for early warning, because they no longer page directly.

Composite alarms are created with `cloudwatch:PutCompositeAlarm`. See
[Combining alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Create_Composite_Alarm.html).

---

## Step D2 — Check for outside-in coverage at entry points

Every alarm in the service reference files observes the workload **from the inside**, using metrics
AWS emits about your resources. That leaves a real blind spot: a workload can look healthy on every
infrastructure metric while being unreachable or broken from a customer's perspective. DNS
misconfiguration, an expired certificate on a path you did not check, a WAF rule blocking real
traffic, a CDN behaviour misroute, or an application returning HTTP 200 with a broken page all fit
that description.

For each **entry point** identified in Step B, check whether any outside-in signal exists:

| Signal | How to detect it | Namespace and metrics |
|---|---|---|
| CloudWatch Synthetics canary | `synthetics:DescribeCanaries` | `CloudWatchSynthetics` — `SuccessPercent`, `Failed`, `Duration`, dimensioned on `CanaryName` |
| Route 53 health check | `route53:ListHealthChecks` | `AWS/Route53` — `HealthCheckStatus`, dimensioned on `HealthCheckId` |

**If an entry point has neither, report it as a coverage gap.** Phrase it as the absence of
end-to-end availability monitoring rather than as a missing alarm on a specific metric, because the
remediation is to create a canary or health check first — the alarm follows from that.

Two caveats to state honestly when you report this:

- **This is judgment, not an AWS published recommendation.** AWS does not include Synthetics in its
  recommended alarms list. The reasoning is that a Prevention review which only examines
  infrastructure metrics cannot answer "would we know if customers could not reach this", and that
  question is the whole point of reviewing an entry point.
- **Creating a canary has cost and maintenance implications**, and it is a larger change than adding
  an alarm. Present it as a recommendation to consider rather than a gap to close immediately.

Where a canary already exists, treat an unalarmed canary the same as any other unalarmed resource:
`SuccessPercent` below the workload's availability target is the usual signal, with the threshold
derived from that target rather than from a generic default.

**Route 53 health checks are the lighter-weight option** and are already covered by a published AWS
recommendation (`HealthCheckStatus`). For a workload with no outside-in coverage at all, a health
check plus its published alarm is the smaller first step; a canary is the fuller answer when the
entry point serves a multi-step user journey rather than a single endpoint.

---

## Step E — Classify the environment

Production and non-production should not get the same recommendations. Determine which you are
looking at, in this order:

1. **Tags** — `Environment`, `env`, `Stage`, `stage`. Most reliable when present.
2. **Resource naming** — segments like `prod`, `production`, `prd` versus `dev`, `test`, `staging`,
   `qa`, `sandbox`. Weaker; a name containing `prod` may be a product name.
3. **Configuration signals** — Multi-AZ RDS, deletion protection, multiple AZs in an ASG, and
   provisioned concurrency all suggest production.

If you cannot determine the environment, **treat the resource as production** and say that you
assumed so. Under-alarming production is a worse error than over-alarming a test environment.

For non-production, recommend the availability and error alarms but say that paging thresholds and
notification routing should differ. Do not silently drop coverage — report it as a deliberate
reduction with the reasoning visible.

---

## Step F — Prioritise

Order findings by consequence, not by service or alphabetically.

| Priority | Criteria |
|---|---|
| **P1** | Unalarmed entry point in production. No detection of customer-visible failure. |
| **P2** | Unalarmed request-path component in production, or a shared dependency whose failure affects multiple components: NAT gateway, ACM certificate nearing expiry, single-AZ database. |
| **P3** | Unalarmed async pipeline in production. Work stalls without customer-visible errors, so absence of alarms means silent backlog. |
| **P4** | Misconfigured existing alarm: correct metric, wrong statistic, period, or `TreatMissingData`. |
| **P5** | Non-production gaps, and unattached resources pending confirmation they are still in use. |

**Two things belong higher than a flat model puts them.** An ACM certificate near expiry takes down
TLS for everything behind it, and it is a one-alarm, low-cost fix — treat expiry inside the alarm
window as P1 regardless of tier. And an async pipeline with no alarms fails silently by design;
that invisibility is what makes it P3 rather than P5.

---

## Pattern playbooks

Shortcuts once you recognise the shape. Always verify against discovered resources rather than
assuming the pattern holds.

### Public three-tier web application

`Route 53 → CloudFront → ALB → ECS or EC2/ASG → RDS`, often with ElastiCache and S3.

Coverage that matters, in order: ALB target health and 5xx split by origin; TLS certificate expiry
on the listener; RDS availability and connection saturation; NAT gateway port allocation if the app
tier makes outbound calls; CloudFront origin latency and 5xx rate.

The gap most often found: everything alarmed on CPU, nothing alarmed on target health or the
`ELB` versus `Target` 5xx distinction. CPU alarms fire after customers are already affected.

### Serverless API

`API Gateway → Lambda → DynamoDB`, often with SQS for async work.

Coverage that matters: API Gateway 5xx and latency at the stage; Lambda `Errors`, `Throttles`, and
`Duration` — with the duration threshold below the configured timeout; account-level Lambda
concurrency once; DynamoDB throttling on the table **and every GSI**; Lambda Insights
`memory_utilization` if enabled.

Two gaps recur. GSI throttling goes unmonitored because the table-dimensioned metric does not cover
it. And memory exhaustion is invisible without Lambda Insights, because an out-of-memory kill
produces no exception — the log just stops.

### Event-driven asynchronous pipeline

`EventBridge or SNS → SQS → Lambda → data store`, with DLQs at each stage.

Coverage that matters: queue depth and oldest-message age on every queue; depth on every DLQ; SNS
delivery failures, with the threshold depending on subscriber protocol; consumer `Errors` and
`Throttles`; Step Functions `ExecutionsFailed` and `ExecutionsTimedOut` separately.

The defining risk is silence. These components rarely return an error to a caller, so with no
alarms the first symptom is a downstream data problem hours later. DLQ depth alarms are the
highest-value single addition.

### Containerised microservices

`ALB → multiple ECS or EKS services → shared data stores`.

Coverage that matters: per-service target health and 5xx at each target group, not just at the load
balancer; per-service task-level utilisation as diagnostic context; cluster capacity only where
capacity providers are not managing it; shared data store saturation.

Load-balancer-level alarms alone tell you something is wrong but not which service. Per-target-group
alarms localise it, which is what makes them worth the extra alarm cost here.

---

## Sources

- [Using Amazon CloudWatch alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html)
- [Creating a composite alarm](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Create_Composite_Alarm.html)
- [Configuring how CloudWatch alarms treat missing data](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html)
- [Health checks for instances in an Auto Scaling group](https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-health-checks.html)
- [Amazon ECS capacity providers](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/cluster-capacity-providers.html)
