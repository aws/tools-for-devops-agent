# Evidence to collect per class

All queries are read-only. Use the finding's first-seen time minus 24 hours as the start of the window.

## Credential class

1. Find the access key ID or session in the finding's resource details
2. Query CloudTrail by `AccessKeyId`, and by `Username` for IAM users, over the window
3. Separate read-only events from write events. List write events first
4. Flag these event names when present: `CreateAccessKey`, `CreateUser`, `CreateLoginProfile`, `AttachUserPolicy`, `AttachRolePolicy`, `PutUserPolicy`, `PutRolePolicy`, `CreatePolicyVersion`, `UpdateAssumeRolePolicy`, `StopLogging`, `DeleteTrail`, `RunInstances`, `PutBucketPolicy`
5. Check the owner of the key with the IAM key last-used and key listing calls, and confirm whether the key belongs to a person, a workload, or a vendor
6. Compare source IP, user agent, and region with the principal's earlier activity in the window

## Workload class

1. Describe the instance: state, launch time, public IP, attached role, security groups, metadata options
2. Describe the network interface and security groups to see which ports are reachable from the internet
3. CloudTrail on the instance ID: launch, role association, security group changes, stop and start
4. If flow logs or DNS logs are available in CloudWatch Logs, query for the remote IP or domain in the finding
5. Check whether the instance role has broad permissions, since a compromised instance inherits them

## Data store class

1. Read the bucket's public access block settings, policy status, policy, and ACL
2. CloudTrail management events for the bucket: `PutBucketPolicy`, `PutBucketAcl`, `DeletePublicAccessBlock`, `PutPublicAccessBlock`
3. State clearly that object-level reads and writes are data events and are not in event history. Ask whether a trail or event data store records them before concluding on exfiltration
4. Do not list or read object contents

## Containment ordering rationale

| Situation | Order | Why |
|---|---|---|
| Credential | Stop the credential, then investigate, then rotate | Investigation does not stop ongoing misuse, and rotation before review can hide which key was used |
| Instance | Isolate network path, snapshot, investigate, replace | Preserve evidence before changing state, and avoid repairing a host that may be persistent-compromised |
| Public exposure | Block public access, then review access evidence | Close the exposure first, then scope what was reached |

Every containment step changes customer state. Present each as a recommendation that needs human approval.
