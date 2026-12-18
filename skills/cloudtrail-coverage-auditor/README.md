# CloudTrail Coverage Auditor Skill

A skill for AWS Ops Agent (formerly AWS DevOps Agent) that answers, for one AWS account, which API
activity CloudTrail is capturing today and which S3 buckets, Lambda functions
and DynamoDB tables have no data event record anywhere, so an audit team can
state what is and is not covered. It is **read only**: it reports the exact
operator change for each gap and never applies it.

## Purpose

CloudTrail configuration questions from auditors ("what exactly is being
logged?") have a precise answer that depends on trail scope, event selectors,
Region, logging state, delivery health and, in an organization, a trail owned by
another account. Without a fixed procedure the answer varies from run to run and
stops at "no data events configured" instead of naming the resources that have
no record. This skill runs the same 20 check matrix every time, resolves every
in scope resource to one of five coverage states, models an organization trail
the agent cannot read as an explicit unverified state with the ARN and command
the operator needs, always states the Event history limit and how automated
activity is attributed, and returns a rating an auditor can quote.

By default the skill checks against a built in baseline: multi Region
management logging with global service events, data events for the baseline
resource types present in the account, log file validation, healthy delivery,
and Insights noted. When the user supplies a required resource list it checks
that list and rates against it.

### Gap measured against the base agent

Measured on 2026-10-21 against a test account holding a single Region trail
(no global service events, no data events, no Insights, no log file
validation), an account wide management trail and an organization trail owned
by the management account. Three customer prompts, two runs each, base DevOps
Agent without a skill:

1. Facts were correct in every run; the agent knows the APIs.
2. The same prompt ("audit our CloudTrail for our auditors") produced a 3.9 KB
   answer with 5 checks per trail in one run and an 18.6 KB answer with 15 or
   more checks per trail in the next. The check set changed 3x and the length
   5x between identical runs.
3. 0 of 6 runs listed which S3 buckets, Lambda functions or DynamoDB tables
   therefore have no data event record. Every run stopped at "no data events
   configured".
4. 0 of 6 runs mentioned the 90 day Event history limit or how service and
   service linked role activity is attributed, both named in the request that
   motivated the skill.
5. The organization trail was called "opaque from this account" in every run,
   with no ARN and no command the operator could use to confirm it. Inside
   AWS Ops Agent neither the base agent nor the skill can read the organization
   trail's selectors from a member account: the agent's AWS tool blocks cross
   account ARNs before the request reaches AWS, even though the CloudTrail API
   permits the call with the full trail ARN (verified from the CLI). The
   skill's value is that it records the exact ARN and the `GetEventSelectors`
   command for the operator and models the result as an explicit
   `CoveredByOrgTrail-Unverified` state instead of saying "I can't inspect it".
6. "Covered by the organization trail, not verified" was never a distinct state
   from "covered nowhere".

The skill fixes this with a 20 row check matrix that runs identically every
time, a per resource coverage state, an explicit unverified state for the
organization trail with the operator's ARN and command, mandatory Event history
and attribution notes, and a rating an auditor can quote.

## Key Capabilities

- Trail inventory across every enabled Region with shadow trails de duplicated
  by ARN, plus CloudTrail Lake event data stores as coverage sources
- Organization trail attempted with the full trail ARN (never the name); when
  the agent's AWS tool blocks the cross account read, the affected resources
  are `CoveredByOrgTrail-Unverified` and Next Steps carries the ARN and the
  `GetEventSelectors` command for the operator
- Per resource coverage state for every S3 bucket, Lambda function and DynamoDB
  table in scope: `Covered`, `CoveredByOrgTrail-Unverified`, `Uncovered`,
  `Unknown`, `NotApplicable`, with the covering trail and selector note; a
  `Covered` row keeps its narrowing in the state, for example `Covered (write
  only)` or `Covered (excludes service-initiated events)` when the covering
  data event selector drops AWS service and service linked role activity
- Basic and advanced event selector semantics (type wide values, bucket and
  prefix ARNs, `StartsWith`, `NotStartsWith`, `readOnly`, `eventName`
  allowlists including the multipart upload and `DeleteObjects` gap)
- Fixed 20 check matrix: management scope, global services, read and write,
  source and service event exclusions (evaluated on data event selectors, the
  only place a trail accepts them), data events per type, selector precision,
  Insights, stopped trails that removed coverage, delivery errors and recency,
  log file validation, KMS, destination bucket posture, organization trail
  readability and whether it reaches this member (including an organization
  trail homed in an opt in Region the member has not enabled), Event history
  and attribution notes
- Required list mode: the user names buckets, functions and tables; each is
  reported as captured, not captured, or not found
- Inline data mode: paste trail, selector or status output with no account
  access and get the same evaluation, labelled `SUPPLIED DATA`
- Rating `Healthy`, `Attention`, `AtRisk`, `Indeterminate` with a one line
  Bottom line, and the exact operator change for every finding

## Prerequisites

An AWS Ops Agent Space with the target account configured as a cloud source.

**No additional IAM permissions are required.** Every call is a read and every
one is granted by the AWS managed
[`AIDevOpsAgentAccessPolicy`](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html)
(checked against policy version v16 on 2026-11-18; every action below is present):

- `cloudtrail:DescribeTrails`, `cloudtrail:ListTrails`,
  `cloudtrail:GetTrailStatus`, `cloudtrail:GetEventSelectors`,
  `cloudtrail:GetInsightSelectors`, `cloudtrail:ListEventDataStores`,
  `cloudtrail:GetEventDataStore` (`cloudtrail:GetTrail` is granted but never
  called; `DescribeTrails` returns every field used)
- `s3:ListAllMyBuckets`, `s3:GetBucketLocation`, `s3:GetBucketVersioning`,
  `s3:GetBucketObjectLockConfiguration`, `s3:GetBucketPublicAccessBlock`
- `lambda:ListFunctions`, `dynamodb:ListTables` (list calls only; the agent
  guardrail cancels `dynamodb:DescribeTable` as mutative and `lambda:GetFunction`
  is denied, neither is needed)
- `organizations:DescribeOrganization`,
  `organizations:ListDelegatedAdministrators`, `ec2:DescribeRegions` (with
  `AllRegions=true`, which also returns each Region's opt in status;
  `account:ListRegions` is not in the policy and is not needed)
- Optional context: `kms:DescribeKey`, `logs:DescribeLogGroups`, `iam:GetRole`
- Only when a required list names them: `sns:GetTopicAttributes`,
  `sns:ListTopics`, `sqs:ListQueues`, `sqs:GetQueueAttributes`

There is no CloudFormation template to deploy and no
`--additional-permissions-file` for the skill evaluation tool. Full table:
[references/permissions.md](https://github.com/aws/tools-for-devops-agent/blob/main/skills/cloudtrail-coverage-auditor/references/permissions.md).

The skill never calls `CreateTrail`, `UpdateTrail`, `DeleteTrail`,
`PutEventSelectors`, `PutInsightSelectors`, `StartLogging`, `StopLogging`,
`LookupEvents`, or any S3, KMS, Lambda, DynamoDB or Organizations write.

## Agent Types

This skill is used by the following agent type (selected in the Operator Web App
at upload time):

- **Chat tasks**: on demand questions such as "audit our CloudTrail
  configuration for our auditors" or "would CloudTrail record an object delete
  in our buckets".

If your Agent Space does not list **Chat tasks**, select **All agents**. Nothing
in the skill depends on a particular agent type.

## Uploading to AWS Ops Agent

**Option A: Import from GitHub (recommended)**

If you have a [GitHub connection configured](https://docs.aws.amazon.com/devopsagent/latest/userguide/connecting-to-cicd-pipelines-connecting-github.html)
in your Agent Space, import the skill directly. In the AWS Ops Agent web app, go
to Settings, Add Skill, Import from repository, then point to the
`skills/cloudtrail-coverage-auditor` directory. See
[Importing a skill from a repository](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills).

> **Note:** You cannot connect the `aws` GitHub organization directly because the GitHub connection setup requires admin rights on the organization. Connect your personal GitHub account instead; once a connection exists you can import skills from any public repository, including this one.

**Option B: Upload as a zip file**

1. Zip the `cloudtrail-coverage-auditor/` directory (only allowed extensions):
   ```bash
   cd skills
   zip -r cloudtrail-coverage-auditor.zip cloudtrail-coverage-auditor/ -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' '*/CHANGELOG.md' '*/evals/*'
   ```
2. In the AWS Ops Agent web app, open the **Skills** page.
3. Choose **Add skill**, then **Upload skill**.
4. Drop the `cloudtrail-coverage-auditor.zip` file (max 6 MB).
5. Select the agent type **Chat tasks**, or **All agents** if your space lists a different set.
6. Choose **Upload**.

**Option C: Upload via the Asset API**

Use the AWS Ops Agent Asset API to manage skills from CI/CD. Assign the skill
to the `CHAT` agent type. See
[Managing a skill end-to-end](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-managing-assets.html#managing-a-skill-end-to-end).

For more details, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#creating-skills)
in the AWS Ops Agent User Guide.

## How to Use This Skill

Describe the task in natural language. You do not need to name the skill.

- "Audit our CloudTrail configuration in this account. Our auditors need to know exactly what is and is not being captured."
- "If someone deletes an object from one of our S3 buckets or invokes a Lambda function, would CloudTrail record it? Check our trails."
- "Review the trail prod-single-region-trail and tell me what visibility gaps it has."
- "Our audit requires data event logging on these resources: S3 bucket finance-reports, Lambda function payroll-export, DynamoDB table employees in us-east-1. Check which of them CloudTrail actually captures today."
- "We are a member account in an AWS organization. Which part of our CloudTrail coverage comes from the organization trail, and can our auditors rely on Event history instead of a trail?"
- "Check CloudTrail coverage for us-east-1 only. Is anything in that Region not being logged, and are the logs actually being delivered?"
- "Here is our trail config, we have no console access right now. Tell me which of these buckets and functions have data events logged. [paste DescribeTrails and GetEventSelectors output]"
- "Evaluate this advanced event selector for our audit. [paste AdvancedEventSelectors JSON]"

The agent reads configuration through its native AWS tooling under the Agent
Space role and returns a Markdown report with a rating, a Bottom line, a trail
inventory, a per resource coverage table, severity ordered findings with the
operator change for each, the 20 row check matrix, what auditors should know,
what was not assessed, and next steps.

## Scope boundary versus adjacent skills

- `cloudtrail-cost-optimization` answers what CloudTrail costs and where the
  waste is; this skill answers what CloudTrail is not recording. The two read
  the same trail and selector fields and ask opposite questions: the cost skill
  finds the paid second copy and the scope that can be narrowed, this one
  confirms that at least one copy of every class of activity still exists and
  is delivered. Run the cost skill to cut spend, this one to confirm nothing
  an auditor needs was cut.
- `unified-security-cost-optimizer` is the custom agent that reduces spend on
  CloudTrail, Config and GuardDuty by routing to their cost skills; this skill
  is not part of that agent and never estimates a saving.
- Hand off: when the user asks about cost, whether duplicate trails are waste,
  or data event volume charges, the agent should use
  `cloudtrail-cost-optimization` instead of this skill. Inside this skill a
  second trail recording the same events is reported as a count ("recorded by
  N trails; coverage is not affected"), never as a finding, with no dollar
  figure. A stopped trail or a KMS or RDS source exclusion whose events another
  trail records is INFO here, not a gap, so a customer who followed the cost
  skill's advice does not get it reversed by this one.
- CIS and FSBP control scoring is Security Hub's job. This skill does not score
  controls; it reports configuration and per resource coverage.
- Log content analysis ("who deleted this bucket", "find the event") is the
  base agent's infrastructure change investigation. This skill reads
  configuration and status only; it never calls `LookupEvents` or reads a log
  file.
- S3 destination bucket resiliency (versioning, replication, Object Lock) is
  `storage-s3-resiliency-expertise`; this skill reports bucket posture on the
  trail destination only as INFO context.

## Limitations

- Control plane only. The skill reads trail, selector and status fields and
  resource inventories; it never reads a log file or Event history content.
- Baseline resource types are S3 general purpose buckets (`AWS::S3::Object`),
  Lambda functions and DynamoDB tables, the three types basic event selectors
  support. Advanced only types (`AWS::S3Outposts::Object`,
  `AWS::S3Express::Object`, `AWS::S3::AccessPoint`, `AWS::SNS::Topic`,
  `AWS::SQS::Queue`, `AWS::Cognito::IdentityPool`, `AWS::EKS::Cluster` and
  others) are not inventoried unless the user's required list names one; the
  report lists them as not assessed.
- DynamoDB streams are not separate rows: selecting a table logs its stream
  events by default, so the table row answers the stream question. Stream
  presence is not read (`DescribeTable` is cancelled by the agent guardrail); a
  one line note states that stream events follow the table's data events.
- Single account view. From a management or delegated administrator account the
  review covers that account's resources; organization trail data resources
  naming other accounts are reported as covering resources outside this account.
  An organization wide sweep is not part of this version.
- From a member account inside AWS Ops Agent, the organization trail's status
  and selectors cannot be read: the agent's AWS tool rejects cross account ARNs
  before the call reaches AWS, so `CoveredByOrgTrail-Unverified` is the normal
  result for every resource the organization trail could cover, and the rating
  caps at `Attention`. The CloudTrail API itself permits the read with the full
  ARN; the operator runs `aws cloudtrail get-event-selectors --trail-name <full
  ARN>` from the CLI or the management account to resolve the rows. The skill
  still makes the one ARN call so a future tool change is picked up. The same
  block applies to `DescribeTrails` with a `trailNameList` that contains the
  organization trail ARN (the call then returns nothing, so the own trails are
  lost too) and to `GetTrail` by that ARN; the skill calls `DescribeTrails` per
  Region with no `trailNameList` and never calls `GetTrail`.
- Inside AWS Ops Agent the report is rendered by the Context Gatherer subagent.
  The chat agent may relay a summary; the full report (Resource Coverage table,
  20 row Check Matrix, Not Assessed) is in the subagent's output. Ask "show the
  full report" to get it unchanged. The relay rule is in SKILL.md; the report
  itself carries no note to the parent.
- Pasted data (no account access) prompts are answered by the chat agent
  directly, so the skill applies only if the chat agent can load it. The chat
  agent's `skill_read` may report the skill as not found (observed when the
  asset had just been uploaded); the answer is then the base agent's. In this
  mode the account id comes from the supplied ARNs or is reported as not
  supplied; it is never invented.
- Cross account S3 buckets touched by this account's principals are logged by
  an `arn:aws:s3` selector but are not in this account's inventory and are not
  listed.
- Delivery recency thresholds (1 hour INFO, 24 hours HIGH) are heuristics;
  CloudTrail delivers about every 5 minutes but does not guarantee it, and quiet
  Regions can legitimately show older timestamps.
- The multipart upload and `DeleteObjects` gap in `eventName` allowlists is
  derived from the S3 event name list in the CloudTrail documentation; no AWS
  page states it as a caveat.
- Point in time: the report is valid for the configuration at evaluation time.

## Design decisions

- Organization trail wildcard data selectors (`arn:aws:s3`, `arn:aws:lambda`,
  `arn:aws:dynamodb`) cover resources in every member account; explicit ARN
  selectors cover only the named resource. An organization trail logs events
  for the management account and all member accounts, and the "all current and
  future" selector form is evaluated per account ([organization
  trails](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/creating-trail-organization.html),
  [logging data events](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/logging-data-events-with-cloudtrail.html)).
- Service initiated event exclusions (`eventType`, `userIdentity.arn`) are
  evaluated on data event selectors for trails, because that is the only
  selector type on which a trail accepts those fields; only event data stores
  accept them on management selectors
  ([AdvancedFieldSelector](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_AdvancedFieldSelector.html)).
  A covered resource under such a selector is labelled `Covered (excludes
  service-initiated events)` and D1 to D3 are `PASS (narrowed)`, not `PASS`.
- An organization trail homed in an opt in Region contributes nothing to a
  member that has not enabled that Region; the skill reads the member's
  `OptInStatus` with `ec2:DescribeRegions AllRegions=true` and downgrades the
  trail's rows ([organization trails](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/creating-trail-organization.html),
  [opt in Regions](https://docs.aws.amazon.com/accounts/latest/reference/manage-acct-regions.html)).
- The baseline type set is S3 objects, Lambda functions and DynamoDB tables,
  the three types basic event selectors support; advanced only types (SNS,
  SQS, Cognito, EKS and others) are evaluated only when the user names them
  ([DataResource](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_DataResource.html)).
- `Uncovered` is HIGH in baseline mode and CRITICAL only in required list mode,
  where the user has stated the resource must be logged; blind spots
  (`Unknown`, `CoveredByOrgTrail-Unverified`) cap the rating at `Attention`
  and are never written as gaps.
- CloudTrail Lake event data stores with status `ENABLED` count as coverage
  sources, labelled `(event data store)` so an auditor can tell a trail from
  Lake; log file validation and delivery checks apply to trails only
  ([GetEventDataStore](https://docs.aws.amazon.com/awscloudtrail/latest/APIReference/API_GetEventDataStore.html)).
- Delivery recency uses 1 hour (INFO) and 24 hours (HIGH); CloudTrail delivers
  about every 5 minutes but does not guarantee it, so a quiet Region is a note,
  not a failure ([how CloudTrail works](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/how-cloudtrail-works.html)).
- The multipart upload and `DeleteObjects` gap in `eventName` allowlists is
  derived from the S3 event name list and is reported as a consequence of that
  list, not as an AWS stated caveat
  ([S3 CloudTrail events](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)).

## Non-production disclaimer

> ⚠ This skill is sample code, not intended for production use without additional
> review and testing. Users should validate in a non-production environment first.
