# High-risk CloudTrail event patterns

Flag these when they appear in a timeline. Presence is a lead, not proof of abuse. Check who made the call and whether a change record explains it.

## Identity and access changes

`CreateUser`, `CreateLoginProfile`, `UpdateLoginProfile`, `CreateAccessKey`, `AttachUserPolicy`, `AttachRolePolicy`, `AttachGroupPolicy`, `PutUserPolicy`, `PutRolePolicy`, `CreatePolicyVersion`, `SetDefaultPolicyVersion`, `UpdateAssumeRolePolicy`, `AddUserToGroup`, `DeactivateMFADevice`, `DeleteVirtualMFADevice`

## Logging and detection tampering

`StopLogging`, `DeleteTrail`, `UpdateTrail`, `PutEventSelectors`, `DeleteDetector`, `DisableOrganizationAdminAccount`, `StopConfigurationRecorder`, `DeleteConfigurationRecorder`

## Exposure changes

`PutBucketPolicy`, `PutBucketAcl`, `DeletePublicAccessBlock`, `PutPublicAccessBlock`, `AuthorizeSecurityGroupIngress`, `ModifySnapshotAttribute`, `ModifyDBSnapshotAttribute`, `ModifyImageAttribute`

## Compute and cost abuse

`RunInstances` in unusual regions or instance families, `CreateFunction`, `UpdateFunctionCode`, `CreateKeyPair`, `ImportKeyPair`

## Data access indicators in management events

`GetSecretValue`, `GetParameter` with decryption, `Decrypt`, `CreateSnapshot`, `CopySnapshot`, `GetPasswordData`

## Reading the actor

| `userIdentity.type` | What to record |
|---|---|
| `Root` | Always notable. Record source IP and whether MFA was used |
| `IAMUser` | User name, access key ID, MFA state in session attributes |
| `AssumedRole` | Session issuer ARN, session name, and the creating `AssumeRole` event |
| `FederatedUser` | Federated name and issuer |
| `AWSService` | The service principal. Usually expected |

## Signals worth stating

- A burst of `AccessDenied` or `UnauthorizedOperation` followed by a successful call from the same actor
- Console login from a new country followed by identity changes
- Calls from a user agent that does not match the principal's normal tooling
- Activity in a region the account does not normally use
