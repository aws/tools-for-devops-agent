# Recommended Alarms — Networking and Edge

AWS published best-practice alarm recommendations for networking, edge, and API-front-door
services. Every threshold, period, statistic, and evaluation setting in this file is taken from
[Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
unless a section explicitly states a different provenance.

See [recommended-alarms-compute.md](recommended-alarms-compute.md) for how to read the tables.

---

## Amazon API Gateway — `AWS/ApiGateway`

**Read this before recommending anything.** API Gateway has three API types, and they do not
share metric names or dimension keys. Getting this wrong produces alarms that never evaluate.

| API type | Dimension key | Error metrics | Traffic metric |
|---|---|---|---|
| REST | `ApiName` | `4XXError`, `5XXError` | `Count` |
| HTTP | `ApiId` | `4xx`, `5xx` | `Count` |
| WebSocket | `ApiId` | `ClientError`, `ExecutionError` | `MessageCount` |

Determine the type first. `apigateway:GET` (`GetRestApis`) returns REST APIs;
`apigateway:GET` (API Gateway V2 `GetApis`) returns HTTP and WebSocket APIs, distinguished by their
`ProtocolType` field (`HTTP` or `WEBSOCKET`).

### REST APIs

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `5XXError` | ApiName, Stage | Average | 0.05 | 60 | 3/3 | GT | Server-side errors in the backend, network, or integration |
| `4XXError` | ApiName, Stage | Average | 0.05 | 60 | 5/5 | GT | Client-side errors: authorization, request parameters, missing resources, throttling |
| `Latency` | ApiName, Stage | p90 | 2500.0 | 60 | 5/5 | GTE | High end-to-end latency for the stage |
| `Latency` | ApiName, Stage, Resource, Method | p90 | 2500.0 | 60 | 5/5 | GTE | High latency for one resource and method |
| `Count` | ApiName, Stage | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in traffic to the stage |
| `Count` | ApiName, Stage, Resource, Method | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in traffic to one resource and method |

### HTTP APIs

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `5xx` | ApiId, Stage | Average | 0.05 | 60 | 3/3 | GT | Server-side errors in the backend, network, or integration |
| `4xx` | ApiId, Stage | Average | 0.05 | 60 | 5/5 | GT | Client-side errors including throttling |
| `Latency` | ApiId, Stage | p90 | 2500.0 | 60 | 5/5 | GTE | High end-to-end latency for the stage |
| `Latency` | ApiId, Stage, Resource, Method | p90 | 2500.0 | 60 | 5/5 | GTE | High latency for one route |
| `Count` | ApiId, Stage | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in traffic to the stage |
| `Count` | ApiId, Stage, Resource, Method | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in traffic to one route |
| `IntegrationLatency` | ApiId, Stage | p90 | 2000.0 | 60 | 5/5 | GTE | Backend integration slow to respond |

`IntegrationLatency` is **optional for HTTP APIs** — AWS notes they already have `Latency`
recommendations. Recommend it when the operator needs to separate gateway overhead from backend
time; otherwise it is redundant with `Latency`.

### WebSocket APIs

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `ExecutionError` | ApiId, Stage | Average | 0.05 | 60 | 3/3 | GT | Integration 5xx, permission problems, throttled or deleted integration |
| `ClientError` | ApiId, Stage | Average | 0.05 | 60 | 5/5 | GT | Client errors in authorization or message parameters |
| `IntegrationLatency` | ApiId, Stage | p90 | 2000.0 | 60 | 5/5 | GTE | Backend integration slow to respond |
| `IntegrationLatency` | ApiId, Stage, Route | p90 | 2000.0 | 60 | 5/5 | GTE | Backend slow for one route |
| `MessageCount` | ApiId, Stage | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in message volume |
| `MessageCount` | ApiId, Stage, Route | SampleCount | Workload-specific | 60 | 10/10 | LT | Unexpected drop in message volume for one route |

`IntegrationLatency` is **recommended for WebSocket APIs**, unlike HTTP where it is optional.

### API Gateway conditional rules

**Traffic-drop alarms are opt-in, not default.** `Count` and `MessageCount` use a **less-than**
operator to catch traffic disappearing — a client pointed at the wrong endpoint, or a
configuration or permissions change making the API unreachable. AWS states these are **not
recommended for APIs that do not expect constant and consistent traffic**. Recommending a
traffic-drop alarm on a bursty or scheduled API produces constant false alarms. Only recommend
these when the operator confirms the API has a predictable baseline, and derive the threshold
from history.

**Resource, Method, and Route dimensions require detailed metrics.** The finer-grained variants
only publish when detailed CloudWatch metrics are enabled on the stage. Check
`apigateway:GET` (`GetStage`) → `methodSettings` (`metricsEnabled`) before recommending them. Without
detailed metrics, recommend the stage-level alarm only.

**Correlating latency.** When `Latency` is high, compare against `IntegrationLatency`. If the
two track together, the backend is the source and the investigation belongs there. If `Latency`
is high while `IntegrationLatency` is normal, the overhead is in the gateway itself.

---

## Amazon CloudFront — `AWS/CloudFront`

All CloudFront metrics carry `Region=Global` in addition to the distribution dimension.
CloudFront metrics are published to `us-east-1` regardless of where the origin lives — create
these alarms in `us-east-1`.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `5xxErrorRate` | DistributionId, Region=Global | Average | Workload-specific | 60 | 5/5 | GT | Origin failing to serve requests, or CloudFront-to-origin communication problems |
| `OriginLatency` | DistributionId, Region=Global | p90 | Workload-specific | 60 | 5/5 | GT | Origin server taking too long to respond, risking timeouts |
| `FunctionValidationErrors` | DistributionId, FunctionName, Region=Global | Sum | 0.0 | 60 | 2/2 | GT | CloudFront Function returned a response CloudFront could not process |
| `FunctionExecutionErrors` | DistributionId, FunctionName, Region=Global | Sum | 0.0 | 60 | 5/5 | GT | CloudFront Function runtime error |
| `FunctionThrottles` | DistributionId, FunctionName, Region=Global | Sum | 0.0 | 60 | 5/5 | GT | CloudFront Function throttled for taking too long |

**Threshold notes.**

- `5xxErrorRate` — AWS explicitly recommends a threshold **greater than 0**, because 5xx errors
  can be transient and a zero threshold makes the alarm too sensitive.
- `OriginLatency` — calculate about 80% of the origin response timeout. Once this metric sits
  close to the timeout, 504s begin appearing. Read the timeout from the distribution's origin
  configuration rather than assuming a default.
- The three Function metrics all use a fixed 0.0 threshold. Only recommend them for
  distributions that actually have CloudFront Functions attached — enumerate them from the
  distribution config.

---

## AWS Certificate Manager — `AWS/CertificateManager`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `DaysToExpiry` | CertificateArn | Minimum | 44.0 | 86400 | 1/1 | LTE | Certificate approaching expiry |

**Why this one is easy to miss.** It has a 24-hour period (86400 seconds) and a 1/1 evaluation,
unlike almost every other recommended alarm. AWS's justification for 44 days is that it balances
early warning against false alarms and leaves time for manual intervention if automatic renewal
fails.

Applies to both ACM-managed and imported certificates. Imported certificates do not auto-renew,
so for those this alarm is the only expiry protection. Certificate expiry takes down TLS for
every service in front of it, which makes this a high-value, low-cost alarm — recommend it for
every certificate in use by the workload, resolved from the load balancer listeners, CloudFront
distributions, and API Gateway custom domains you discovered.

---

## Amazon Route 53 — `AWS/Route53`

**Route 53 metrics exist only in `us-east-1`.** The documentation states plainly that Route 53
metrics are not available if any other Region is selected. A run scoped to another Region will find
no Route 53 metrics and no Route 53 alarms, and must not report that as "no health checks
configured" — it is a scoping limitation, not a finding. See the global-service scoping note at the
end of this file.

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `HealthCheckStatus` | HealthCheckId | Average | 1.0 | 60 | 3/3 | LT | Endpoint reported unhealthy by Route 53 health checkers |

The metric reports 1 when healthy, so anything below 1 is unhealthy. `HealthCheckId` is a required
dimension. Applies only where Route 53 health checks exist — enumerate via
`route53:ListHealthChecks`. This is one of the few recommendations that observes the workload from
outside AWS, which makes it complementary to load balancer target health rather than redundant with
it.

For `ConnectionTime`, `SSLHandshakeTime`, and `TimeToFirstByte`, the `Region` dimension is optional:
omit it for metrics aggregated across all health-checker Regions, or supply it for a single Region.

---

## Amazon VPC NAT Gateway — `AWS/NATGateway`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `ErrorPortAllocation` | NatGatewayId | Sum | 0.0 | 60 | 15/15 | GT | NAT gateway unable to allocate a source port for new connections |
| `PacketsDropCount` | NatGatewayId | Sum | Workload-specific | 60 | 5/5 | GT | Packets being dropped by the NAT gateway |

**Why `ErrorPortAllocation` matters architecturally.** Any value above zero means too many
concurrent connections are open to a single popular destination through the NAT gateway. This
manifests to the application as intermittent outbound connection failures with no obvious cause
in the application itself, which makes it a frequently misattributed failure. Worth recommending
for any workload with private subnets making outbound calls.

`PacketsDropCount` — AWS suggests 0.01% of total NAT gateway traffic as the threshold, derived
from traffic history.

---

## AWS Site-to-Site VPN — `AWS/VPN`

| Metric | Dimensions | Stat | Threshold | Period | DP/EP | Operator | Detects |
|---|---|---|---|---|---|---|---|
| `TunnelState` | VpnId | Minimum | 1.0 | 300 | 3/3 | LT | At least one tunnel on the VPN is DOWN |
| `TunnelState` | TunnelIpAddress | Minimum | 1.0 | 300 | 3/3 | LT | This specific tunnel is DOWN |

**Do not recommend either alarm for a single-tunnel VPN.** AWS states plainly that this alarm
will **always be in ALARM state for networks that only have a single tunnel configured**. A
permanently-alarming alarm is worse than no alarm — it trains operators to ignore it and
pollutes alarm dashboards. Count the tunnels via `ec2:DescribeVpnConnections` and only
recommend when two tunnels are configured.

Note the 300-second period, which differs from the 60-second default used by most other
recommendations here.

---

## Global services and Region scoping

Three of the services in this file do not follow the usual "resource lives in the Region you are
scanning" rule. A single-Region run will silently miss them unless you account for this.

| Service | Where the metrics or resource live | Effect on a run outside `us-east-1` |
|---|---|---|
| Route 53 | Metrics only in `us-east-1` | No metrics and no alarms found. Not a coverage finding. |
| CloudFront | Metrics only in `us-east-1`, with `Region=Global` dimension | Distribution alarms cannot be evaluated or created from another Region |
| ACM certificates used by CloudFront | The certificate itself must be in `us-east-1` | Certificates fronting CloudFront are not discoverable from another Region |

**Required behaviour when running outside `us-east-1`:** state explicitly in the report that Route
53, CloudFront, and CloudFront-attached ACM certificate coverage was **not assessed**, and recommend
a separate `us-east-1` run to cover them. Do not report them as having no gaps.

ACM certificates attached to a **regional** resource — an ALB listener or an API Gateway custom
domain — do live in the Region being scanned and are discoverable normally. Only the
CloudFront-attached ones are forced to `us-east-1`.

---

## Namespaces documented but out of scope for this version

AWS also publishes recommended alarms for the following, which this skill does not yet encode.
If the workload includes them, tell the operator that published recommendations exist and link
to the source document rather than inventing equivalents:

- AWS PrivateLink — `AWS/PrivateLinkEndpoints` and `AWS/PrivateLinkServices`
- Amazon Cognito
- S3 Object Lambda

---

## Sources

- [Recommended alarms](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Best_Practice_Recommended_Alarms_AWS_Services.html)
- [Amazon API Gateway metrics and dimensions](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-metrics-and-dimensions.html)
- [CloudFront and edge function metrics](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/monitoring-using-cloudwatch.html)
- [Monitoring NAT gateways with Amazon CloudWatch](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway-cloudwatch.html)
