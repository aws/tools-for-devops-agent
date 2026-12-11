# awsidr CLI Command Generation

Generate ready-to-run [`awsidr`](https://github.com/awslabs/CLI-for-AWS-Incident-Detection-and-Response)
commands and config files from the confirmed inputs of Steps 1–3. The config
schemas below follow the CLI's unattended-mode guide. Do not add fields that
are not listed here — the CLI ignores or rejects them.

## Install

```bash
pip install awsidr
```

## Command reference

| Command | Purpose | Config file? | When |
|---------|---------|--------------|------|
| `awsidr register-workload` | Register the workload and open the IDR support case | Yes (`--config`) | **Always first** |
| `awsidr create-alarms` | Create recommended CloudWatch alarms; updates the support case | Yes (`--config`) | Coverage gaps to fill |
| `awsidr ingest-alarms` | Onboard existing CloudWatch alarms, or APM alerts after `setup-apm`; updates the support case | Yes (`--config`) | Operator already has alarms / APM alerts |
| `awsidr setup-apm` | Deploy the APM → EventBridge integration stack | **No — interactive only** | Path A/B/C only |

## Execution order

```
1. register-workload                      (opens the support case)
2. create-alarms                          (if creating CloudWatch alarms)
3. ingest-alarms  — CloudWatch alarm ARNs (if ingesting CloudWatch alarms)
4. setup-apm                              (Path A/B/C only, interactive)
5. operator configures the APM tool to send alerts to AWS
6. ingest-alarms  — third_party_apm       (Path A/B/C only, after step 5)
```

APM alert ingestion needs the custom EventBus that `setup-apm` creates, so step
6 can never run before step 4.

## Dry run first

Every config file has `"options": { "dry_run": true | false }`. Generate each
config with `"dry_run": true`, tell the operator to run it, review the output,
then change it to `false` and run it again.

> Do **not** recommend `--test-mode`. It is a hidden flag used by the CLI's own
> integration tests, not a dry run.

`setup-apm` has no config file or dry-run option. The operator answers its
prompts, and it deploys a CloudFormation stack in their account.

## Config templates

Replace every `{PLACEHOLDER}` that is a technical value. Leave **contact**
fields as placeholders for the operator — never invent names, emails, or phone
numbers.

### 1. register-workload (always first)

```json
{
  "_usage": "awsidr register-workload --config workload-config.json",
  "workload": { "name": "{WORKLOAD_NAME}", "regions": ["{REGION}"] },
  "discovery": { "method": "tags", "tags": { "{TAG_KEY}": "{TAG_VALUE}" } },
  "options": { "dry_run": true, "output_format": "json" }
}
```

- For explicit resources use `"discovery": { "method": "arns", "arns": ["{RESOURCE_ARN}"] }`.
- Optional: `"workload": { ..., "language_preference": "English" }`.
- No `contacts` here — contacts are collected by `create-alarms` / `ingest-alarms`.

### 2. create-alarms

```json
{
  "_usage": "awsidr create-alarms --config alarm-config.json",
  "workload": { "name": "{WORKLOAD_NAME}", "regions": ["{REGION}"] },
  "contacts": {
    "primary":    { "name": "{PRIMARY_NAME}",    "email": "{PRIMARY_EMAIL}",    "phone": "{PRIMARY_PHONE}" },
    "escalation": { "name": "{ESCALATION_NAME}", "email": "{ESCALATION_EMAIL}", "phone": "{ESCALATION_PHONE}" }
  },
  "discovery": { "method": "tags", "tags": { "{TAG_KEY}": "{TAG_VALUE}" } },
  "alarm_selection": { "resource_types": ["{SERVICE_1}", "{SERVICE_2}"] },
  "options": {
    "dry_run": true,
    "create_service_linked_role": true,
    "create_support_case": true,
    "update_existing_case": true,
    "output_format": "json"
  }
}
```

- `resource_types` uses short names such as `lambda`, `alb`, `dynamodb`, `ec2`, `rds`.
- To limit creation to the gap resources only, use `"method": "arns"` with the
  uncovered resource ARNs from Step 2.

### 3. ingest-alarms — existing CloudWatch alarms

```json
{
  "_usage": "awsidr ingest-alarms --config ingest-config.json",
  "workload": { "name": "{WORKLOAD_NAME}", "regions": ["{REGION}"] },
  "contacts": {
    "primary":    { "name": "{PRIMARY_NAME}",    "email": "{PRIMARY_EMAIL}",    "phone": "{PRIMARY_PHONE}" },
    "escalation": { "name": "{ESCALATION_NAME}", "email": "{ESCALATION_EMAIL}", "phone": "{ESCALATION_PHONE}" }
  },
  "discovery": {
    "method": "arns",
    "arns": [
      "arn:aws:cloudwatch:{REGION}:{ACCOUNT_ID}:alarm:{ALARM_NAME_1}",
      "arn:aws:cloudwatch:{REGION}:{ACCOUNT_ID}:alarm:{ALARM_NAME_2}"
    ]
  },
  "options": {
    "dry_run": true,
    "create_service_linked_role": true,
    "create_support_case": true,
    "update_existing_case": true,
    "output_format": "json"
  }
}
```

Fill `arns` with the alarm ARNs found in Step 2 — these are real values, not
placeholders.

### 4. setup-apm — interactive (Path A/B/C)

```bash
awsidr setup-apm
```

Tell the operator which answers to give at the prompts:

| Path | Provider to pick | Input the operator needs ready |
|------|------------------|--------------------------------|
| A — EventBridge partner | Datadog, New Relic, Splunk Observability Cloud, or PagerDuty | The partner event bus name (`aws.partner/<provider>.com/...`), after accepting the partner event source in EventBridge |
| B — Webhook | Dynatrace or Grafana OSS | None up front — after deploy, configure the APM to POST to the API Gateway URL with the token from the stack outputs |
| C — SNS | Grafana Cloud | The SNS topic ARN Grafana Cloud publishes to |

Note the custom EventBus ARN from the `setup-apm` output — template 5 needs it.

### 5. ingest-alarms — APM alerts (after setup-apm)

```json
{
  "_usage": "awsidr ingest-alarms --config apm-ingest-config.json",
  "workload": { "name": "{WORKLOAD_NAME}", "regions": ["{REGION}"] },
  "contacts": {
    "primary":    { "name": "{PRIMARY_NAME}",    "email": "{PRIMARY_EMAIL}",    "phone": "{PRIMARY_PHONE}" },
    "escalation": { "name": "{ESCALATION_NAME}", "email": "{ESCALATION_EMAIL}", "phone": "{ESCALATION_PHONE}" }
  },
  "third_party_apm": {
    "third_party_apm_identifier_list": [
      {
        "eventbridge_arn": "{CUSTOM_EVENTBUS_ARN_FROM_SETUP_APM}",
        "alert_identifiers": ["{APM_ALERT_ID_1}", "{APM_ALERT_ID_2}"]
      }
    ]
  },
  "options": {
    "dry_run": true,
    "create_service_linked_role": true,
    "create_support_case": true,
    "update_existing_case": true,
    "output_format": "json"
  }
}
```

- `eventbridge_arn` is the **custom** EventBus created by `setup-apm`, not the
  partner event bus.
- `alert_identifiers` are the alert/monitor names in the APM tool. If an
  integration was already deployed (Step 3), fill the ARN from
  `events:ListEventBuses`.

## Useful flags

| Flag | Purpose |
|------|---------|
| `--config <file>` | Unattended mode (`register-workload`, `create-alarms`, `ingest-alarms`, `update-workload`) |
| `-r, --resume <session-id>` | Resume a prior session |
| `-v, --verbose` | Verbose output |

## Operator IAM (for running the CLI)

The CLI publishes the exact policies in its
[IAM policies guide](https://github.com/awslabs/CLI-for-AWS-Incident-Detection-and-Response):
one general policy for `register-workload` / `create-alarms` / `ingest-alarms`,
plus one per `setup-apm` integration type (SaaS, SNS, webhook). Point the
operator to the policy that matches the selected path.

## Generation logic

1. Fill template 1 (`register-workload`) from the workload name, region, and
   discovery signal.
2. From the Step 2 decision, add template 2 (create) and/or 3 (ingest).
3. For Path A/B/C, add the `setup-apm` prompt table (4) and template 5. Skip
   `setup-apm` if the integration is already deployed, but still add template 5.
4. Emit each config as a fenced JSON block with its exact command, in the
   execution order above, with `"dry_run": true`, plus a one-line
   "expected outcome" per step.
