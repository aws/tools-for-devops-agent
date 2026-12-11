# Well-Architected Performance Efficiency mapping

Map every finding to one best-practice ID. Source: the Performance Efficiency pillar pages of the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/performance-efficiency.html). IDs follow the Framework pages as of 2026-12-04, not the retired pillar whitepaper. Pick the practice whose page supports the recommendation, not the one whose question sounds closest. The PERF ID column always holds a PERF ID; when a fix is also a Reliability pillar practice, name that practice in the rationale (see "Fixes shared with the Reliability pillar").

## PERF 1. Validate workload performance requirements

How do you validate and manage your workload's performance requirements?

| ID | Best practice | Typical findings |
|---|---|---|
| PERF01-BP01 | Validate requirements align to business needs | No stated or measurable performance target (metric, value, condition) behind the architecture; targets stated qualitatively; the same target applied to every component regardless of its role; a target with no named owner or review history |
| PERF01-BP02 | Evaluate the trade-offs between performance and other non-functional requirements | A recommendation raises cost; state the trade-off. Consistency or durability settings that add latency without a stated requirement; no load shedding, so goodput collapses under overload; a retry or timeout setting, or a synchronous chain, whose fix trades reliability behaviour against latency and goodput (name the Reliability practice in the rationale) |
| PERF01-BP03 | Derive and establish KPIs that validate adherence to your performance requirements | No latency objective or SLO defined; no error budget or burn rate derived from the SLO; a target expressed as an average instead of a percentile |
| PERF01-BP04 | Establish criteria for performance degradation alerts and tolerances | No percentile alarms; raw-threshold alarms instead of SLO burn-rate and per-fault-boundary alarms; alarms that fire on conditions nobody acts on |

## PERF 2. Compute and hardware

How do you select and use compute resources to meet performance requirements?

| ID | Best practice | Typical findings |
|---|---|---|
| PERF02-BP01 | Select the best compute options for your workload | Compute type mismatched to the workload shape (for example, steady load on Lambda at high concurrency, or spiky load on fixed EC2); older generation family where a newer one is a drop-in; instance family or architecture chosen without a comparison; a self-managed compute component on the hot path where a managed or purpose-built service fits the traffic pattern |
| PERF02-BP02 | Collect compute-related metrics | Memory not published for EC2; Container Insights off; Lambda Insights not installed on a CPU-bound function; no GPU or inference component metrics for accelerated workloads |
| PERF02-BP03 | Configure and right-size compute resources | Compute Optimizer Underprovisioned on the hot path; Overprovisioned off the hot path; burstable instance with exhausted credits; Lambda memory set low, which also limits its CPU; sizing not based on observed metrics; inconsistent sizing or settings across compute resources that run the same code with no requirement that explains the difference |
| PERF02-BP04 | Scale your compute resources dynamically | Auto Scaling at maximum during the peak; no scaling policy; target too high; ECS desired below demand; queue or stream consumers that do not scale with backlog; a consumer cap below the producer rate |
| PERF02-BP05 | Use optimized hardware-based compute accelerators | Compute-bound ML or media work on general-purpose CPUs; GPU utilization low while inference latency is high (input pipeline or batching, not the accelerator) |

## PERF 3. Data management

How do you select and manage data stores to meet performance requirements?

| ID | Best practice | Typical findings |
|---|---|---|
| PERF03-BP01 | Use a purpose-built data store that best supports your data access and storage requirements | Key-value access on a relational database at high rate; analytics queries on the transactional store; session state in a database where a cache fits; a self-managed data store on the hot path where a managed or purpose-built store fits the access pattern |
| PERF03-BP02 | Evaluate available configuration options for data store | EBS or RDS storage at its IOPS or throughput limit; gp2 burst exhausted; DynamoDB capacity mode wrong for the traffic shape; connection pool or parameter group left at defaults under load; inconsistent configuration across similar data stores with no requirement that explains the difference |
| PERF03-BP03 | Collect and record data store performance metrics | Database Insights disabled (the `pi` API returns no data); no slow query log; ElastiCache OpenTelemetry metrics unavailable because the engine version is too old |
| PERF03-BP04 | Implement strategies to improve query performance in data store | Top SQL by load dominates DBLoad; missing index on the hot query; read traffic on the writer that a replica could serve |
| PERF03-BP05 | Implement data access patterns that utilize caching | No cache in front of repeated reads; low hit ratio; evictions; cold-cache latency spikes after a restart or deploy; bimodal latency that follows the hit ratio |

## PERF 4. Networking and content delivery

How do you select and configure networking to meet performance requirements?

| ID | Best practice | Typical findings |
|---|---|---|
| PERF04-BP01 | Understand how networking impacts performance | Chatty cross-AZ or cross-Region calls on the hot path |
| PERF04-BP02 | Evaluate available networking features | Static or cacheable content served from origin without a CDN; traffic to AWS services through NAT instead of VPC endpoints |
| PERF04-BP03 | Choose appropriate dedicated connectivity or VPN for your workload | Hybrid dependency on the hot path over the internet or a saturated link |
| PERF04-BP04 | Use load balancing to distribute traffic across multiple resources | Uneven target load; rejected connections; unhealthy targets during peaks; a single degraded instance or Availability Zone behind a passing health check |
| PERF04-BP05 | Choose network protocols to improve performance | No connection reuse (high new-connection rate); protocol choice adds round trips |
| PERF04-BP06 | Choose your workload's location based on network requirements | Users far from the serving Region with no edge or multi-Region option |
| PERF04-BP07 | Optimize network configuration based on metrics | NAT port allocation errors; network allowance exceeded on instances or cache nodes |

## PERF 5. Monitor, test, and improve workload performance

How do you monitor, test, and improve workload performance over time?

| ID | Best practice | Typical findings |
|---|---|---|
| PERF05-BP01 | Use monitoring solutions to understand the areas where performance is most critical | No tracing or Application Signals on the hot path; metrics not broken down per operation, member or caller; a slow customer request that cannot be attributed to a component |
| PERF05-BP02 | Evaluate your workload performance | Capacity for a known peak unverified; no stress, soak or spike test to find the breaking point; repeated regressions after deployments with no performance check or regression gate in CI/CD |
| PERF05-BP03 | Use automation to proactively remediate performance-related issues | Manual scaling ahead of events; a known, low-risk remediation still done by hand; remediation automated without approval, rollback or verification; no investigation workflow for performance incidents, so alerts go to a person with no correlated evidence |
| PERF05-BP04 | Keep your workload and services up-to-date | Older engine versions or instance generations with known performance improvements available; lifecycle events for in-use versions ignored |
| PERF05-BP05 | Review metrics at regular intervals | No recurring performance review; alarms, dashboards, baselines and thresholds set once and never revisited |

## Fixes shared with the Reliability pillar

Some fixes the review recommends are also Reliability pillar practices. The performance evidence (the slow hop, the amplified request count, the timeout storm) stays in the Bottleneck and Findings sections; the recommendation row keeps PERF01-BP02 in the PERF ID column, because each fix trades reliability behaviour against latency and goodput, and the rationale names the Reliability practice it rests on. Basis: the [PERF01-BP02 page](https://docs.aws.amazon.com/wellarchitected/latest/framework/perf01-bp02.html) defines the practice as weighing a performance decision against its effect on cost, operational excellence, reliability, security and sustainability, with availability targets among the requirements to document.

| PERF ID | Reliability practice to name in the rationale | Typical findings |
|---|---|---|
| PERF01-BP02 | REL04-BP02 Implement loosely coupled dependencies | A synchronous chain where a queue or event pattern would take the slow step off the request path |
| PERF01-BP02 | REL05-BP03 Control and limit retry calls | Retries at several layers with no cap or backoff, so the dependency sees several times the client request rate |
| PERF01-BP02 | REL05-BP05 Set client timeouts | A client timeout below the dependency's p99, so normal tail latency reads as failure and drives retries |

Source: the Reliability pillar pages of the [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html), same date as above.

## Design principles

Name a design principle in the recommendation rationale when it applies:

- **Democratize advanced technologies:** consume a managed service instead of running the technology yourself.
- **Go global in minutes:** deploy closer to users to cut latency.
- **Use serverless architectures:** remove server management for compute and storage tiers where the access pattern fits.
- **Experiment more often:** compare instance types, storage or configurations with a quick test instead of guessing.
- **Consider mechanical sympathy:** choose the approach that matches the data access pattern and how the service works.
