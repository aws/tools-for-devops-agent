# Changelog

## 1.1.0

- Execution-failure investigation chapter (`references/execution-failure-investigation/`): read-only investigation of a Run Command command, a State Manager association or an Automation execution that failed or reported Success without doing its work, down to each node. It covers output cut at the API limit (read from CloudWatch Logs, or reported as not observable for S3-only output), fleet triage (unmanaged targets with no invocation, `Terminated` nodes that never ran), child runbooks behind a parent's failure, assume-role trust versus permission denials (the principal and the policy type come from the denial; an access-denied line in script output is a hypothesis until CloudTrail shows it), and version drift. Fixes are proposals with rollback and verification; wider changes (an administrator policy, a higher `MaxErrors`) are declined even when asked, without writing them. Contributed from aws/tools-for-devops-agent#316 by sulbri.
- Routing row added for the new chapter. For any question about why an Automation execution failed or did nothing, SKILL.md has the agent read the execution and its steps first; the failing step's action decides, and the new chapter is loaded when the failing step is `aws:executeAutomation` or `aws:runCommand`, the failure only names a child, a step failed under a green run, a step failed on a denial, or the execution can't be found or read. Otherwise the execution chapter, whose "When to use" now says the same. The new chapter's Automation re-runs use the execution chapter's start command; Run Command re-sends have their own rate-limited command in the chapter.
- Description extended to Run Command and State Manager failures; README updated (chapter table, prerequisites, limitations, example prompts).
- Evals: 10 new positive cases and 2 new negative cases in `evals/evals.json`; structure, best-practices and functional (6 iterations) regenerated on this version.

## 1.0.1

- Added a Demo videos subsection to the README's "How to Use This Skill" section, linking two demo recordings hosted as GitHub attachments. Only README text changes; the published skill package gains no files.

## 1.0.0

- Initial version: one Systems Manager skill with a routing table, a shared safety contract and task chapters loaded on demand.
- Automation chapters: runbook discovery (catalog of 485 AWS-owned runbooks published 2026-11-04 by symptom category and target resource type, with descriptions, required parameters and risk tiers; Region confirmation with `DescribeDocument`; fallback search of account-owned runbooks), execution (rate-controlled, alarm-protected start commands for a person to run; monitoring and diagnosis from step status; worked examples from real executions), and hardening (static review with checks backed by public Systems Manager and IAM documentation, and a hardened document).
- Review round 1: corrected risk tiers — a script in an attachment or embedded in an `aws:createStack` template is now analysed or treated as not inspectable (at least `mutating-reversible`), fixing 49 catalog entries; added the `Resume` signal for `aws:pause` steps; the review agent detects multi-account runs from `AutomationType: CrossAccount` and compares absolute `MaxConcurrency` against the resolved target count.
- Review round 3: tier corrections for `AWSSupport-RequestSageMakerLimitIncrease` (destructive; an approved quota increase cannot be reversed) and `AWSSupport-TroubleshootMSKClusterConnection` (mutating-reversible; it deletes only resources its own temporary stack created).
- Review round 4: the trigger boundary stays with the maintainers' scope — general service symptoms require Automation or runbook intent, Systems Manager-specific symptoms trigger directly; eval results regenerated on this version.
