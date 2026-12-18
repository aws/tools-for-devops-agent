---
name: aws-performance-efficiency-review
description: Cross-service performance analysis of an AWS application against the Performance Efficiency pillar of the AWS Well-Architected Framework. Use this skill when a user asks for a performance review, asks why an application is slow, where the latency comes from, what the bottleneck is, whether resources are right-sized or will scale for a peak, or whether slow model calls (Bedrock, SageMaker AI) are the model's fault or a quota. Also use it in an investigation when the symptom is high latency, rising p99, timeouts, throttling, retries, backlog, or saturated CPU, memory, IOPS, connections, concurrency or token quota. Finds the constraining resource with USE and RED and returns ranked fixes mapped to Well-Architected best practices. Covers Lambda, ECS, EKS, EC2, EBS, RDS, Aurora, DynamoDB, ElastiCache, SQS, ALB, API Gateway, Bedrock, SageMaker AI, AgentCore and GPU clusters. Triggers on "performance review", "why is it slow", "bottleneck", "backlog", "p99", "is Bedrock the problem".
metadata:
  author: kshtepa
  version: "1.1.0"
  summary: "Finds where an AWS application spends its time and which resource limits it, then ranks fixes against the Well-Architected Performance Efficiency pillar. Read-only."
  aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"
  aws-devops-agent-skills.aws-services: "Amazon CloudWatch, AWS X-Ray, Amazon EC2, Amazon ECS, Amazon EKS, Amazon RDS, AWS Service Quotas, Amazon Bedrock, Amazon Bedrock AgentCore, Amazon SageMaker AI"
  aws-devops-agent-skills.technical-domains: "Capacity Planning, Observability, Databases"
---

# AWS Performance Efficiency Review

Find where an application spends its time, which resource limits it, and what to change. Every conclusion cites the metric, the resource, the window and the value that supports it.

Native AWS read APIs only: CloudWatch, CloudWatch Logs, X-Ray, Application Signals, Compute Optimizer, Trusted Advisor, Well-Architected optimization, Database Insights (`pi` API) and the describe APIs of the services on the path. Read-only: recommend changes, never apply them.

## Instructions

Copy this checklist into your working notes and tick each step as it is done. Each step depends on the one before it; the sections below give the detail.

- [ ] Step 0: Intake (chat only): ask for target, peak and constraints if they are missing, then wait
- [ ] Step 1: Scope and target: entry point, goal, window, baseline, target
- [ ] Step 2: Map the path from the entry point to the deepest dependency
- [ ] Step 3: Measure each hop (RED) and pick the suspect hop
- [ ] Step 4: Find why (USE, breakdown, twin, callers, changes, differential, Trusted Advisor gate)
- [ ] Step 5: Run the service deep checks that apply to the suspect
- [ ] Step 6: Right-size with Compute Optimizer or the workload's own metrics
- [ ] Step 7: Map every finding to a Well-Architected PERF ID
- [ ] Step 8: Write the report from the template, then run the reconcile and hygiene checks

Read the top gotchas and the evidence rules before Step 1. When you delegate, copy the delegation block into the task text.

## Step 0: Intake (chat only, first action)

Do this before anything else, before delegating to a sub-agent and before investigating. It applies to every new chat question, including a follow-up asked in the same conversation as an earlier investigation.

1. Do one quick read of what you can discover yourself (an Application Signals SLO, existing alarms). Never ask for topology, metrics or configuration you can read.
2. If the request still lacks any of these, ask at most three short numbered questions in ONE message, then end the turn and wait:
   - the performance target (an SLO, a p99, a throughput or a queue-age objective);
   - the expected peak or growth (for any sizing or scale question);
   - the constraints (a cost ceiling, what cannot change, a change freeze).
3. Use the answers as inputs: size against the target with explicit arithmetic (Little's law: required concurrency = rate x per-request duration), add headroom for stated growth, keep every recommendation inside the constraints and flag any that would break one.

Skip intake when the request already states all three. If the user declines or says to continue, or no human is in the loop, proceed with defaults in an Assumptions line and never ask twice. In an investigation (Incident RCA) never ask; use defaults and list them in an Assumptions line.

## Top gotchas

Read these before Step 1.

1. **Rank the fix above capacity, and keep masking fixes separate.** The change that removes the Confirmed cause ranks first; masking fixes rank below it, labelled masking, and are never bundled with it.
2. **Retry amplification before capacity, proven by magnitude.** Compare originating requests with the dependency's Invocations plus Throttles; a ratio above 1 is not proof of retry amplification without the magnitude test; once proven, a caller client timeout sized from the dependency p99 is the fix, not masking.
3. **Use the control twin.** Comparing with a twin that runs the same code is mandatory; a healthy twin with the same request shape rules out the code, payload and dependency.
4. **Lambda memory is the CPU setting.** Read Lambda `MemorySize` (with the `REPORT` line as fallback) before judging CPU; low memory use is not headroom on a CPU-bound function.
5. **Magnitude with arithmetic.** A Confirmed cause must account for the measured symptom in numbers, and a predicted gain counts only once measured after the change.
6. **Rule changes out by timing, scope and history.** A change shared by healthy and degraded peers is ruled out by scope as the sole cause, earlier recurrence by history; never invent change history.
7. **Cold starts by magnitude.** Lambda `Duration` excludes init, so rule cold starts in or out by init share against caller-observed latency, never by `Duration`.
8. **No cache from a field name.** Make no cache claim from a field name; without a cache in configuration or code, the claim is Unconfirmed.
9. **Failed read means Likely.** A cause resting on a failed read stays Likely, not Confirmed, until a fallback source supplies the fact.
10. **Stay in scope.** Stay in the named account and Region (or where the entry point is), and never sweep Regions or probe off-path accounts.
11. **Re-baseline on the current regime.** If rate, request shape or configuration changed inside the history, re-baseline on the current regime before comparing or sizing.
12. **Check downstream before raising a consumer cap.** A higher consumer cap raises the downstream call rate, so check that capacity first.
13. **Never rank cutting business load as a fix.** Lowering the producer rate or dropping work is never a ranked fix; removing an artificial cap outranks it.
14. **Targets met and growth flat means change nothing.** Do not offer a capacity, concurrency, limit, timeout or consumer-count change, even as optional; say which measured value would justify one (Step 8).
15. **Hygiene.** No account IDs, ARNs, IP addresses, role or principal names anywhere in the answer, findings, finding descriptions, investigation summary or commands.

Full rule and worked arithmetic for each gotcha: `references/diagnosis-rules.md`, sections "Masking fixes" (1), "Retry amplification" (2), "Control twin" (3), "Lambda memory and CPU" (4, with `references/hidden-limits.md`, "Lambda memory sets CPU share"), "Magnitude check" (5), "Ruling a change in or out" (6), "Cold starts" (7), "Caches and field names" (8), "Failed calls" (9), "Bounded effort" (10), "Baselines and regime changes" (11) and "Capacity and load" (12, 13); the Healthy rule (14) and hygiene (15) are in `references/report-and-delegation.md`, "Targets first" and "Report hygiene".

## Evidence rules

- Percentiles (p50, p90, p99), never averages alone. Compare like with like: same percentile, same period, matched rate.
- A finding states metric, dimension, statistic, window, value with unit, and the threshold it crossed. Confirm units and compute utilization against the real limit (`references/metrics-by-service.md`).
- Label every cause **Confirmed** (two independent signals, onset and magnitude match), **Likely** (one signal, or a failed read) or **Unconfirmed** (never listed as a cause). One label per cause, used everywhere.
- **Read the value before Confirmed.** When a cause names a setting, limit or size, Confirmed needs its current value read in this run with the service's describe or get call on the resource's own configuration, and on the twin's when a twin exists; cite the reads. Whatever named it first (a flag, a change record, a past recommendation, memory, a log line) only shows where to look and is not a signal. Without these reads, or if one fails, the label is at most Likely and the report names the missing or failed call.
- Separate the bottleneck from its symptoms. A pool or concurrency limit at its maximum behind a slow dependency is a consequence (in-flight = rate x latency) unless it saturated first.
- Cite the call. Every number in Findings carries the metric or field name and the API call or query that returned it. A value read once in this run may be carried across sections unchanged; re-read when a value contradicts an earlier one, and never take a value from memory, another run or a different window (`references/diagnosis-rules.md`, Cite the call).
- Missing telemetry is a finding. For a failed call, report the error class, retry once if on-path, name the missing permission for access denied, and use a fallback. Every source on the request path that could not be read (capability off, call denied, namespace empty) is a telemetry gap; the report's Telemetry gaps section lists per gap the capability to enable, what the review could then measure (a concrete metric), the cost direction with the pricing page link (never a price), and the change needed to enable it and for the agent to read it (`references/telemetry-sources.md`).
- Give each recommendation a cost direction (saves, neutral, adds cost) and say when a performance fix raises cost.
- Keep API calls bounded: one `GetMetricData` call per resource with all its metrics. Stop expanding once the bottleneck is Confirmed and end-to-end time is accounted for.

## Step 1: Scope and target

1. **Entry point.** Resolve it through the Agent Space topology, or the account and Region the user named. It may be a load balancer, an API, a queue, a stream, a schedule or a batch job. Map upstream and downstream neighbours of any single named resource.
2. **Goal.** Investigation (something got slow) or review (efficiency, scale).
3. **Window.** Investigation: 1 hour before onset to now, plus the same window 7 days earlier. Review: 14 days. Keep incident and baseline values separate. For a time-of-day complaint, compare the same hours on at least two days and busy against quiet hours, with rate and request shape per period. The quiet window has real traffic and is not a backlog drain; give one row per member per window with the same duration percentile and the saturating resource's utilization in its unit (for example MiB/s against the provisioned MiB/s), each with its source call. Read `references/logs-and-statistics.md` (Windows and baselines) when choosing a baseline or when the regime changed.
4. **Target.** From intake or an Application Signals SLO; otherwise the baseline, and say no objective was defined. Read `references/logs-and-statistics.md` (Targets, SLOs and error budgets) when an SLO or end-to-end target exists.

## Step 2: Map the path

Build the ordered hops from the entry point to the deepest dependency:

1. Agent Space topology.
2. `application-signals.ListServices` and `ListServiceDependencies`, then `xray.GetServiceGraph` for per-edge latency and errors.
3. Without either, infer from configuration: target groups, services behind them, security group references, endpoint environment variables, event source mappings, database and cache endpoints. Mark inferred hops unconfirmed.

For async and batch work, map producer, queue or stream, consumers, and what consumers call; list each consumer fleet member. Record each hop's type, Region and how it was discovered. Note peers that run the same code (twins) for Step 4. No traces is a Process and culture finding.

## Step 3: Measure each hop (RED)

One `cloudwatch.GetMetricData` call per hop for rate, errors and duration p50, p90, p99 (metric names in `references/metrics-by-service.md`). Use a period that gives 100 to 1,440 points. Compute each hop's own time, its share of end-to-end p99, its budget share when a target exists, and its change against baseline. Read latency, throughput, errors and utilization on the same window.

For queues and streams, RED is arrival rate, completion rate, backlog and age, and per-message duration from logs; read `references/logs-and-statistics.md` (RED for async and batch workloads, Little's law and flow, Query patterns) when the entry point is not a request.

Exclude one-minute transients at deployments or scaling events from the steady-state peak. The hop with the largest own-time share or regression is the suspect; carry two if close.

## Step 4: Find why (USE, breakdown, differential)

- [ ] 4.1 **Saturation.** For each suspect, check utilization, saturation and errors on CPU, memory, IOPS, network, connections, concurrency and capacity units. Thresholds: `references/bottleneck-patterns.md`; state the one applied. Saturation signals (throttles, queue length, credit balance at zero, connections at maximum, evictions) outrank utilization. Read `references/hidden-limits.md` whenever a resource looks under-used while the symptom persists (burst credits, baselines, per-partition limits, Lambda concurrency and memory-sets-CPU). Always read CPU utilization for every member of the suspect set and for its twin, also when a hidden limit is the likely cause: low CPU beside a saturated disk, queue or quota is reported as waiting on that limit, never as spare capacity, and no downsizing is recommended.
  - **Burstable instance.** Read `CPUCreditBalance` together with `CPUUtilization` for each member, and the credit mode with `ec2:DescribeInstanceCreditSpecifications`. `CPUSurplusCreditBalance` counts surplus credits spent by an `unlimited` instance when its `CPUCreditBalance` is zero; it applies only to `unlimited` instances, so a `standard` instance at zero balance is held at its baseline.
  - **EBS volume suspect.** Compare measured `VolumeReadBytes` plus `VolumeWriteBytes` and read plus write operations with the volume's provisioned throughput and IOPS from its configuration. Rule the instance-level EBS limit in or out with a measured value from what the instance publishes: `InstanceEBSThroughputExceededCheck` and `InstanceEBSIOPSExceededCheck` (0 or 1 per minute), `EBSReadBytes` plus `EBSWriteBytes` (per-instance totals) against the instance's EBS baseline, and `EBSByteBalance%`, which is available only for some `*.4xlarge` instance sizes and smaller that burst to their maximum performance for only 30 minutes at least once every 24 hours.
- [ ] 4.2 **Break down.** Split latency, errors, throughput and utilization by operation, member, Availability Zone, revision and caller. Pick outliers against peers (IQR, MAD, top-contributor share), not a fixed threshold. A passing shallow health check does not prove health. When a member is slow and its health check passes, write that as its own finding with the check path, the slow member's p99 and its peers' p99 from the same call.
- [ ] 4.3 **Twin.** If a twin exists, diff configuration and request shape and compare the same metrics (mandatory; `references/diagnosis-rules.md`, Control twin). A twin or peer is a like-for-like control, never a path member, and its own breaches are never a finding of the reviewed path.
- [ ] 4.4 **Callers.** Before dividing one resource's counts by another's or attributing a dependency's throttles, rejections or latency to a caller (attempts/requests, throttles/invocations, downstream/upstream), state the configuration or trace read that puts both on the same request path (caller environment, event source mapping, target group, trace edge); without it the ratio is not computed and the comparison is listed under Hypotheses as Unconfirmed (`references/diagnosis-rules.md`, Path membership before ratios). Then compare client timeouts with the dependency's p99 at single-attempt load. For any dependency whose throttling or rejection metric is above zero, or whose latency is above baseline, the Hypotheses table has the row `attempts per originating request = (served + rejected or throttled attempts) / originating requests` (for Lambda: `(Invocations + Throttles) / caller requests`) with its window, naming the rejection metric from `references/metrics-by-service.md` or stating "no rejection metric exists for this dependency"; above 1 the caller's timeout and retry policy are the first hypothesis, confirmed only by the magnitude test in `references/diagnosis-rules.md` (Retry amplification), and capacity is masking unless originating demand at one attempt already exceeds capacity. For Lambda, `Throttles` are not counted in `Invocations`, so count both. Size the client timeout from the dependency's single-attempt p99, not its maximum, and name the one layer that keeps retries. For goodput, load shedding, scaling lag and modal paths (cold caches, fallbacks, failover), read `references/bottleneck-patterns.md` (Overload and dependency behaviour).
- [ ] 4.5 **Changes and history.** Read deployments and configuration changes in the window (change history, CloudTrail, ECS deployments, Lambda versions, RDS events). Check the timestamp of every error; errors before the window or the last deployment are historical. Compare the rate with baseline: latency rising with rate is capacity, at flat rate look for a change or a dependency.
- [ ] 4.6 **Differential.** List competing explanations and rule each in or out by timing, scope, history or magnitude. Record symptom and cause onset times. Do the magnitude check with arithmetic. When the arrival rate changed at the onset, the Hypotheses table has a row for the rate rise that computes the new rate at one attempt per request against capacity; if it fits, label the rate rise a trigger, not the cause. Read `references/diagnosis-rules.md` before naming any cause.
- [ ] 4.7 **Trusted Advisor gate.** Decide it here, before you label the cause:
  - the cause is Confirmed from the workload's own metrics: reading Trusted Advisor is optional;
  - no cause is Confirmed yet (only Likely, Unconfirmed or none): you must read Trusted Advisor before you write the report;
  - the question is about right-sizing, under-provisioning or scaling for a peak: you must read Trusted Advisor.

  The read: `trustedadvisor:ListRecommendations` with `pillar=performance`, once with `status=error` and once with `status=warning`, then `GetRecommendation` and `ListRecommendationResources` for each resource on the request path. A flag is a hypothesis: confirm or dismiss it with the workload's own metrics or configuration, never name it the root cause by itself. If the read fails (AccessDenied, a support-plan error, or the product refuses the call), say Trusted Advisor is unavailable, with the error, the three actions (`ListRecommendations`, `GetRecommendation`, `ListRecommendationResources`) and the Business or higher support plan the API requires. Every report carries the Trusted Advisor line (Step 8).

## Step 5: Service deep checks

Run only those that apply to the suspect: databases (Database Insights load by wait and statement through the `pi` API), Lambda (memory, timeout, concurrency, `REPORT` lines, cold starts), other compute scaling, caches and NoSQL, queues and streams, callers and retries, network path, AI and ML workloads (Bedrock model invocation, SageMaker AI endpoints, GPU clusters, AgentCore). Read `references/metrics-by-service.md` (Deep checks by service) for the calls and comparisons.

- **AI and ML hop.** Read the "AI and ML workloads" section of `references/metrics-by-service.md`: token-rate and request-rate quotas are hidden limits, `InvocationThrottles` are excluded from `Invocations`, and when the bottleneck is inside the model, the training job or the agent runtime, name the dedicated skill (`bedrock-operation-review`, `sagemaker-ai-ops-review`, `agentcore-ops-review`, `aiml-gpu-training-cluster-investigation`) as the next step while this review keeps measuring the hop from the caller.
- **Trusted Advisor.** When the Step 4.7 gate requires it, run the read listed there. Off-path flags are reported separately, like Compute Optimizer off-path findings.
- **Well-Architected optimization.** Call `wellarchitected:ListAgentProfiles` in the Region of the Agent Space; for each profile that covers the account, call `ListAgentRecommendations` with `pillar=PERFORMANCE` and `state=OPEN`, then `GetAgentRecommendation` and `ListAgentRecommendationItems` (`type=AWS_RESOURCE`) for recommendations whose resources are on the request path. A recommendation comes from a scheduled configuration scan, not from this window: treat it as a hypothesis to confirm with the workload's own metrics, cite its title, priority and creation date, and report off-path recommendations separately. When no profile exists, or the call returns AccessDenied or a support-plan error, report the source as a telemetry gap; never create or update a profile or a recommendation.

## Step 6: Right-sizing

Call the Compute Optimizer recommendation API for each resource type on the path (EC2, Auto Scaling group, EBS, Lambda, ECS). If a call returns `OptInRequiredException`, report that Compute Optimizer is not opted in as a finding. For RDS and Aurora, right-size from Database Insights load against the vCPU count and the instance's own metrics, and take a Compute Optimizer RDS signal only from a Well-Architected optimization recommendation. Report each `finding` as returned with the top option, its performance risk and projected utilization. Overprovisioned off the hot path is a cost finding; Underprovisioned on the hot path supports the bottleneck. Without memory metrics on EC2, say the recommendation uses CPU and network only. If Compute Optimizer is unavailable for any reason, right-size from the workload's own metrics and say Compute Optimizer was not used and why. A read that the agent refuses as not available in the Agent Space is not retried; report it as unavailable here and continue with the other sources.

## Step 7: Map to Well-Architected

Map every finding to one Performance Efficiency area (performance requirements; compute and hardware; data management; networking and content delivery; monitor, test and improve) and a PERF best-practice ID from `references/well-architected-mapping.md`. Name a design principle in the rationale where it fits. PERF IDs for the patterns this skill covers, so a row never lacks one:

| Pattern | PERF ID |
|---|---|
| Client timeout or retry policy (name REL05-BP05 or REL05-BP03 in the rationale) | PERF01-BP02 |
| No latency objective or SLO defined, no error budget, a target expressed as an average instead of a percentile | PERF01-BP03 |
| Missing or raw-threshold alarms | PERF01-BP04 |
| Missing compute metrics (memory, Container Insights, Lambda Insights) | PERF02-BP02 |
| Burstable credits, Lambda memory as CPU, Compute Optimizer right-sizing, inconsistent sizing of twins | PERF02-BP03 |
| Scaling, desired count, consumer concurrency, a consumer cap below the producer rate | PERF02-BP04 |
| EBS or RDS storage at its IOPS or throughput limit | PERF03-BP02 |
| Database Insights off, no slow query log | PERF03-BP03 |
| Top SQL by load, missing index | PERF03-BP04 |
| Cache missing, low hit ratio, evictions | PERF03-BP05 |
| Uneven target load, a degraded member behind a passing health check | PERF04-BP04 |
| No tracing or per-member breakdown on the hot path | PERF05-BP01 |
| Peak capacity untested, no load test | PERF05-BP02 |

## Step 8: Report

Read `references/report-and-delegation.md` before writing the answer and follow its template. The answer, in chat and in investigations, always has:

1. **Assumptions** line (defaults, or the intake target, peak and constraints).
2. **Targets** table (Targets first), one row per target from intake or the Step 1.4 defaults: Target, Measured value (unit, window), Met (yes or no). Healthy governs the verdict and the cause only. If every row is met, the Verdict is Healthy, the Summary cause line says None, no cause is labelled Confirmed or Likely, and the Summary table has no fix row. Findings and Recommendations may still carry growth-headroom, right-sizing and telemetry rows, each labelled "no current breach"; Recommendations says None only when none of those exist. A met target is met however small the margin: the verdict is never "marginal", "at risk" or "close to the limit", and the answer to "what to change first" is "nothing now". When every target is met and the stated growth is flat, propose no change to capacity, concurrency, a limit, a timeout or a consumer count, not as optional, not as "if you want" and not as "the first change I'd make anyway"; name under Next review the measured value that would justify it. With stated growth, such a change is a growth-headroom row carrying the growth figure. A few throttles, errors or retries inside a met target go under Hypotheses as Unconfirmed with count and window, never Likely or Confirmed and never the reason for a change. A signal the user mentions is tied to a resource by a path-membership read before it is used. A sibling or twin path is never a finding of the reviewed path. Use each target as the user stated it; do not add a second reading of it.
3. **Summary**, always present, also when Healthy: verdict, cause with its label, the Trusted Advisor line, and a top-3 table with Rank, Change, Cost direction, Verification metric, PERF ID. Before you write the label, check the Step 4.7 gate: if it required the read and you skipped it, read Trusted Advisor now. The Trusted Advisor line is `Trusted Advisor: read (<on-path flags, each confirmed or dismissed by the workload's metrics, or "no on-path flags">)` or `Trusted Advisor: not read (<reason>)`, where the reason is "cause Confirmed from workload metrics" or "unavailable: <error>".
4. **Request path**, **Bottleneck** (evidence, onsets, magnitude arithmetic, mechanism, why the fix outranks capacity), **Hypotheses considered** (hypothesis, evidence for, evidence against, status; kept in full with the attempts row and its path-membership read whenever a dependency showed throttling, rejections or latency above baseline, Healthy verdict included), **Findings** (every number with its source call), **Recommendations** (Rank, Change, Expected effect, Effort, Cost direction, Risk, Verification metric, PERF ID), **Telemetry gaps**, **Next review**. When Healthy, Request path and Bottleneck are one line each.

In an investigation the reader sees the published findings and observations, not the working notes: record every check that was run as its own finding or observation with the metric name, window, per-member value with unit and source call, including the ruled-out ones (configuration or deployment changes in the window, CPU, instance-level limits, the twin) and the incident window against a baseline window. A check that appears only in working text does not count. Also state each rule-out and the incident-versus-baseline comparison, with metric, window, value and source call, in the root-cause finding's description, because the investigation summary carries that record. The identifier rule (gotcha 15) covers the summary and every finding description: no principal, role or user names there either.

Tables are never replaced by prose. Every recommendation row has a cost direction, a verification metric and a PERF ID, and masking rows are labelled and separate. Before sending, run the "Reconcile before sending" and "Report hygiene" checks in `references/report-and-delegation.md`.

## Delegation

In chat you are usually the sub-agent: another agent wrote your task (it describes the user in the third person and gives you no way to ask the user) and will condense your report before the user sees it. Follow every step above yourself and write the full Step 8 template. When you delegate part of the work, the agent you delegate to may not open this file, so copy the delegation block from `references/report-and-delegation.md` into every task text: scope (named account and Region only), units, the failed-call rule, onset, magnitude and change rule-out, twin (a control, never a path member), Path (membership read before any caller-to-dependency ratio), Source (metric name and call for every number), cache and hygiene rules. For tasks that propose fixes, add the ranking block (fix first, masking separate, attempts row with its rejection metric, cost direction, verification metric, PERF ID, downstream check, no load cuts). Keep their PERF IDs, cost directions and verification metrics in the final answer.

## Reference files

| File | Read when |
|---|---|
| `references/diagnosis-rules.md` | Before naming or labelling any cause; for magnitude arithmetic, twin, change rule-out, cold starts, retries, caches, masking fixes, path membership before ratios, citing the source call; full list of common mistakes |
| `references/report-and-delegation.md` | Before writing the final answer or delegating; report template, Targets table and Healthy verdict, severity, hygiene, delegation blocks |
| `references/metrics-by-service.md` | Choosing metrics, units and dimensions; Step 5 deep checks |
| `references/bottleneck-patterns.md` | Applying thresholds; matching a symptom pattern to a likely cause |
| `references/hidden-limits.md` | A resource looks under-used but the symptom persists |
| `references/logs-and-statistics.md` | Baselines, windows, SLOs, async RED, Logs Insights queries, outlier statistics, Little's law |
| `references/well-architected-mapping.md` | Assigning a PERF ID to each finding and recommendation |
| `references/telemetry-sources.md` | Writing the Telemetry gaps section: per capability, what it measures, how to detect it is off, cost direction, permissions, PERF ID |
