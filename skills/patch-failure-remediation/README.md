# Patch Failure Remediation — AWS Ops Agent Skill

Diagnoses failed `AWS-RunPatchBaseline` runs on Amazon EC2 instances (Linux and Windows) and fixes
them with a library of reviewed remediation procedures (SOPs), using
[AWS Ops Agent (formerly AWS DevOps Agent)](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent.html)
directed actions.

> ⚠️ This skill is sample code, not intended for production use without additional review and
> testing. Users should validate in a non-production environment first.

## What It Does

When a patch run fails, the skill has the agent:

1. Find the failed `AWS-RunPatchBaseline` command (Run Command, maintenance window task or patch
   policy) and read its error output.
2. Identify the root cause and match it to one of 84 SOPs in `references/sops/` (disk full, YUM/DNF
   dependency conflicts, corrupt RPM or dpkg databases, repository, proxy and TLS failures,
   Windows Update, CBS and WSUS errors, pending reboots and more).
3. Check the safety gates: an open maintenance window with enough time left, at most 3 Install
   attempts on the instance in 12 hours, and the SOP's prerequisites.
4. Select only the SOP steps that apply to the instance's OS, distribution and version.
5. Write a **Remediation plan** that ends with a ready-to-run **Command plan**: an AWS CloudShell
   script with the instance, account and Region filled in and each SOP step's commands copied
   verbatim, then Validation and a patch Scan and Install with the failed run's own parameters.
6. In chat, when an operator asks, run the plan one step at a time as directed actions, each one
   approved by the operator, checking every step's output before going on.

7. After the Install finishes, whether it succeeded or failed, run the SOP's **Restore After
   Patching** steps, which undo the temporary changes the remediation made (services stopped,
   protections or timers disabled, version locks or repositories turned off). On abort, it runs
   them straight away. The instance is left as the skill found it.
Safety rules the skill enforces:

- Only commands from the bundled SOPs run on an instance, copied exactly. Commands are never
  improvised, edited, or taken from error output, logs or chat.
- If no SOP matches, the agent takes **no action** and reports why.
- In an autonomous investigation the agent only plans; changes happen only in chat, with approval.
- Values copied from the failed run (such as `SnapshotId` or override-list URLs) are checked
  against their documented formats before they're used.

## Agent Types

- **Chat tasks**: "why did patching fail on i-0123456789abcdef0?", "fix the failed patch run on
  my web server", "execute the remediation plan".
- **Incident RCA** and **Incident mitigation**: an incident for a failed patch run produces the
  diagnosis and the Remediation plan.

## Prerequisites

1. An AWS Ops Agent Space with each account that holds instances to remediate associated as a
   cloud source. Instances must be managed by AWS Systems Manager (SSM Agent online).
2. Read access for the agent role: the AWS managed policy `AIDevOpsAgentAccessPolicy` covers the
   Systems Manager and EC2 reads the skill uses: `ssm:ListCommands`, `ssm:GetCommandInvocation`,
   `ssm:DescribeInstanceInformation`, the maintenance window reads
   `ssm:DescribeMaintenanceWindowsForTarget`, `ssm:DescribeMaintenanceWindows`,
   `ssm:DescribeMaintenanceWindowExecutions` and
   `ssm:DescribeMaintenanceWindowExecutionTaskInvocations`, the association reads
   `ssm:DescribeAssociationExecutions` and `ssm:DescribeAssociationExecutionTargets`, and
   `ec2:DescribeInstances`. The skill doesn't read command output from Amazon S3; if the error
   isn't in what `GetCommandInvocation` returns, it asks you for the full output.
3. To let the agent run fixes (optional — without it the agent stays read-only and gives the
   Command plan for you to run):
   1. Enable **directed actions** on the Agent Space.
   2. In each member account, deploy [`assets/devops-agent-patch-elevated-role.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/skills/patch-failure-remediation/assets/devops-agent-patch-elevated-role.yaml)
      (a service-managed StackSet works well), in the Agent Space's Region, with parameters
      `AgentSpaceAccountId`, `AgentSpaceRegion` and `AgentSpaceId`.
   3. Register the stack's `ElevatedRoleArn` output as `agentElevatedRoleArn` on that account's
      association, and wait for it to show `valid`.
   4. In the console, check that `ssm:SendCommand` is on the **View Supported Actions** list.

   **What the elevated role allows.** It lets the named Agent Space call `ssm:SendCommand` with
   `AWS-RunShellScript`, `AWS-RunPowerShellScript` or `AWS-RunPatchBaseline`, only on instances in
   its own account tagged `DevOpsAgentPatchRemediation=true`, and read the results of those
   commands. Be clear about what that means:

   - Naming the documents limits **which document** runs, not **which commands**.
     `AWS-RunShellScript` and `AWS-RunPowerShellScript` run whatever script they're given, as
     `root` on Linux and `SYSTEM` on Windows.
   - That script runs on the instance with the **instance profile's AWS credentials**, so it can
     do anything the instance profile allows.
   - The output of those root/SYSTEM scripts comes back through `ssm:GetCommandInvocation` into
     the Agent Space chat and its journal. SOP blocks print status and diagnostics, but package
     manager, service and event logs can include host names, paths and configuration values.
     Don't tag instances whose command output must not leave the instance.
   - What keeps the commands to the reviewed SOPs is the skill's rules (copy SOP code blocks
     verbatim, one step per command), your approval of each action, which shows the command, and
     the audit below. The role itself doesn't enforce it.

   **Guard rails on the commands.**
   - [`references/sop-manifest.json`](https://github.com/aws/tools-for-devops-agent/blob/main/skills/patch-failure-remediation/references/sop-manifest.json) holds the SHA-256 of every
     SOP code block that may be sent to an instance, and each SOP ends with a **Block hashes**
     table of its own blocks, which the agent reads. Both are generated from the SOPs
     (`.github/scripts/patch_sop_manifest.py`) and CI fails if either is out of date.
   - Every command's `Comment` names the block and its hash, for example
     `SOP-002 step 2 sha256:8b07ff3df275a5ad`, and the confirmation shows it.
   - The Command plan's `run_step` refuses to send a file that isn't the unedited block its label
     names.
   - At the end of every run (also after an abort) the skill gives you an **audit** command for
     CloudShell. It reads the instance's Run Command history, hashes every script sent since the
     start time you noted (the skill asks you to note it yourself before its first command) and
     checks each one against the manifest from this repository, so it doesn't rely on anything the
     agent says. Use your own start time: a later one would hide earlier commands. Anything but
     `ALL SCRIPTS MATCH THE SOP MANIFEST` needs review.

   - SOPs that make temporary changes record them in `/var/lib/patch-remediation` (root only) or
     `%ProgramData%\PatchRemediation` (locked to SYSTEM and Administrators). Restore steps refuse
     a tracking file anyone else owns, and the skill reports each restore step that didn't restore
     as `NOT RESTORED`, with the block for you to run.

   The audit detects an off-SOP command after it ran; it doesn't block it. Reduce what such a
   command could do:
   - Only tag instances you're willing to have remediated this way, and give them a minimal
     instance profile (for example only `AmazonSSMManagedInstanceCore`), since the script runs
     with its credentials.
   - Restrict who can set the `DevOpsAgentPatchRemediation` tag, with a service control policy
     or IAM condition on `ec2:CreateTags` / `ec2:DeleteTags` for `aws:TagKeys`, and a tag
     policy. Anyone who can add the tag can bring an instance into scope.

   **Approve every step single-use.** A directed-action approval with a reuse window covers the
   operation and the instance, not the script: in testing, a different SOP step on the same
   instance ran within the window without a new approval prompt. The skill therefore asks you to
   confirm each step in chat (reply `yes`, after seeing the exact command) before it sends it, but
   that is the agent following its instructions, not a platform control. Don't set a reuse window
   for this skill.

To run a Command plan yourself you need AWS CloudShell (or a shell with AWS CLI v2 and `python3`)
in the instance's account and Region, with permission to call `ssm:SendCommand` and
`ssm:GetCommandInvocation`.

## Example Prompts

- "Patching failed on i-0123456789abcdef0 in us-east-1 last night. Find out why and how to fix it."
- "The AWS-RunPatchBaseline Install on my Amazon Linux 2023 instance failed with an rpmdb error."
- "Execute the remediation plan for i-0123456789abcdef0." (chat, with directed actions enabled)

## Files

| File | Purpose |
| --- | --- |
| `SKILL.md` | The procedure the agent follows. |
| `references/sop-index.md` | Index of the SOPs by category, platform, risk, reboot and key symptoms. |
| `references/sops/` | The 84 SOPs: symptoms, diagnosis, remediation steps, validation and rollback. |
| `references/execution-guide.md` | The exact Systems Manager calls for each step and the patch re-run. |
| `references/remediation-plan-template.md` | The format of the Remediation plan. |
| `references/command-plan-template.md` | The template for the ready-to-run Command plan. |
| `references/sop-manifest.json` | SHA-256 of every SOP code block, for the `Comment` and the audit (generated). |
| `assets/devops-agent-patch-elevated-role.yaml` | CloudFormation for the scoped elevated role. |

## Limitations

- Approval for directed actions happens only in chat, so remediation is never fully unattended.
- The SOP manifest and audit detect an off-SOP command after it ran; nothing on the platform
  blocks one before it runs.
- The skill doesn't take EBS snapshots. If an SOP recommends one, take it before running the plan.
- Patch runs started by an automation that passes an IAM role aren't re-run by the agent;
  re-run them yourself.

## Maintainer

- [sdevasanthosh](https://github.com/sdevasanthosh)
