# DynamoDB Access Denied Investigation

An AWS Ops Agent (formerly AWS DevOps Agent) skill that names which policy layer denied an Amazon DynamoDB call and the exact
statement to add or remove at that layer.

## Purpose

An `AccessDeniedException` on a DynamoDB call names the principal, the action and usually the resource,
but the cause can sit in any of several policy layers: the identity policy, a condition on it, a
permissions boundary, a service control or resource control policy, the table, index or stream
resource-based policy, a session or trust policy, a VPC endpoint policy, the KMS key of an encrypted
table, or the S3 side of an export. Attaching `dynamodb:*` fixes none of the layers outside the identity
policy, and it is never least privilege.

The skill reads the error's context phrase first (`because no identity-based policy allows ...`,
`with an explicit deny in a service control policy: ...`), which names the layer in most cases. When
you ask for a check or an investigation, or when an incident is open, it then corroborates with
CloudTrail where the logs exist and reads the policy documents its steps in `SKILL.md` name, each read
under the condition its step gives. A policy document or a setting can also come from you, pasted or
in a context file such as the sample file, and a document or a setting from either route counts as a
read. An error text comes only from you, in the same two ways; a CloudTrail event the skill finds
corroborates the denial and is not an error text. Outside a live check (no request for one and no
open incident) it skips the live-check steps (Steps 3 to 6 of `SKILL.md`) and runs each other
step when that step's condition
holds; every layer takes its token from the token order in `references/REFERENCE.md` section (a),
with what you supplied as its reads; and it answers in chat and offers the live check. `SKILL.md`
states both rules in Inputs and discovery. Every
layer gets one verdict token, the layers that Step 8 of `SKILL.md` covers get a scoped fix (the exact
statement, the policy it goes in, who applies it and the check to run after; Step 8 says when a fix is
conditional on a read), and a cross-account
denial is checked on both sides, except for the operations that DynamoDB does not support across
accounts (reference section (d)).

| Token | Meaning |
|---|---|
| `DENIED_BY` | this layer denies the call (the operative layer) |
| `WOULD_ALSO_DENY` | this layer would deny once the operative layer is fixed |
| `ALLOWED_BUT_UNVERIFIABLE` | the reads or the user's statement show that the layer allows the call, but it cannot be proven to pass |
| `CANNOT_DETERMINE` | the layer's token depends on a fact that no permitted read returns and no AWS page states |
| `NOT_APPLICABLE` | the layer takes no part in this call |
| `NOT_EVALUATED` | a read that the layer's token depends on was not made in this answer |

The token order in `references/REFERENCE.md` section (a) gives every case of each token.

For a live check it writes a Markdown report (`dynamodb-authz-<table>-<YYYY-MM-DD>.md`); outside a
live check it answers in chat with the same verdict lines and no file.

## Key Capabilities

- When you supply the error text, reads its context phrase first, to find the policy layer the phrase
  names, if any.
- In a live check, looks for the denied call in CloudTrail (Step 3 of `SKILL.md`) and reads the policy
  documents that the steps of `SKILL.md` name, each under the condition its step gives.
- Takes policy documents and settings from you, pasted or in a context file; the error text comes only
  from you, in the same two ways.
- Gives every layer one verdict token for each denial; `references/REFERENCE.md` section (a) gives
  every case of each token.
- Recommends a scoped fix for the layers that Step 8 of `SKILL.md` covers (Step 8 says when a fix is
  conditional on a read), and never applies it.
- Judges a cross-account denial by the cross-account rule in `references/REFERENCE.md` section (d);
  for an operation that rule covers, both sides are checked.

## Constraints

- **Read-only.** Only Describe, List, Get and CloudTrail lookup calls.
- **Recommend-only.** It gives each fix that Step 8 of `SKILL.md` gives and the policy it belongs in;
  it never attaches, edits or removes a policy.
- **Control-plane only.** No items are read: it never calls `GetItem`, `Query` or `Scan` to
  reproduce a denial; you repeat the denied call after the fix. A policy it reads can name partition
  key values in a `dynamodb:LeadingKeys` condition (`references/REFERENCE.md` section (f)).
- **No simulation, no decoding.** It does not call `iam:SimulatePrincipalPolicy` or
  `sts:DecodeAuthorizationMessage`; it uses instead the policy documents that reach it by the read
  routes in `SKILL.md` (Inputs and discovery), and names the IAM policy simulator in the console as
  the human verification step after the fix.

## When to use

Use it for any DynamoDB access denied, with or without a table name: an error ending
`because no identity-based policy allows the dynamodb:Query action`, a cross-account `GetItem` denied
when both sides look right, an explicit deny in a service control policy, a table in
`INACCESSIBLE_ENCRYPTION_CREDENTIALS`, a denied `ExportTableToPointInTime`, a GSI Query denied while the
table works, a denial only inside a VPC, a resource-based policy that locked out the team's own role,
a Lambda event source mapping on the table stream that stopped with access denied, or a DAX client
denied.

Boundary with neighbouring skills (some companion skills publish separately, so name the job if the skill is not in your catalog):

- `dynamodb-throttling-investigation`: throttling and throughput ceilings.
- `aws-db-connectivity-pathtrace`: endpoint reachability and connection timeouts.
- `iam-access-navigator`: what changed, when and by whom, and IAM posture audits. This skill names the
  layer that denies now and hands the timeline there.
- `datalake-access-analyzer`: denials on a Lake Formation governed path.
- `aiml-access-diagnostics`: Bedrock and SageMaker service role chains.
- `serverless-operation-review`: the Well-Architected review of a serverless workload and a symptom
  on one Lambda function. A DynamoDB access denied in a Lambda function's logs stays with this skill,
  which names the layer that denies it.
- `dynamodb-data-health-inspection` and `dynamodb-latency`: item-level data health and latency; both
  list access denied, IAM and cross-account failures as out of scope, and this skill covers them.

## Prerequisites

- **IAM permissions:** 36 of the 41 read actions the skill uses are granted by the AWS managed policy
  `AIDevOpsAgentAccessPolicy` (version 18). The other 5 (IAM user and group policy listing) are
  optional; when the role cannot run them (with only `AIDevOpsAgentAccessPolicy`, for example), the
  listing of an IAM user's policies is refused, the skill reports it as refused, and the
  identity layer takes its token from `references/REFERENCE.md` section (a). All 41 ship as a
  least-privilege template in `automation/iam-policy.json` (see `automation/README.md`).
- **Organizations reads:** `ListRoots`, `ListParents`, `ListPoliciesForTarget` and `DescribePolicy`
  succeed only from the management account or a delegated administrator; `DescribeOrganization` works
  from any account in the organization. From any other member account the skill's own calls cannot
  read the service control and resource control policies, and you can supply them instead; the
  layer's token then follows the token order in
  `references/REFERENCE.md` section (a), which also gives the evidence when the error message names
  one of them.
- **CloudTrail data events:** item calls are logged only as data events for `AWS::DynamoDB::Table`
  (and `AWS::DynamoDB::Stream`), which `LookupEvents` does not return (`references/REFERENCE.md`
  section (k)). The skill checks whether they are logged; for a denied item call the error text you
  supply is the evidence.
- **Agent:** Ops Agent with the skill uploaded to your Agent Space (Chat tasks and Incident RCA
  agent types).

## Limitations

- It never simulates a policy or decodes an encoded authorization message (the default agent role
  does not grant those calls); both stay human steps.
- A session policy is not readable after the session starts; the caller of `AssumeRole` has to supply it.
- A policy in another account (the table owner's resource-based policy, a bucket policy, a key policy)
  is readable by the agent's own calls only when it has access to that account; its owner can also
  send it to you, and you supply it.

## Agent Types

This skill is for the Chat and Incident RCA agent types
(`aws-devops-agent-skills.agent-types: "CHAT, INCIDENT_RCA"` in the metadata of `SKILL.md`). The
sample prompts for each are under How to Use This Skill.

## Uploading to AWS Ops Agent

1. Create the archive from inside the skill directory so `SKILL.md` sits at the top level of the zip:

   ```bash
   cd skills/dynamodb-access-denied-investigation
   zip -rD ../dynamodb-access-denied-investigation.zip . \
     -x './README.md' './CHANGELOG.md' './.skilleval.yaml' './evals/*' './automation/*'
   ```

   The archive must contain `SKILL.md` at the root plus `references/` and `assets/`. Verify with
   `unzip -l ../dynamodb-access-denied-investigation.zip`.

   > Do not zip the parent directory. Running `zip -r` from `skills/` wraps every file in a
   > `dynamodb-access-denied-investigation/` prefix; the upload still succeeds and the skill
   > activates, but reference files are retrieved by their manifest path
   > (`references/REFERENCE.md`), which no longer matches the stored path. Every reference read then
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

Describe the denial in natural language; you do not need to name the skill. Pasting the full error
message gives the fastest answer.

### Chat

```
"My Lambda gets AccessDeniedException calling dynamodb:Query but its role has the permission."
"Cross-account GetItem on a DynamoDB table in another account is denied, both sides look right."
"Our DynamoDB table status shows INACCESSIBLE_ENCRYPTION_CREDENTIALS."
"Which layer is denying my DynamoDB call: IAM, SCP, resource policy or KMS?"
```

### Incident RCA

```
"Checkout writes to the orders table started failing with AccessDeniedException at 14:05 UTC. Which policy layer denies them?"
"The order events Lambda stopped processing the orders table stream with an access denied error. Find the layer and the fix."
```

## Disclaimer

This skill is sample code, not intended for production use without additional review and testing.
Users should validate in a non-production environment first.

This skill is **read-only, recommend-only and control-plane only**. It never changes a policy, a key,
an endpoint or a table, and never reads items. Review every statement it recommends before applying
it, and verify the result with the same call or the IAM policy simulator.
