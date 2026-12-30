# Resilience Review Skill

A skill for AWS Ops Agent (formerly DevOps Agent) that reviews the resilience of one workload, whatever
its architecture: high availability for a service or Availability Zone failure,
and disaster recovery (DR) for a Region failure or bad data. It checks every layer
of the workload read-only, says where it stands today for each failure scenario,
turns business answers into RPO and RTO targets, picks the cheapest strategy that
meets them, and proposes the first tests that prove recovery works.

## Purpose

Most teams that ask "how do we survive a Region failure?" have no RPO, no RTO and
no strategy yet. AWS Resilience Hub is the AWS service for resilience
assessments, findings and tests, and it needs those targets as a resilience
policy. This skill starts that conversation and gets the team ready to onboard;
it never competes with Resilience Hub. When the workload is already a Resilience
Hub service, the skill uses its policy, findings and test results instead of a
separate assessment. Without the skill, the agent is good at
listing configuration gaps, but it tends to:

- skip the choice of strategy, or pick one stricter (and more expensive) than the
  targets need;
- recommend expensive options without a cost warning;
- stop at "fix these settings" without a test that proves recovery works.

This skill adds the planning and the proving.

## Key capabilities

- Positions AWS Resilience Hub as the source of truth: when the workload is
  already a Resilience Hub service, it uses its policy, findings and test results
  instead of a separate assessment, and recommends its tests; otherwise it ends
  by recommending onboarding to Resilience Hub, with the scoping sheet as the
  handoff.
- Separates four scenarios (single node failure, AZ failure, Region failure, bad
  data) and states which protection covers which.
- Treats disaster recovery as part of resilience: high availability covers the
  single node and AZ scenarios, disaster recovery the Region and bad-data scenarios.
- Pre-fills a resilience scoping or criticality sheet when the user gives one (or
  its column headers): one CSV row with the user's headers, RTO, RPO and recovery
  approach as the setup delivers them today, labelled "today, to confirm", and the
  business columns left empty, ready for the business owners to confirm or
  correct.
- Separates source-of-truth data from rebuildable data (for example caches), so
  effort goes where data can actually be lost.
- Maps RPO and RTO per tier to one of the four Well-Architected strategies, and
  explains why the cheaper one is enough when it is.
- Finds the workloads in the account when none is named (CloudFormation stacks,
  myApplications, resource groups, shared tags) and asks which one to assess.
- Maps and checks every layer of the workload read-only: entry and routing
  (Route 53, CloudFront, API Gateway, load balancers), compute (EC2, Auto Scaling,
  Amazon ECS, Amazon EKS, AWS Lambda, Step Functions), data (RDS, Aurora, DynamoDB,
  ElastiCache, MemoryDB, DocumentDB, Neptune, Redshift, OpenSearch), storage (EBS,
  EFS, FSx, S3), messaging and events (SQS, SNS, Kinesis, MSK, EventBridge),
  identity (Cognito)
  and shared dependencies (network, secrets, KMS keys, container images,
  certificates, IaC, service quotas). Any other service gets six generic questions.
- Starts the answer with where the workload stands today, marking each scenario
  as covered, partly covered or not covered.
- Proposes restore tests, AWS FIS failure tests and failover drills.
- Returns the full report in the chat. When asked for a report, it also saves it
  as an artifact, `resilience-review-<workload>-<YYYY-MM-DD>.md`, where the runtime
  supports artifacts.
- Hands off to `aws-backup-coverage-review` for account-wide backup audits,
  `storage-s3-resiliency-expertise` for S3 buckets, `service-quota-check` for quotas
  in the recovery Region and `msk-operations` for Amazon MSK.

## Prerequisites

The skill uses up to 89 read-only IAM actions. The Ops Agent managed policy
`AIDevOpsAgentAccessPolicy` already allows 85 of them; this was checked with
`iam:SimulateCustomPolicy`. The four it does not allow are optional: without them
the skill says what it could not read. Without `lambda:GetFunction` it uses
`lambda:GetFunctionConfiguration` instead, and without `drs:DescribeSourceServers`
it reports Elastic Disaster Recovery as not checked. `kafka-cluster:Connect` and
`kafka-cluster:DescribeTopic` let it read the replication factor of Amazon MSK
topics; the template below does not grant them, so topic replication is reported
as not checked unless you allow them yourself. To grant the first two, deploy
the `EnableResilienceReview` parameter in
[cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml)
on the role of each Agent Space where the skill is installed. The template scopes
`lambda:GetFunction` to the functions in the account. Besides where the code
lives, `GetFunction` returns a link to download each function's deployment
package, valid for 10 minutes, so the agent can read function code. If that is
not acceptable, set `EnableResilienceReview` to `'false'`: the skill then uses
`lambda:GetFunctionConfiguration` and reports Elastic Disaster Recovery as not
checked.

## Limitations

- One workload at a time. It does not audit the whole account.
- It does not run failovers, restores or FIS experiments. It proposes them.
- It does not quote prices it has not checked. It names cost levels and known traps.
- Amazon S3 and account-wide AWS Backup coverage are handed off to other skills.

## Agent types

- **On-demand** (`CHAT`): conversational questions about DR for a workload.

## Uploading to AWS Ops Agent

Grant the IAM permissions in [Prerequisites](#prerequisites) first, or add the skill as **Inactive** until it's done. You can add this skill in two ways:

| Option | Agent type | Can you edit it? | Updates |
|---|---|---|---|
| A. Skills Catalog (recommended) | **On-demand** (`CHAT`), set by the skill | No | **Sync** on the skill's row |
| B. Zip upload | You choose at upload; **On-demand** recommended | Yes: files and agent types | Re-upload a new zip |

This skill answers disaster recovery questions for a workload when you ask, so target **On-demand** only. **Generic** would load it for every agent type, incident triage and RCA included, and add context those agents don't need.

### Option A: Add from the Skills Catalog (recommended)

You don't need a GitHub account or a zip file. The catalog copy keeps the published name, description, files, and agent type.

1. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
2. Next to **Add skill**, choose **Browse catalog**.
3. In **Find skills**, enter `resilience-review`, or filter by AWS service **AWS Backup**.
4. Choose **Details** and check that the agent type is **On-demand**.
5. Optional: to add the skill without activating it, choose the dropdown arrow next to **Add to agent space** and set **Status** to **Inactive**.
6. Choose **Add to agent space**. When the button shows **Installed**, choose **View in Skills**.

Catalog skills don't update automatically. To get a newer version, choose **Sync** on the skill's row. Your operator role needs the `AIDevOpsOperatorAppAccessPolicy` AWS managed policy, or the catalog and asset actions listed in [Skills Catalog](https://docs.aws.amazon.com/devopsagent/latest/userguide/devops-agent-skills-skills-catalog.html).

### Option B: Upload as a zip file (customizable)

Use this option to change the skill, for example to add your own checks to `references/checks-by-layer.md`, or to choose different agent types.

1. Clone the repository, make your changes under `skills/resilience-review/`, and build the zip from `skills/`. Delete any old archive first so removed files don't linger in it:

   ```bash
   git clone https://github.com/aws/tools-for-devops-agent.git
   cd tools-for-devops-agent/skills
   rm -f resilience-review.zip
   zip -r resilience-review.zip resilience-review/ \
     -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' \
        '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' \
     -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' \
        '*/CHANGELOG.md' '*/evals/*'
   unzip -l resilience-review.zip | tail -1   # expect 6 files
   ```

2. Check that the zip has this structure:

   ```text
   resilience-review.zip
   └── resilience-review/
       ├── SKILL.md                          # required: frontmatter with name and description
       ├── assets/
       │   └── report-format.md
       └── references/
           ├── checks-by-layer.md
           ├── dr-strategies.md
           ├── scoping-sheet.md
           └── testing.md
   ```

   The zip leaves out `evals/`, `.skilleval.yaml`, `CHANGELOG.md`, and `README.md`.

3. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
4. Choose **Add skill**, and then choose **Upload skill**.
5. Drag and drop `resilience-review.zip`, or browse to it.
6. For **Agent Type**, clear **Generic** and select **On-demand**.
7. Review the validation results, and then choose **Upload**.

If you also added the catalog copy, delete one of them. Agents might use only one of two skills that share a name. For more information, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#uploading-a-skill).

## How to use this skill

Ask in plain words. You do not need to name the skill.

- "We run our customer portal in eu-central-1. We want disaster recovery if the
  Region fails. Where do we start?"
- "Our order data needs RPO 15 minutes and RTO 1 hour. Which DR strategy fits?"
- "Assess the DR readiness of the booking-api stack and give me a report."
- "How well would our workloads in eu-west-1 survive a disaster?" (it lists the
  workloads it finds and asks which one to assess first)
- "We run our API on ECS in us-east-1. Where do we start with disaster recovery?"

## Related skills

- `aws-backup-coverage-review` — account-wide AWS Backup coverage audit. This skill
  hands off to it instead of repeating it.
- `storage-s3-resiliency-expertise` — S3 bucket versioning, replication and Object
  Lock review.
- `service-quota-check` — quotas in the recovery Region.
- `rds-operation-review`, `ecs-operation-review`, `aws-eks-operations-review` —
  best-practices reviews of one service. Use them for a full review of that service;
  use this skill for "would the workload survive a disaster, and where do we start".

## Non-production disclaimer

This is sample content, not intended for production use without additional review
and testing. Validate it in a non-production environment first. You are responsible
for testing, securing and optimizing it for your own use.
