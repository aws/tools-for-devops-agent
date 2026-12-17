# IAM policy template

Least-privilege, read-only IAM policy for the `dynamodb-access-denied-investigation` skill: 41
read actions in eight statements. Seven statements (36 actions) match what the default agent role
already has through `AIDevOpsAgentAccessPolicy` version 18; the eighth (5 actions) is optional and adds
IAM user enumeration, which the default agent role lacks. Attach it to the role AWS Ops Agent
(formerly AWS DevOps Agent) uses when it runs this skill.

## What each statement grants

- **`DynamoDBTableAndPolicyRead`**: `DescribeTable` (full ARN, `SSEDescription`, `TableStatus`,
  `LatestStreamArn`), `ListTables` (finding a table by name), `GetResourcePolicy` (the table and stream
  resource-based policies), `DescribeContinuousBackups` (point-in-time recovery, an export
  prerequisite), `DescribeExport`, `ListExports`, `DescribeImport`, `ListImports` (the export or import
  record) and `DescribeKinesisStreamingDestination` (a Kinesis destination's status).
- **`IAMPrincipalPolicyRead`**: `GetRole` (permissions boundary and trust policy),
  `ListAttachedRolePolicies`, `ListRolePolicies`, `GetRolePolicy`, `GetPolicy`, `GetPolicyVersion` (the
  role's identity policies and the boundary document), `GetUser` (an IAM user, whose `User` element
  carries its permissions boundary), and `GetUserPolicy`, `GetGroupPolicy` (a user or group policy when
  its name is known).
- **`OrganizationsPolicyRead`**: `DescribeOrganization` (the organization the account belongs to) and
  `ListRoots`, `ListParents`, `ListPoliciesForTarget` and `DescribePolicy` (the service control and
  resource control policies on the account, its organizational units and the root). Those four work
  only from the management account or a delegated administrator; from any other member account the
  skill's own calls cannot read the policies (the user can supply them instead), and it gives that
  layer its token by the token order in `references/REFERENCE.md` section (a).
- **`KMSKeyRead`**: `DescribeKey` (key state, manager, deletion date), `GetKeyPolicy` and `ListGrants`
  (whether DynamoDB may use the key for the principal).
- **`CloudTrailCorroborationRead`**: `LookupEvents` (management events, including access denied
  errors), `DescribeTrails`, `GetTrail` and `GetEventSelectors` (whether data events are logged for
  DynamoDB tables and streams).
- **`ExportBucketAndEndpointRead`**: `s3:GetBucketPolicy` and `s3:GetBucketPublicAccessBlock` (the
  export or import bucket), `ec2:DescribeVpcEndpoints` (the policy of the VPC endpoint on the denied
  call's path, for example the DynamoDB, DynamoDB Streams or DAX endpoint) and
  `access-analyzer:ListFindings` (external access granted by a resource-based policy).
- **`StreamConsumerRead`**: `lambda:ListEventSourceMappings` and `lambda:GetFunctionConfiguration` (the
  event source mapping on a table stream and the execution role it runs as).
- **`OptionalIAMUserEnumerationNotInDefaultAgentRole`**: `iam:ListUserPolicies`,
  `iam:ListAttachedUserPolicies`, `iam:ListGroupsForUser`, `iam:ListGroupPolicies` and
  `iam:ListAttachedGroupPolicies` (the inline and attached policies of an IAM user and of its
  groups). When the role cannot run these actions (with only `AIDevOpsAgentAccessPolicy`, for
  example), the listing is refused; the skill reports it as refused, takes the identity layer's token
  from `references/REFERENCE.md` section (a), and asks for the policy names.

## Relation to the agent baseline

Checked against version 18 of the AWS managed policy `AIDevOpsAgentAccessPolicy`, its default version
since 2026-12-10, with a wildcard-aware matcher:

- **Granted, 36 actions:** every action of the first seven statements, through exact entries (for
  example `dynamodb:GetResourcePolicy`, `iam:GetRole`, `kms:GetKeyPolicy`, `cloudtrail:LookupEvents`,
  `s3:GetBucketPolicy`, `lambda:GetFunctionConfiguration`) or wildcards (`dynamodb:Describe*`,
  `dynamodb:List*`, `organizations:Describe*`, `organizations:List*`, `cloudtrail:Describe*`,
  `ec2:Describe*`, `access-analyzer:List*`, `lambda:List*`).
- **Not granted, 5 actions:** the optional statement. When the role cannot run them, the listing is
  refused, and the skill reports it as refused and takes the identity layer's token from
  `references/REFERENCE.md` section (a).

Under the default agent role the first seven statements add no privilege. The template exists for
deployments that attach their own role, and for teams that want the optional statement.

## Deliberately absent

- `iam:SimulatePrincipalPolicy`, `iam:SimulateCustomPolicy`, `iam:GetContextKeysForPrincipalPolicy`
  and `sts:DecodeAuthorizationMessage`: the skill uses instead the policy documents that reach it by
  the read routes in `SKILL.md` (Inputs and discovery), and each layer takes its token from the token
  order in `references/REFERENCE.md` section (a). A
  human runs the policy simulator in the console and decodes an encoded message with their own
  credentials.
- `sts:GetCallerIdentity`: not needed; the agent's own identity comes from its runtime.
- Every write: no `PutResourcePolicy`, `PutRolePolicy`, `AttachRolePolicy`, `PutKeyPolicy`,
  `EnableKey`, `PutBucketPolicy`, `ModifyVpcEndpoint` or Organizations policy change.
- Item reads: no `GetItem`, `Query`, `Scan` or stream `GetRecords`.

## Scope and safety

- Read-only: only `Describe`, `List`, `Get` and `LookupEvents` actions.
- This policy only grants permissions, so the role is read-only only if it has no other write
  permissions once every policy that applies to its requests is evaluated: identity-based and
  resource-based policies, permissions boundaries, SCPs, RCPs and session policies. The skill itself
  stays read-only because it makes only the calls listed under "What each statement grants".
- Every statement uses `"*"`, as the managed policy does. If your standards require resource scoping,
  check the Service Authorization Reference for the resource types each action supports before
  narrowing a statement.

## Use

Review, then attach as a managed or inline policy. The skill diagnoses and recommends only; it never
applies a change.
