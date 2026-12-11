---
name: idr-workload-onboarding
description: Use this skill when an operator asks to onboard a workload to AWS
  Incident Detection and Response (IDR), enable proactive IDR monitoring, prepare
  CloudWatch alarms for IDR, register a workload with AWS Support for 24/7
  incident management, or connect a third-party APM (Datadog, New Relic, Splunk,
  Dynatrace, Grafana, Prometheus) to IDR. Activate when you hear "onboard to
  IDR", "set up Incident Detection and Response", "enable proactive monitoring
  with AWS Support", "register a workload for IDR", "ingest my alarms into
  IDR", or "can I use IDR on my support plan". This skill discovers the workload's resources, assesses CloudWatch alarm
  coverage against best practices, selects the correct APM integration path, and
  generates the exact awsidr CLI commands and configuration the operator runs to
  complete onboarding.
metadata:
  author: awsyshah
  version: "1.0.0"
  summary: "Plans IDR workload onboarding: discovers resources, checks alarm coverage, picks the APM path, and writes dry-run awsidr commands."
  aws-devops-agent-skills.agent-types: "CHAT"
  aws-devops-agent-skills.aws-services: "Amazon CloudWatch, AWS Support"
  aws-devops-agent-skills.technical-domains: "Operations"
---

# IDR Workload Onboarding

Use this skill to guide an operator through onboarding a workload to **AWS
Incident Detection and Response (IDR)**. IDR onboarding traditionally requires
the operator to manually discover resources, choose alarms, wire up any APM
integration, and open a support case. This skill does the discovery and
analysis for them and produces ready-to-run
[`awsidr` CLI](https://github.com/awslabs/CLI-for-AWS-Incident-Detection-and-Response)
commands, turning a multi-week project into a guided session.

> This skill **prepares and pre-fills** the `awsidr` CLI. The CLI — run by the
> operator, in their account, with their confirmation — is what creates the AWS
> Support case and registers the workload with IDR. The skill never opens a
> support case or mutates resources on its own.

## When to Use This Skill

- "Onboard my `payments` workload to IDR."
- "We just bought Unified Operations / Enterprise Support — how do I turn on proactive incident detection?"
- "Which CloudWatch alarms do I need for IDR, and where are my gaps?"
- "We use Datadog / New Relic / Splunk / Dynatrace / Prometheus — how do I connect it to IDR?"
- "Ingest my existing CloudWatch alarms into IDR."
- "Generate the `awsidr` commands to register this workload."

## Prerequisites

- The AWS account has **Enterprise Support (with AWS Incident Detection and
  Response enabled) or Unified Operations** (required for IDR).
- The operator can install and run the open-source `awsidr` CLI
  (`pip install awsidr`) from CloudShell or a local machine.
- The agent has **read** access for discovery:
  `tag:GetResources`, `cloudwatch:DescribeAlarms`, and (optional)
  `config:ListDiscoveredResources`, `cloudformation:ListStackResources`.
- The operator (not the agent) holds the write permissions the CLI needs:
  `cloudwatch:PutMetricAlarm`, `cloudformation:CreateStack`, `events:PutRule`,
  `events:PutTargets`, `support:CreateCase`, `iam:CreateServiceLinkedRole`.

## Workflow

Run these steps in order. Each step has a gate — do not advance until it is met.

- [ ] **Step 1 — Discover the workload.** Group the operator's resources into a
  logical workload. See
  [references/workload-discovery.md](references/workload-discovery.md).
  1. Ask for the workload's grouping signal: a tag pair (e.g.
     `Application=payments, Environment=Production`), a CloudFormation stack, or
     an explicit list of ARNs.
  2. Call `tag:GetResources` (or `config`/`cloudformation`) to enumerate matching
     resources. Present the resource inventory grouped by service.
  3. Confirm the inventory with the operator. If the request already gave the
     grouping signal and discovery found resources, do **not** stop to wait —
     mark the inventory **"to confirm"**, continue through Step 6, and list the
     open questions at the end of the plan. Stop and ask only when there is no
     grouping signal or discovery found nothing.
  - **Gate:** a resource inventory grouped by AWS service, confirmed or marked
    "to confirm".

- [ ] **Step 2 — Assess alarm coverage.** Compare existing CloudWatch alarms to
  the discovered resources and identify gaps. See
  [references/alarm-coverage-review.md](references/alarm-coverage-review.md).
  1. Call `cloudwatch:DescribeAlarms` and enumerate **every** alarm — paginate
     all results and include **both** `MetricAlarm` and `CompositeAlarm` types.
     **Do NOT filter alarms by tag** — alarms are frequently untagged, so a
     tag-based scan under-counts coverage. Tags find *resources* (Step 1);
     alarms are discovered in full and mapped to resources by **metric +
     dimension**.
  2. For each key service (EC2, RDS, EKS, Lambda, ALB, OpenSearch, etc.),
     compare coverage against the best-practice alarm set in the reference file.
  3. Produce a coverage table: resource → alarm present? → recommended alarm →
     gap. Classify each workload resource as **covered**, **partial**, or
     **uncovered**. Before listing any alarm as a gap to *create*, confirm no
     existing alarm already covers that metric + dimension (under any name).
  - **Gate:** a coverage report plus a decision — *ingest existing alarms*,
    *create recommended alarms*, or *both*.

- [ ] **Step 3 — Select the integration path.** Determine how alarms reach IDR.
  See [references/apm-integration-paths.md](references/apm-integration-paths.md).
  Use this decision tree (ask the operator which monitoring tool is the source
  of truth):

  ```
  CloudWatch only ......................... Path D — CloudWatch direct (no APM setup)
  Datadog / New Relic / Splunk Obs /
  PagerDuty ............................... Path A — EventBridge SaaS partner
  Dynatrace / Grafana OSS ................. Path B — Webhook via API Gateway
  Grafana Cloud ........................... Path C — SNS integration
  Anything else (Prometheus, Zabbix, ...) . Not supported by setup-apm
  ```

  Ask whether Grafana is Grafana Cloud or self-hosted Grafana OSS — they use
  different paths. For an unsupported tool, do not invent a `setup-apm`
  config; follow the "Unsupported tools" rule in the reference file.

  Before concluding "CloudWatch only / Path D", **verify** — do not assume. Run
  `events:list-event-buses` (look for partner buses like
  `aws.partner/<provider>.com/...` or custom buses such as `dynatrace-idr-bus`)
  and check for an existing transform Lambda. If an APM integration is already
  deployed, say so and **skip `setup-apm`** — but still generate the APM
  `ingest-alarms` config using the existing custom EventBus ARN.
  Only state "no third-party APM" after this check comes back empty. If the
  operator did not name a monitoring tool and the check finds no APM
  integration, continue with Path D and mark it as an assumption to confirm.

  > Native EventBridge partners (Datadog, New Relic, Splunk Observability) must
  > **not** be routed through SNS. Use the partner event source directly.

  - **Gate:** a selected path (A/B/C/D) and its prerequisites listed for the
    operator.

- [ ] **Step 4 — Generate the awsidr commands.** Produce copy-paste-ready CLI
  config from the confirmed inputs. See
  [references/awsidr-cli-commands.md](references/awsidr-cli-commands.md).
  1. Always generate `register-workload` first (it opens the support case).
  2. Add `create-alarms` (gaps to fill) and/or `ingest-alarms` with the
     CloudWatch alarm ARNs (existing alarms) per Step 2.
  3. For Path A/B/C only: add `awsidr setup-apm` (interactive — no config file)
     with the answers the operator gives at its prompts, then an `ingest-alarms`
     config with a `third_party_apm` block for the APM alerts.
  4. Emit each config as a JSON block with its exact `awsidr ... --config <file>`
     command, in execution order, with `"dry_run": true`. Use only the fields in
     the reference templates. Leave contact details as `{PLACEHOLDER}` for the
     operator to fill — never invent names, emails, or phone numbers.
  - **Gate:** an ordered, ready-to-run command list with all technical values
    filled and only human/contact placeholders remaining.

- [ ] **Step 5 — Validate the plan before hand-off.** Self-check the full plan
  and fix any failure before presenting it:
  - Every discovered resource from Step 1 appears in the Step 2 coverage table
    as covered, partial, or uncovered.
  - The Step 4 command list is consistent with the Step 2/3 decisions: alarms
    marked *ingest* map to `ingest-alarms`, gaps marked *create* map to
    `create-alarms`, and `setup-apm` plus the APM `ingest-alarms` appear only
    for Path A/B/C.
  - `setup-apm` is given without `--config` (it is interactive only), and no
    command uses `--test-mode`.
  - Every config sets `"dry_run": true` and uses only fields from the
    reference templates (`contacts` is not in the `register-workload` config).
  - The command list starts with `register-workload`.
  - Only human/contact fields remain as `{PLACEHOLDER}`; all technical values
    are filled.
  - **Gate:** an internally consistent plan with no unresolved mismatches.

- [ ] **Step 6 — Hand off.** 
  1. Summarize: what was discovered, chosen path, alarms to create vs ingest,
     and the command order.
  2. Tell the operator to run each config with `"dry_run": true` first, check
     the output, then set it to `false` and run it for real. `register-workload`
     opens the support case that starts IDR onboarding.
  3. State what the operator still owns (approving the Service-Linked Role,
     accepting a partner event source, filling contacts).

## Expected Output

A single onboarding plan containing: (1) the confirmed resource inventory,
(2) the alarm coverage table with gaps, (3) the selected integration path and
its prerequisites, and (4) the ordered, pre-filled `awsidr` commands and config
files the operator runs to complete onboarding.

## Success Criteria

- Every discovered resource is classified covered / partial / uncovered.
- Exactly one integration path is selected and justified.
- The command list starts with `register-workload` and is internally consistent
  with Step 2/3 decisions.
- No resource is mutated and no support case is opened by the agent — the plan
  is handed to the operator to execute.
