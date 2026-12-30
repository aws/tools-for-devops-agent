# Changelog

## 1.0.4 - 2026-12-30

- README: rewrote "Uploading to AWS Ops Agent": Option A (recommended) adds the skill from the Skills Catalog; Option B uploads a zip for customization, with the zip command and expected structure (32 files). Agent types: **On-demand** (`CHAT`), **Incident Triage** (`INCIDENT_TRIAGE`), **Incident RCA** (`INCIDENT_RCA`), **Incident Mitigation** (`INCIDENT_MITIGATION`), **Evaluation** (`PREVENTION`), **Code Change Risk Analysis** (`RELEASE_READINESS_REVIEW`), the names the web app shows, instead of `Chat tasks` and `All agents`. Removed the Import from GitHub and Asset API options.

## 1.0.3

- Four further tier corrections, from auditing the 120 `mutating-reversible` runbooks whose effect step analysis could not fully see, against each runbook's AWS documentation:
  - `AWSSupport-ContainS3Resource` (destructive): blocks all access to the bucket and does not guarantee restoring the previous state.
  - `AWSSupport-ModifyRDSSnapshotPermission` (destructive): its `remove` and make-private paths revoke snapshot access the runbook did not grant.
  - `AWSEC2-SQLServerDBRestore` (destructive): resets the SQL Server SA password on every run, and the restore can overwrite an existing database.
  - `AWSResilienceHub-IncreaseVolumeSizeEbsSOP_2020-05-26` (destructive): grows an EBS volume, and a volume's size cannot be decreased again.
- Two tier corrections from reading the document bodies of runbooks that have no published reference page:
  - `AWSSQLServer-Restore` (destructive): its restore path overwrites the named live database with the backup state; the logic lives in a script the document downloads from S3 at run time, invisible to step analysis.
  - `AWSEC2-RestoreSqlServerDatabaseWithVss` (destructive): when the optional `TargetDatabaseName` is left empty, it re-points the live source database to snapshot files, rolling it back in place with no documented undo.
- Tier correction for `AWS-RunPacker` (destructive), decided by the Systems Manager service team: its `Force` option is Packer's `-force`, which removes same-name artifacts of previous builds, deregistering AMIs the run did not create; a parameter-selected destructive path sets the tier, as it does for `AWSSupport-ModifyRDSSnapshotPermission`. Also recorded, as service-team decisions: `AWSSupport-ContainEC2Instance` stays `mutating-reversible` (its documented Release action restores the recorded security groups), and the instance-store-loss warnings on `AWSSupport-StartEC2RescueWorkflow` and `AWSSupport-UpgradeWindowsAWSDrivers` do not change their tiers (that loss is inherent to stopping any instance, which the catalog tiers as reversible).
- Renamed the product in prose from AWS DevOps Agent to AWS Ops Agent in the README, the SKILL.md summary and the execution chapter, following the repository-wide rename: the README's first mention reads "AWS Ops Agent (formerly AWS DevOps Agent)", and every later prose mention is "AWS Ops Agent". Literal names are preserved: metadata keys (`aws-devops-agent-skills.*`), documentation and repository URLs, and the `AIDevOpsAgentAccessPolicy` policy name.
- Fixed the rule that produced these under-tiers, not just the data points: the discovery chapter's guidance for classifying runbooks with unreadable scripts now says the `mutating-reversible` floor is not a verdict — when the description or parameters mention emptying, expiring, deleting, restoring or resetting something pre-existing, treat the runbook as `destructive` until its documentation shows otherwise.

## 1.0.2

- Catalog: `AWSSupport-EmptyS3Bucket` is now tiered `destructive` instead of `mutating-reversible`. Its own API calls are `Put*`. Its AWS reference page states that the lifecycle rules it updates permanently delete the objects and versions in the bucket. Versions under S3 Object Lock are not deleted. The stricter approval and `--max-concurrency 1` defaults therefore apply. Category counts in `runbook-catalog.md` are updated to match (#307).

## 1.0.1

- Added a Demo videos subsection to the README's "How to Use This Skill" section, linking two demo recordings hosted as GitHub attachments. Only README text changes; the published skill package gains no files.

## 1.0.0

- Initial version: one Systems Manager skill with a routing table, a shared safety contract and task chapters loaded on demand.
- Automation chapters: runbook discovery (catalog of 485 AWS-owned runbooks published 2026-11-04 by symptom category and target resource type, with descriptions, required parameters and risk tiers; Region confirmation with `DescribeDocument`; fallback search of account-owned runbooks), execution (rate-controlled, alarm-protected start commands for a person to run; monitoring and diagnosis from step status; worked examples from real executions), and hardening (static review with checks backed by public Systems Manager and IAM documentation, and a hardened document).
- Review round 1: corrected risk tiers — a script in an attachment or embedded in an `aws:createStack` template is now analysed or treated as not inspectable (at least `mutating-reversible`), fixing 49 catalog entries; added the `Resume` signal for `aws:pause` steps; the review agent detects multi-account runs from `AutomationType: CrossAccount` and compares absolute `MaxConcurrency` against the resolved target count.
- Review round 3: tier corrections for `AWSSupport-RequestSageMakerLimitIncrease` (destructive; an approved quota increase cannot be reversed) and `AWSSupport-TroubleshootMSKClusterConnection` (mutating-reversible; it deletes only resources its own temporary stack created).
- Review round 4: the trigger boundary stays with the maintainers' scope — general service symptoms require Automation or runbook intent, Systems Manager-specific symptoms trigger directly; eval results regenerated on this version.
