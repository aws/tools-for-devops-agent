# DynamoDB Throttling Investigation

An AWS Ops Agent (formerly AWS DevOps Agent) skill that names which Amazon DynamoDB throttle ceiling a
request hit and the fix for that ceiling, or, when two readings fit, the check that decides between
them and each reading's fix.

## Purpose

DynamoDB throttles for four documented reasons: a partition exceeded its own limit (3,000 read units
and 1,000 write units per second), a provisioned table or GSI exceeded its provisioned capacity, an
on-demand table or GSI exceeded the table-level quota (L-CF0CBE56 reads, L-AB614373 writes), or an
on-demand table or GSI exceeded the maximum its owner configured. Only the table-level quota is fixed
by a Service Quotas increase, so the common advice "add capacity" is wrong for most throttles.

The skill reads the `ThrottlingReasons` field of the exception when the user has it. When asked to
check, investigate or review, or when an incident is open, it also reads the table configuration
(capacity mode and settings, GSIs, the auto scaling configuration in provisioned mode and the
Contributor Insights state), the eight cause-specific CloudWatch throttle metrics and the aggregate
throttle metrics per table and per GSI, the Contributor Insights reports when the token is
`KEY_RANGE` or `ONDEMAND_RAMP` or a GSI partition key is suspected, and the quota when the token is
`ACCOUNT_LIMIT`: the applied quota, the default and any pending request, in the table's Region and in
each replica Region of a global table. A described symptom is answered from the skill's own rules,
with the live check offered in one line. It returns one verdict token per finding from a closed set,
the evidence behind it and the matching fix.

## Key Capabilities

| Token | Ceiling | Fix | DynamoDB throughput quota increase? (section (j) of `references/RULES-AND-FIXES.md`) |
|---|---|---|---|
| `KEY_RANGE` | one partition's key range | write sharding or a higher-cardinality partition key for one hot key, eventually consistent reads for hot reads, or rate-limiting scans and key-ordered writes for a rolling hot partition; never a pre-warm for one dominant key; in the both-readings cases of section (o) of `references/RULES-AND-FIXES.md`, the check that decides between two readings and each reading's fix | No |
| `PROVISIONED` | provisioned capacity on a table, or on reads from an index, including auto scaling lag | the table's or GSI's own capacity, auto scaling (a higher minimum, a lower target, a higher maximum, every GSI covered), or on-demand | No |
| `GSI_BACKPRESSURE` | a GSI that cannot absorb base-table writes | the GSI's own write capacity or auto scaling when it lacks write capacity; a higher-cardinality partition key when a GSI partition is hot (either capacity mode); in the on-demand ramp case of section (o) of `references/RULES-AND-FIXES.md`, instead a pre-warm of the GSI's warm throughput; in its both-readings cases of section (o), the check that decides between two readings and each reading's fix; for either reason, fewer projected attributes when the GSI's projection is not `KEYS_ONLY` | No |
| `ONDEMAND_MAX` | the owner-set on-demand maximum | raise it or set it to `-1`, after confirming with the owner, who set it on purpose | No |
| `ACCOUNT_LIMIT` | table-level quota (L-CF0CBE56 reads, L-AB614373 writes) | quota increase in the table's Region, and the same write limit in every replica Region of a global table, after the pending-request check, filed by the user or `service-quota-check` | Yes |
| `ONDEMAND_RAMP` | on-demand growth faster than DynamoDB scales, on a table or on reads from an index | pre-warm with warm throughput, or, for traffic that exceeds double a table's previous peak, space the traffic growth over at least 30 minutes | No |
| `INCONCLUSIVE` | nothing decides | escalation packet and the check that would decide | Not known until that check |
| `NOT_A_THROTTLE` | control-plane rate limits, the control-plane concurrency limit (L-1BB77E89), item collection size, connection and other timeouts, slow successful requests, other services' throttling | the real limit and its owner (rule 1 of section (n) in `references/RULES-AND-FIXES.md`) | No DynamoDB throughput quota increase |

The skill states that a DynamoDB throughput quota is raised first, as a prerequisite of a change and
not a fix of the throttle, only when a fix, or a requested change written out in the four-part
answer, sets provisioned capacity or warm throughput to a known value; section (j) of
`references/RULES-AND-FIXES.md`, Quota prerequisite, gives the full condition and the quotas
compared. For example, a table raised from 2,000 to 50,000 WCU, with the table-level write
throughput limit (L-AB614373) at its 40,000 default, gets that prerequisite for that limit. With
no value, it states no quota prerequisite. For a provisioned change with a value, it also asks the
user to compare the Region's provisioned total with the account-level provisioned quota
(L-34F6A552 for reads, L-34F8CCC8 for writes) before applying it (the Region total check in the
same section).

It also runs a proactive review before a peak event, tagging each risk with the ceiling it would
hit. It writes a Markdown report for a live diagnosis (`dynamodb-throttle-<table>-<YYYY-MM-DD>.md`)
or a review (`dynamodb-throttle-review-<account>-<YYYY-MM-DD>.md`), and answers a described symptom
or a sample file in chat with the same verdict lines and no file.

## Constraints

- **Read-only.** Only Describe, List and Get calls.
- **Recommend-only.** The skill names the exact setting, parameter or quota code and value; it never
  changes a table, a scaling policy or a Contributor Insights setting, and never files a quota
  increase.
- **Control-plane only.** No items are read: no `Scan`, `Query`, `GetItem` or `BatchGetItem`, and no
  item sampling. Key-level evidence comes only from Contributor Insights reports, which can show
  partition and sort key values.

## When to use

Use it for any DynamoDB throttle, with or without a table name: throttling while consumed capacity is
below provisioned, `ProvisionedThroughputExceededException`, `ThrottlingException` (including on an
on-demand table), `RequestLimitExceeded`, a reason such as `TableWriteKeyRangeThroughputExceeded`, an
index ARN in a base-table write error, `ThrottledRequests` climbing, throttling at the start of every
spike despite auto scaling, a new on-demand table throttling at launch, a hot partition, "which quota
do I raise", a request to raise table capacity or quota (answered with the four-part answer at the
end of Step 7 in SKILL.md), "write sharding or a bigger table", or a throttling risk review before a
peak.

Boundary with neighbouring skills:

- `dynamodb-data-health-inspection`: items near the 400 KB limit, whether TTL is deleting anything,
  unused indexes and other item-level data health. This skill uses its hot-key finding when one
  exists and never samples items.
- `dynamodb-latency`: p50 and p99 latency, `SuccessfulRequestLatency` alarms, non-connection timeouts without throttle
  events. That skill hands the "which ceiling" question to this one.
- `service-quota-check`: quotas of every other service, Lambda concurrency included, and filing quota
  increases; rule 1 of section (n) in `references/RULES-AND-FIXES.md` names the owner of each
  non-DynamoDB throttle. Use this skill,
  not that one, for a DynamoDB throttle: only the table-level quota is fixed by a Service Quotas
  increase. When the verdict is `ACCOUNT_LIMIT`, the DynamoDB quota code and value are always in this
  skill's report or chat answer (the `ACCOUNT_LIMIT` fix in section (o) of `references/RULES-AND-FIXES.md`, and the four-part answer
  in Step 7 of SKILL.md), and `service-quota-check` also gets
  them when it is installed (the companion-skill note in SKILL.md).
- `aws-db-connectivity-pathtrace`: DynamoDB endpoint reachability and connection timeouts with no
  throttle events.
- `aws-performance-efficiency-review`: a cross-service performance review of an application ("why an
  application is slow, where the latency comes from, what the bottleneck is", in its SKILL.md
  description), with throttling as one symptom among others. Use it for the whole application's
  performance; use this skill to name which DynamoDB throttle ceiling a request hit.
- `live-streaming-event-readiness-review`: "a read-only readiness review of a streaming / OTT platform
  before a large-scale live event" (its SKILL.md description), whose Data & State check DAT1 in that
  skill's `references/best-practices.md` is "DynamoDB warm throughput vs peak". Use it for that
  platform-wide review; use this skill's review mode for the DynamoDB tables of any workload before a
  peak.
- `serverless-operation-review`: "Operational review and troubleshooting for AWS serverless
  workloads" (its SKILL.md description) against the Well-Architected Serverless Applications Lens,
  DynamoDB tables included, and a symptom on one Lambda function. Use it for the whole workload; use
  this skill to name which ceiling a DynamoDB throttle hit, also when the error shows in a Lambda
  function's logs, and for this skill's review mode on DynamoDB tables before a peak. A
  `NOT_A_THROTTLE` finding keeps the owner that rule 1 of section (n) in
  `references/RULES-AND-FIXES.md` names, also for a symptom on one Lambda function.

A question in the same request about items near the 400 KB limit, whether TTL is deleting anything,
unused indexes or latency is handed off as the same-request hand-off rule after the Referred out list
in SKILL.md says, which also names what stays with this skill.

## Prerequisites

- **IAM permissions:** all 20 read actions the skill calls are granted by the AWS managed policy
  `AIDevOpsAgentAccessPolicy`, so the default agent role needs nothing extra. The same actions ship as
  a least-privilege template in `automation/iam-policy.json` for deployments that attach their own
  role (see `automation/README.md`). `servicequotas:RequestServiceQuotaIncrease` is not included on
  purpose: the skill recommends quota increases and never files them.
- **AWS resources:** one or more DynamoDB tables that throttle, or that you want reviewed before a
  peak. Contributor Insights in throttled keys mode on those tables (and their GSIs) lets the skill
  name the hot key; for GSI key skew it reads the GSI's most accessed keys, which Contributor Insights
  holds in accessed and throttled keys mode. Without Contributor Insights the hot key is reported as
  not determinable.
- **Agent:** Ops Agent with the skill uploaded to your Agent Space (Chat tasks and Incident RCA
  agent types).

## Limitations

- It never reads items, so it cannot see item sizes or attribute shapes; those questions go to
  `dynamodb-data-health-inspection`.
- When nothing decides the class and only the aggregates show throttling (for example an exception
  from an SDK that does not return `ThrottlingReasons`, and no cause-specific metric nonzero in the
  window), the verdict is `INCONCLUSIVE`: the likeliest class as a candidate, the check that would
  decide it and an escalation packet (when the packet goes in: "Escalation packet and the inconclusive
  path" in SKILL.md).
- Application code, SDK retry settings and client-side latency are outside what it can read; it asks
  only for what the control plane cannot show: the exact exception text, the SDK version and, in a
  review, the expected peak rate.

## Agent Types

This skill is designed for **Chat tasks** and **Incident RCA** agent types. Select both when
uploading to your Agent Space.

## Uploading to AWS Ops Agent

1. Create the archive from inside the skill directory so `SKILL.md` sits at the top level of the zip:

   ```bash
   cd skills/dynamodb-throttling-investigation
   zip -rD ../dynamodb-throttling-investigation.zip . \
     -x './README.md' './CHANGELOG.md' './.skilleval.yaml' './evals/*' './automation/*'
   ```

   The archive must contain `SKILL.md` at the root plus `references/` and `assets/`. Verify with
   `unzip -l ../dynamodb-throttling-investigation.zip`.

   > Do not zip the parent directory. Running `zip -r` from `skills/` wraps every file in a
   > `dynamodb-throttling-investigation/` prefix; the upload still succeeds and the skill
   > activates, but reference files are retrieved by their manifest paths
   > (`references/REFERENCE.md`, `references/RULES-AND-FIXES.md` and `references/LINKS.md`), which
   > no longer match the stored paths. Every reference read then
   > fails with `Failed to get skill resource` and the skill runs on `SKILL.md` alone, with no error
   > surfaced at upload time.

2. In the Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab, then
   **Add skill** -> **Upload skill**, and drop the zip (max 6 MB).
3. Select the agent types **Chat tasks** and **Incident RCA**.
4. For CI/CD, the Asset API manages the same upload programmatically; see "Managing a skill
   end-to-end" in the AWS Ops Agent User Guide.

The `automation/iam-policy.json` template (excluded from the zip) is applied to the connected-account
role separately; see `automation/README.md`.

## How to Use This Skill

Describe the throttle or the review in natural language; you do not need to name the skill. Pasting
the exception, including its `ThrottlingReasons`, gives the fastest answer.

### Chat

```
"My DynamoDB writes are throttled but consumed capacity is way below provisioned. What is going on?"
"We moved the orders table to on-demand and still see ThrottlingException."
"Which DynamoDB quota do I need to increase to stop throttling?"
"Review my DynamoDB tables for throttling risk before our launch next Friday."
```

### Incident RCA

```
"Checkout writes to DynamoDB started failing with ProvisionedThroughputExceededException at 14:05 UTC. Which limit did we hit?"
"ThrottledRequests spiked on the orders table during the launch. Find the ceiling and the fix."
```

## Non-production disclaimer

This skill is sample code, not intended for production use without additional review and testing.
Users should validate in a non-production environment first.

This skill is **read-only, recommend-only and control-plane only**. It never changes a table, a
scaling policy, a Contributor Insights setting or a quota, and never reads items (the Contributor
Insights reports it reads can show partition and sort key values). Capacity, warm
throughput and quota changes it recommends can raise cost (warm throughput cannot be decreased once
raised, and a proactive increase is billed), so review every recommendation before applying it.
