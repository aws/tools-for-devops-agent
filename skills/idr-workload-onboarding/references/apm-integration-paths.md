# APM Integration Paths

## Goal

Select exactly one path for how the workload's alarms reach AWS Incident
Detection and Response, based on the operator's monitoring source of truth.
The provider → path mapping follows the providers `awsidr setup-apm` supports.

## Decision tree

```
What is the alarm source of truth?
├── CloudWatch only ................... Path D — CloudWatch direct
├── Datadog / New Relic /
│   Splunk Observability Cloud /
│   PagerDuty ......................... Path A — EventBridge SaaS partner
├── Dynatrace / Grafana OSS ........... Path B — Webhook via API Gateway
├── Grafana Cloud ..................... Path C — SNS integration
└── Anything else (Prometheus
    Alertmanager, Zabbix, other) ...... Not supported by setup-apm — see below
```

### ⛔ Critical rules

- Native EventBridge partners — **Datadog, New Relic, Splunk Observability
  Cloud, PagerDuty** — must use their **partner event source**, not SNS.
- **Grafana Cloud and Grafana OSS use different paths.** Grafana Cloud → SNS
  (Path C). Self-hosted Grafana OSS → webhook (Path B). Ask which one the
  operator runs before choosing.
- **Unsupported tools:** if the source of truth is not in the list above, do
  not invent a `setup-apm` configuration. Say the CLI does not support it, and
  offer two options: (1) send the alerts to CloudWatch (e.g. publish metrics and
  alarm on them) and use Path D, or (2) ask the AWS IDR team / TAM for guidance
  on a custom integration.

## Paths

### Path A — EventBridge SaaS partner (Datadog / New Relic / Splunk Obs / PagerDuty)

- The operator sets up a Partner Event Source in Amazon EventBridge from the
  APM console and accepts it in EventBridge.
- `awsidr setup-apm` connects the partner event bus to a custom EventBus and
  deploys a transform Lambda that normalizes the payload for IDR.
- Resources created: custom EventBus, EventBridge rule, transform Lambda, IAM
  execution role, CloudWatch log groups.
- Prerequisite: the partner event bus name
  (e.g. `aws.partner/<provider>.com/<id>/<source>`).

### Path B — Webhook via API Gateway (Dynatrace / Grafana OSS)

- `awsidr setup-apm` deploys: API Gateway HTTPS endpoint, Lambda authorizer,
  transform Lambda, Secrets Manager secret (token), custom EventBus.
- After deploy, the operator configures the APM to POST webhooks to the API
  Gateway URL with the token from the stack outputs.

### Path C — SNS integration (Grafana Cloud)

- Grafana Cloud publishes alerts to an SNS topic in the operator's account.
- `awsidr setup-apm` subscribes a transform Lambda to that topic → custom
  EventBus → IDR.
- Prerequisite: the SNS topic ARN.

### Path D — CloudWatch direct (no APM)

- No APM setup. CloudWatch alarms route natively to IDR.
- Onboard existing alarm ARNs with `awsidr ingest-alarms`; create missing alarms
  with `awsidr create-alarms`.

## After setup-apm (Path A/B/C)

APM alerts reach IDR only after they are **ingested**: run `awsidr ingest-alarms`
with a `third_party_apm` block that lists the custom EventBus ARN from
`setup-apm` and the APM alert identifiers. See template 5 in
[awsidr-cli-commands.md](awsidr-cli-commands.md).

If the integration is already deployed (Step 3 found the custom EventBus and
transform Lambda), skip `setup-apm` but **still** generate the APM ingestion
config.

## Prerequisites common to all paths

- **Service-Linked Role (SLR)** for IDR — often the biggest scheduling blocker
  because it can need internal security/change approval. Raise it early.
- `setup-apm` runs per account and region. Run it in each account and region
  that holds workload resources.
- Resources are deployed with CloudFormation (auditable and deletable). The
  integration is one-way; AWS does not gain access to the account.

## Output

```json
{
  "selected_path": "A | B | C | D | unsupported",
  "provider": "<datadog|newrelic|splunk|pagerduty|dynatrace|grafana-oss|grafana-cloud|cloudwatch|other>",
  "integration_status": "not_started | partially_deployed | complete",
  "commands_needed": {
    "register_workload": true,
    "create_alarms": false,
    "ingest_alarms_cloudwatch": true,
    "setup_apm": true,
    "ingest_alarms_apm": true
  },
  "prerequisites": [
    { "item": "Service-Linked Role for IDR", "owner": "operator", "status": "needed" }
  ]
}
```

## Gate

One selected path with its prerequisites listed for the operator.
`commands_needed` feeds Step 4 directly.
