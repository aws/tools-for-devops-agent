# AWS EKS Compliance Checker

> ⚠ This skill is sample code, not intended for production use without additional review and
> testing. Users should validate in a non-production environment first.

## Purpose

Grades one Amazon EKS cluster against the CIS Amazon EKS Benchmark v1.8.0 and maps the results to NIST SP 800-53 Rev. 5, PCI DSS v4.0.1, SOC 2, and HIPAA. Each control gets a status backed by the evidence that decided it, so a platform or security team can answer an auditor's "show me" questions without assembling the evidence by hand. The skill is read-only and the report is technical evidence, not a certification or attestation.

## Key Capabilities

- Grades all 50 CIS Amazon EKS Benchmark v1.8.0 controls with PASS, FAIL, Manual review, Not assessed, or Not covered. Control IDs, titles, and Automated/Manual types follow the kube-bench `eks-1.8.0` profile.
- Collects its own evidence through `use_kubectl` (RBAC, service accounts, pod security settings, NetworkPolicies, `aws-auth`) and `use_aws` (cluster configuration, node groups, IAM node roles, Amazon Inspector, Amazon GuardDuty, AWS CloudTrail, AWS Backup).
- Adds nine supplementary AWS checks that the frameworks need and the CIS benchmark does not grade. Three of them follow Security Hub EKS controls EKS.2, EKS.8, and EKS.9.
- Maps results to NIST 800-53, PCI DSS, SOC 2, and HIPAA only when asked. Rows that AWS publishes as Security Hub *Related requirements* are labelled `Security Hub`; the rest are labelled `Indicative` for auditor confirmation.
- Never treats missing evidence as a pass, never reads Secret values, and never names a CVE that a retrieved Inspector finding does not contain.
- Reads Kubernetes support status from the EKS API at runtime instead of a hardcoded version list.

## Prerequisites

- An Agent Space in AWS Ops Agent (formerly AWS DevOps Agent), with the target account connected as a cloud source.
- AWS permissions: every read is covered by the `AIDevOpsAgentAccessPolicy` managed policy. No extra policy from [`devops-agent-skill-policies.yaml`](https://github.com/aws/tools-for-devops-agent/blob/main/cloudformation/devops-agent-skill-policies/devops-agent-skill-policies.yaml) is needed.
- Kubernetes access: an EKS access entry for the Agent Space's primary cloud source IAM role ([AWS EKS access setup](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-aws-eks-access-setup.html)). The cluster's authentication mode must include the EKS API. [`references/permissions.md`](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-eks-compliance-checker/references/permissions.md) has the manifests and commands. Choose one:
  - **Recommended: a read-only ClusterRole without Secrets.** Apply the `devops-agent-cis-reader` ClusterRole and the `aws-auth` Role from `references/permissions.md`, and create the access entry with Kubernetes group `devops-agent-cis-readers` and no access policy. It covers every control the skill grades from Kubernetes, and denies Secrets, other ConfigMaps, and pod logs.
  - **`AmazonEKSAdminViewPolicy` at Cluster scope.** It covers every control too, but it grants read access to every resource, Kubernetes Secrets included. The skill relies on its instructions, not on permissions, to avoid reading Secret values.
  - **`AmazonAIOpsAssistantPolicy`, the AWS Ops Agent default.** It denies Secrets, and it also denies reading ClusterRoleBindings, RoleBindings, ClusterRoles, Roles, ServiceAccounts, NetworkPolicies, and CustomResourceDefinitions. CIS 4.1.1–4.1.6, 4.1.8–4.1.12, 4.3.2, and 5.2.1 then report `Not assessed`, as can 4.4.2 and 5.4.4, unless the reads that work already prove a FAIL (for example a pod running as the `default` service account for 4.1.5). They are never reported as PASS.
  - Grant the Kubernetes group or access policy for the assessment only, and remove it afterwards. An access entry can carry both a Kubernetes group and an access policy, so the group can be added to the entry AWS Ops Agent already uses.
- For the vulnerability controls (CIS 5.1.1, AWS-6): Amazon Inspector ECR scanning. For AWS-4: Amazon GuardDuty EKS protection. Without them those checks report FAIL or Not assessed, not an error.

## Limitations

- CIS Section 3 (13 worker-node file and kubelet controls) needs host access and is reported as Not covered, with a recommendation to run kube-bench on the nodes. The skill never runs kube-bench or any pod itself.
- Several CIS controls are Manual in the benchmark and need human judgement (for example 4.5.1 namespaces as boundaries, 5.1.4 approved registries). The skill gathers the evidence and states the question instead of guessing.
- Framework mappings show technical evidence for part of a control. Procedural, administrative, and physical requirements are out of scope.
- One cluster per review. Review several clusters one after another.
- For a general best-practices review across reliability, cost, scalability, and operations, use [aws-eks-operations-review](../aws-eks-operations-review/). For upgrade planning, use [eks-upgrade-readiness](../eks-upgrade-readiness/).

## Agent Types

This skill is used by the following agent type:

- **On-demand** — compliance assessments and audit evidence requests

## Uploading to AWS Ops Agent

Set up the Kubernetes access in [Prerequisites](#prerequisites) first, or add the skill as **Inactive** until it's done. You can add this skill in two ways:

| Option | Agent type | Can you edit it? | Updates |
|---|---|---|---|
| A. Skills Catalog (recommended) | **On-demand** (`CHAT`), set by the skill | No | **Sync** on the skill's row |
| B. Zip upload | You choose at upload; **On-demand** recommended | Yes: files and agent types | Re-upload a new zip |

This skill runs compliance assessments when you ask for them, so target **On-demand** only. **Generic** would load it for every agent type, incident triage and RCA included, and add context those agents don't need.

### Option A: Add from the Skills Catalog (recommended)

You don't need a GitHub account or a zip file. The catalog copy keeps the published name, description, files, and agent type.

1. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
2. Next to **Add skill**, choose **Browse catalog**.
3. In **Find skills**, enter `aws-eks-compliance-checker`, or filter by AWS service **Amazon EKS**.
4. Choose **Details** and check that the agent type is **On-demand**.
5. Optional: to add the skill without activating it, choose the dropdown arrow next to **Add to agent space** and set **Status** to **Inactive**.
6. Choose **Add to agent space**. When the button shows **Installed**, choose **View in Skills**.

Catalog skills don't update automatically. To get a newer version, choose **Sync** on the skill's row. Your operator role needs the `AIDevOpsOperatorAppAccessPolicy` AWS managed policy, or the catalog and asset actions listed in [Skills Catalog](https://docs.aws.amazon.com/devopsagent/latest/userguide/devops-agent-skills-skills-catalog.html).

### Option B: Upload as a zip file (customizable)

Use this option to change the skill, for example to add your organization's controls to `references/aws-supplementary-checks.md`, or to choose different agent types.

1. Clone the repository, make your changes under `skills/aws-eks-compliance-checker/`, and build the zip from `skills/`. Delete any old archive first so removed files don't linger in it:

   ```bash
   git clone https://github.com/aws/tools-for-devops-agent.git
   cd tools-for-devops-agent/skills
   rm -f aws-eks-compliance-checker.zip
   zip -r aws-eks-compliance-checker.zip aws-eks-compliance-checker/ \
     -i '*.md' '*.txt' '*.json' '*.yaml' '*.yml' '*.xml' '*.csv' '*.tsv' '*.html' '*.htm' \
        '*.png' '*.jpg' '*.jpeg' '*.gif' '*.svg' '*.webp' '*.pdf' \
     -x '*/.claude/*' '*/scripts/*' '*/README.md' '*/.skilleval.yaml' '*/.skilleval.yml' \
        '*/CHANGELOG.md' '*/evals/*'
   unzip -l aws-eks-compliance-checker.zip | tail -1   # expect 6 files
   ```

2. Check that the zip has this structure:

   ```text
   aws-eks-compliance-checker.zip
   └── aws-eks-compliance-checker/
       ├── SKILL.md                          # required: frontmatter with name and description
       └── references/
           ├── aws-supplementary-checks.md
           ├── cis-eks-controls.md
           ├── framework-crosswalk.md
           ├── permissions.md
           └── report-template.md
   ```

   The zip leaves out `evals/`, `.skilleval.yaml`, `CHANGELOG.md`, and `README.md`.

3. In the AWS Ops Agent web app, open the **Knowledge** page and choose the **Skills** tab.
4. Choose **Add skill**, and then choose **Upload skill**.
5. Drag and drop `aws-eks-compliance-checker.zip`, or browse to it.
6. For **Agent Type**, clear **Generic** and select **On-demand**.
7. Review the validation results, and then choose **Upload**.

If you also added the catalog copy, delete one of them. Agents might use only one of two skills that share a name. For more information, see [Uploading a skill](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-skills.html#uploading-a-skill).

## How to Use This Skill

### On-demand

- "Run a CIS Amazon EKS Benchmark assessment of `prod-cluster` in us-east-1."
- "Is `payments-cluster` compliant with PCI DSS? Give me the control-level evidence."
- "Map `prod-cluster` to NIST 800-53 and SOC 2 for our audit next month."
- "Which CIS EKS controls does `dev-cluster` fail, and what are the offending resources?"

## Related

- [aws-eks-operations-review](../aws-eks-operations-review/) — graded best-practices review across nine pillars, with vulnerability posture, delta, and fleet drift overlays.
- [eks-upgrade-readiness](../eks-upgrade-readiness/) — pre-upgrade assessment.
- [aws-eks-healthdashboard](../aws-eks-healthdashboard/) — point-in-time health snapshot.
