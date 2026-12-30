# Changelog

All notable changes to the dynamodb-access-denied-investigation skill are documented here.
This project adheres to Semantic Versioning.

## 1.0.0

Initial release with DynamoDB access denial diagnostics:

- Names the policy layer that denied an Amazon DynamoDB call and gives the exact statement to add or
  remove at that layer. Layers walked: identity policy (implicit, explicit deny, conditions),
  permissions boundary, service control and resource control policies, table, index and stream
  resource-based policies, session and role trust policies, VPC endpoint policy, KMS key state, policy
  and grants, the S3 side of an export or import, and streams, Lambda event source mappings and DAX.
- Gives every layer one verdict token from a closed set: `DENIED_BY`, `WOULD_ALSO_DENY`,
  `ALLOWED_BUT_UNVERIFIABLE`, `CANNOT_DETERMINE`, `NOT_APPLICABLE` and `NOT_EVALUATED`, with one
  operative layer per denial.
- Reads the error's context phrase first (15 documented context phrases and 1 KMS signal) and maps it
  to a layer. When a check or an investigation is asked for, or an incident is open, it then
  corroborates with CloudTrail and policy documents, and states when CloudTrail cannot corroborate a
  data plane call.
- Gives each layer its token by the token order in `references/REFERENCE.md` section (a), applied to
  the policy documents and settings that reach it by the read routes in `SKILL.md` (Inputs and
  discovery), and with no reads behind the token when none do.
  Never calls `iam:SimulatePrincipalPolicy` or `sts:DecodeAuthorizationMessage`, and names the human
  verification step instead.
- Evaluates cross-account denials on both sides, except for the operations that DynamoDB does not
  support across accounts, covers index ARNs for GSI reads, fine-grained
  condition keys (including `dynamodb:EnclosingOperation` and `dynamodb:FullTableScan`), KMS
  inaccessible status and archival, export S3 actions and remedies, stream actions on stream ARN,
  and `dax:` actions for DAX clients.
- Read-only, recommend-only and control-plane only. `automation/iam-policy.json` lists 41 read
  actions: 36 inside the default agent policy (`AIDevOpsAgentAccessPolicy` version 19) and an optional
  statement of 5 IAM user enumeration actions the default policy does not grant.
- Evals: functional and trigger cases in `evals/evals.json` (official schema, including negative cases).
