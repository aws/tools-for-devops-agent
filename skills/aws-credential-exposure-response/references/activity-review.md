# Reviewing what the credential did

## Query plan

1. Start time: the later of key creation and the earliest suspected exposure, minus a buffer if the exposure time is uncertain
2. Query by access key ID in every region with activity, and in `us-east-1` for IAM and global STS events
3. If the key belongs to an IAM user, also query by user name to catch console sign-in and activity under other keys
4. For role sessions, query by the session name and the role, and find the `AssumeRole` event that created the session

## Events to flag

| Group | Events |
|---|---|
| Persistence | `CreateUser`, `CreateAccessKey`, `CreateLoginProfile`, `UpdateLoginProfile`, `CreateRole`, `UpdateAssumeRolePolicy`, `AddUserToGroup` |
| Privilege change | `AttachUserPolicy`, `AttachRolePolicy`, `PutUserPolicy`, `PutRolePolicy`, `CreatePolicyVersion`, `SetDefaultPolicyVersion`, `DeleteUserPermissionsBoundary` |
| Defense evasion | `StopLogging`, `DeleteTrail`, `UpdateTrail`, `DeleteDetector`, `StopConfigurationRecorder` |
| Data access | `GetSecretValue`, `GetParameter` with decryption, `GetPasswordData`, snapshot sharing and copying, bucket policy and ACL changes |
| Compute | `RunInstances`, `CreateFunction`, `CreateKeyPair`, `ImportKeyPair`, Spot or large instance launches |
| Recon | Bursts of `List*`, `Describe*`, `GetAccountAuthorizationDetails`, and `GetCallerIdentity` from a new source |

## Source analysis

- Compare source IP address, user agent, and region with the owner's earlier activity in the same window
- A tool user agent that does not match the workload, or a source outside the owner's normal network, is a strong signal
- Note when requests come from other cloud providers or anonymizing services, and describe them as observed, not as attribution

## Data events

Object-level reads and writes, and function invocations, are data events. If a trail or event data store records them, say so and ask whether to query it. If none does, state that data access cannot be ruled in or out.

## Secrets in events

Mask anything that looks like a key, token, or password in request or response fields before quoting an event.

## Coverage statement

End the review with a statement of the regions, time range, data source, and event types covered, and the delivery delay. Do not say "no unauthorized activity" without that statement.
