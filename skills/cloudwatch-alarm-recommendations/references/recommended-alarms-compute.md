# Recommended Alarms — Compute

AWS published best-practice alarm recommendations for compute services. Every threshold,
period, statistic, and evaluation setting in this file is taken from
[Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html).

**Reading the tables:**

- **Threshold** — `Workload-specific` means AWS publishes no fixed value for this metric and
  states the threshold depends on the workload. For these, follow
  [threshold-tuning.md](threshold-tuning.md) to derive a value from metric history, and
  present it as a derived suggestion rather than a published recommendation.
- **DP/EP** — Datapoints to alarm / Evaluation periods. Where these differ, the alarm is an
  "M out of N" alarm.
- **Operator** — `GT` = GreaterThanThreshold, `GTE` = GreaterThanOrEqualToThreshold,
  `LT` = LessThanThreshold.

---

## Amazon EC2 — `AWS/EC2`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `CPUUtilization` | InstanceId | Average | 80.0 | 300 | 3/3 | GT | CPU bottleneck or undersized instance |
| `StatusCheckFailed` | InstanceId | Maximum | 1.0 | 300 | 2/2 | GTE | System or instance status check failure |
| `StatusCheckFailed_AttachedEBS` | InstanceId | Maximum | 1.0 | 60 | 10/10 | GTE | Attached EBS volumes unreachable, causing I/O failures |

**Threshold notes.** AWS states 70–80% is the typical band for `CPUUtilization`; consistently
high CPU is normal for some systems and a problem for others, so this metric benefits from
history-based tuning even though a published default exists.

**Period note.** `CPUUtilization` uses a 300-second period because basic monitoring publishes
at 5-minute granularity. If detailed monitoring is enabled on the instance, the period can be
reduced to 60. Check `Monitoring.State` from `ec2:DescribeInstances` before recommending a
60-second period.

**Architecture note.** For instances in an Auto Scaling group, see the redundancy suppression
rules in [architecture-patterns.md](architecture-patterns.md) before recommending
`StatusCheckFailed` per instance — the group may already replace failed instances
automatically.

---

## Amazon EC2 Auto Scaling — `AWS/AutoScaling`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `GroupInServiceCapacity` | AutoScalingGroupName | Average | Workload-specific | 60 | 10/10 | LT | Capacity below what the workload requires, from launch failures or suspended launches |

**Threshold guidance.** AWS states the threshold should be the minimum capacity required to
run the workload, and that in most cases it can be set to match the group's
`GroupDesiredCapacity`. Read desired capacity from
`autoscaling:DescribeAutoScalingGroups` and use it as the recommended value rather than
deriving one from history.

**Zero-capacity guard — do not skip this.** If `DesiredCapacity` is 0, following the guidance
literally gives a threshold of 0 with a less-than operator. In-service capacity cannot fall below
zero, so **the alarm can never fire**. That is worse than no alarm: it appears on a dashboard as
coverage while providing none.

When you find `DesiredCapacity` of 0, or `MinSize` and `MaxSize` both 0:

- Do **not** emit a threshold of 0.
- Report the group as **scaled to zero** and ask whether that is intentional. A deliberately
  parked group needs no capacity alarm; a group unexpectedly at zero is itself the incident.
- If the operator confirms the group should be running, derive the threshold from the intended
  minimum capacity they supply, not from the current configuration.

**Health check type changes which alarm matters.** Read `HealthCheckType`:

- `EC2` — the group replaces instances failing EC2 status checks. `GroupInServiceCapacity` is the
  alarm that pages, because it catches replacement failing or lagging.
- `ELB` — the load balancer's target health is the more direct and faster signal. Prefer the target
  group health alarms in
  [recommended-alarms-unlisted-services.md](recommended-alarms-unlisted-services.md) as the paging
  signal, and treat `GroupInServiceCapacity` as supporting context.

---

## Amazon ECS — `AWS/ECS`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `CPUUtilization` | ClusterName, ServiceName | Average | 80.0 | 60 | 5/5 | GT | Service CPU bottleneck or application performance problem |
| `MemoryUtilization` | ClusterName, ServiceName | Average | 80.0 | 60 | 5/5 | GT | Service memory bottleneck or application performance problem |
| `EBSFilesystemUtilization` | ClusterName, ServiceName | Average | 80.0 | 60 | 5/5 | GT | EBS volume attached to tasks filling up, risking container failure |
| `HTTPCode_Target_5XX_Count` | ClusterName, ServiceName | Sum | Workload-specific | 60 | 5/5 | GT | Server-side errors preventing the service from serving requests |
| `TargetResponseTime` | ClusterName, ServiceName | Average | Workload-specific | 60 | 5/5 | GT | Service unable to serve requests in time |
| `CPUReservation` | ClusterName | Average | 80.0 | 60 | 5/5 | GT | Cluster running out of registered CPU units for tasks |
| `MemoryReservation` | ClusterName | Average | 80.0 | 60 | 5/5 | GT | Cluster running out of registered memory units for tasks |

**Do not recommend the two cluster-level reservation alarms when either condition holds:**

- EC2 capacity providers have managed scaling turned on
- Fargate is associated with capacity providers

AWS explicitly states `CPUReservation` and `MemoryReservation` are not recommended in those
cases, because capacity is managed automatically. Check
`ecs:DescribeClusters` → `capacityProviders` and
`ecs:DescribeCapacityProviders` → `autoScalingGroupProvider.managedScaling.status`
before recommending them.

**Threshold notes.**

- Service-level `CPUUtilization` and `MemoryUtilization` can exceed 100%. AWS recommends
  alarming at roughly 80–85% for CPU and 80% for memory anyway, to avoid impact on other
  services, and recommends updating task definitions to reflect actual usage.
- For `HTTPCode_Target_5XX_Count`, AWS suggests starting at about 5% of average traffic, which
  you can establish from the `RequestCount` metric on the same service.
- For `EBSFilesystemUtilization`, high utilization on a read-only snapshot volume may simply
  mean the volume is correctly sized. Treat a sustained high value as actionable only on
  active data volumes.

---

## Amazon ECS with Container Insights — `ECS/ContainerInsights`

Requires Container Insights on the cluster. Check `ecs:DescribeClusters` → `settings` for
`containerInsights` set to `enabled` or `enhanced`. These metrics are **in addition to** the base
`AWS/ECS` alarms above, not a replacement — recommend both when Container Insights is on.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `RunningTaskCount` | ClusterName, ServiceName | Average | 0.0 | 60 | 5/5 | LTE | Service has no running tasks, or too few to handle load |
| `EphemeralStorageUtilized` | ClusterName, ServiceName | Average | Workload-specific | 60 | 5/5 | GT | Fargate ephemeral storage filling, risking container failure |
| `instance_filesystem_utilization` | InstanceId, ContainerInstanceId, ClusterName | Average | 90.0 | 60 | 5/5 | GT | Container instance disk filling, which can prevent new tasks starting |

**`RunningTaskCount` is the highest-value alarm in this set.** At zero running tasks the service is
unavailable, and AWS notes a consistently low count can indicate deployment or performance problems.
The published threshold is 0 with a less-than-or-equal-to operator, which catches only total
unavailability. Recommend raising it toward the service's minimum healthy task count so the alarm
fires on partial capacity loss rather than only on complete outage — read
`desiredCount` from `ecs:DescribeServices` and present the raised value as a derived suggestion
alongside the published 0.

**Two separate prerequisites, not one.**

- `RunningTaskCount` and `EphemeralStorageUtilized` need only Container Insights enabled.
- `instance_filesystem_utilization` additionally needs the **CloudWatch agent deployed as a daemon
  container** on the cluster. Container-instance-level metrics come from that agent, not from
  Container Insights alone. If Container Insights is on but the agent daemon is not deployed, this
  metric is not published — report the agent as the missing prerequisite rather than recommending an
  alarm that cannot evaluate.

**Launch-type applicability.**

- `EphemeralStorageUtilized` applies to **Fargate**. AWS's threshold guidance is about 90% of the
  configured ephemeral storage size, so read that size from the task definition rather than using a
  flat percentage.
- `instance_filesystem_utilization` applies to the **EC2 launch type** only — Fargate has no
  container instances. AWS's threshold guidance is 90–95%.

**Cost note worth surfacing.** Container Insights metrics are billed as custom metrics. If the
operator does not already have Container Insights enabled, enabling it to gain these three alarms is
a cost decision, not just a configuration change. Say so rather than recommending it as free.

**Enhanced observability.** AWS publishes a further, larger alarm set for Container Insights with
enhanced observability, covering per-container granularity. That set is out of scope for this
version. If `containerInsights` is `enhanced`, tell the operator additional published
recommendations exist and link them to the source document rather than inventing equivalents.

---

## Amazon EKS with Container Insights — `ContainerInsights`

EKS has no published alarm recommendations outside Container Insights. These alarms require
Container Insights to be enabled on the cluster; without it, the metrics are not published and
no alarm can be created.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `node_cpu_utilization` | ClusterName | Maximum | 80.0 | 60 | 5/5 | GT | Worker node CPU exhaustion |
| `node_memory_utilization` | ClusterName | Maximum | 80.0 | 60 | 5/5 | GT | Worker node memory exhaustion |
| `node_filesystem_utilization` | ClusterName | Maximum | Workload-specific | 60 | 5/5 | GT | Node disk filling, risking pod eviction |
| `pod_cpu_utilization_over_pod_limit` | ClusterName, Namespace, Service | Maximum | 80.0 | 60 | 5/5 | GT | Pod consuming more CPU than expected against its limit |
| `pod_memory_utilization_over_pod_limit` | ClusterName, Namespace, Service | Maximum | 80.0 | 60 | 5/5 | GT | Pod approaching its memory limit |

**Threshold notes.** AWS's justification for the 80% node and pod thresholds is to leave
enough time to debug before the system is impacted.

For `node_filesystem_utilization` there is no published value because the actionable point
depends on the cluster's kubelet eviction thresholds. Pods are evicted once available
filesystem drops below the kubelet eviction threshold, so the alarm must fire far enough ahead
of that to leave room to react. Recommend a value below the cluster's configured eviction
threshold rather than a generic percentage.

**Prerequisite check.** Confirm Container Insights is on before recommending any of these.
A recommendation for a metric the cluster does not publish is a false positive — the alarm
would sit in `INSUFFICIENT_DATA` indefinitely.

---

## AWS Lambda — `AWS/Lambda`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `Errors` | FunctionName | Sum | Workload-specific | 60 | 3/3 | GT | Exceptions from function code or the Lambda runtime |
| `Throttles` | FunctionName | Sum | Workload-specific | 60 | 5/5 | GTE | Invocations rejected because no concurrency was available |
| `Duration` | FunctionName | p90 | Workload-specific | 60 | 15/15 | GT | Invocations running longer than expected |
| `ConcurrentExecutions` | FunctionName | Maximum | Workload-specific | 60 | 10/10 | GT | Function concurrency approaching the account Region quota |
| `ClaimedAccountConcurrency` | None (account-wide) | Maximum | Workload-specific | 60 | 10/10 | GT | Account concurrency approaching the Region quota |

**Prefer `ClaimedAccountConcurrency` over `ConcurrentExecutions`** when the workload uses
reserved or provisioned concurrency. AWS states it gives better visibility into concurrency
utilization in that case. `ClaimedAccountConcurrency` has no dimensions — it is one alarm per
account per Region, not one per function, so recommend it once rather than per function.

**If reserved concurrency cannot be read.** A function's reserved concurrency comes from
`lambda:GetFunctionConcurrency`. The managed policy `AIDevOpsAgentAccessPolicy` does not grant that
action, so a role that has only that policy is denied the call. When it is denied:

- Recommend `ClaimedAccountConcurrency` once per account and Region. It applies whether or not a
  function has reserved concurrency.
- State in the report that per-function reserved concurrency could not be read, and name the
  denied action.
- Do not classify the per-function `ConcurrentExecutions` items as `unresolved`. Classify them as
  `suppressed`, labelled judgment: the account-wide alarm watches the same Region quota, and it is
  the alarm AWS prefers when reserved concurrency is in use, which could not be ruled out.
- Do not call `lambda:GetFunction` to read the value instead. Its response includes a presigned URL
  with temporary credentials.

**Threshold guidance.**

- `Errors` and `Throttles` — set greater than zero. The exact value depends on the workload's
  error tolerance and the criticality of what the function handles. Note the operators differ:
  `Errors` uses GT, so a threshold of 0 is the floor; `Throttles` uses GTE, so the floor is **1** —
  `Throttles >= 0` is true of every datapoint and would alarm on every invoked minute.
- `Duration` — AWS is explicit that the threshold must be **lower than the function's
  configured timeout**. Read the timeout from `lambda:GetFunctionConfiguration` and treat it as
  a hard ceiling on any derived value. Note the statistic is `p90`, not Average.
- Both concurrency metrics — about 90% of the account's Region concurrency quota. The default
  is 1,000 across all functions in a Region, but it is adjustable, so read the actual value
  from Service Quotas rather than assuming the default.

---

## Lambda Insights — `LambdaInsights`

Requires Lambda Insights to be enabled on the function.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `memory_utilization` | function_name | Average | 90.0 | 60 | 10/10 | GT | Function memory utilization approaching its configured limit |

**Why this matters.** A function killed for exceeding its memory limit produces no exception
and no stack trace — the log simply ends. Without this alarm, memory exhaustion is easily
misread as an application crash. This is the clearest signal that the cause was memory rather
than code.

---

## Sources

- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Best practice alarm recommendations for AWS services](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best-Practice-Alarms.html)
- [Manage detailed monitoring for your EC2 instances](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/manage-detailed-monitoring.html)
