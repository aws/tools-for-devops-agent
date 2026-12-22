# IAM risk patterns

## Administrator and wildcard permissions

| Pattern | Severity | Notes |
|---|---|---|
| `Action: *` and `Resource: *` | Critical | Full administrator |
| `AdministratorAccess` managed policy attached to a user or workload role | High to critical | Prefer a role with a documented owner |
| `iam:*` on `Resource: *` | High | Can grant itself anything |
| Service wildcard on `Resource: *` for data services | High | For example `s3:*`, `kms:*`, `secretsmanager:*` |

## Privilege escalation paths

A principal that can do any of the following can often grant itself more access:

- `iam:CreatePolicyVersion` or `iam:SetDefaultPolicyVersion` on a policy it holds
- `iam:AttachUserPolicy`, `iam:AttachRolePolicy`, `iam:AttachGroupPolicy`
- `iam:PutUserPolicy`, `iam:PutRolePolicy`, `iam:PutGroupPolicy`
- `iam:UpdateAssumeRolePolicy` on a more privileged role
- `iam:CreateAccessKey` or `iam:CreateLoginProfile` on another user
- `iam:PassRole` on a privileged role together with a service action that runs code with that role, such as launching compute or creating a function
- `sts:AssumeRole` on `Resource: *` without conditions

For `iam:PassRole`, report the roles it can pass. A `PassRole` limited to one named low-privilege role is acceptable. `PassRole` on `*` is high.

## Trust policy risks

| Trust | Severity |
|---|---|
| `Principal` is `*` with no condition | Critical |
| Whole external account as principal with no condition on a permissive role | High |
| Third-party account with no external ID condition | High |
| OIDC provider without audience and subject conditions | High |
| SAML provider with broad role mapping | Medium |
| Same-account root as principal | Medium, because any principal in the account with permission can assume it |
| Service principal | Informational |

## Credentials

| Pattern | Severity |
|---|---|
| Root access key exists | Critical |
| Root user has no MFA | Critical |
| Console user without MFA | High |
| Active key older than 90 days | Medium |
| Key active and unused for the inactivity threshold | Medium |
| Two active keys on one user | Low |
| Inline policies on users | Low |

## Compensating controls to look for

A permission boundary, a service control policy, a resource policy, or a tight condition key can limit a broad identity policy. Look for these before rating severity, and say when you could not check them.
