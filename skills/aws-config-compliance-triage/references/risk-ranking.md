# Ranking Config violations by risk

Use the managed rule identifier to place a rule in a group. Adjust by resource context.

## Group 1: public exposure, root or administrator access, logging off

| Rule identifier | Meaning |
|---|---|
| `S3_BUCKET_PUBLIC_READ_PROHIBITED` | Bucket allows public read |
| `S3_BUCKET_PUBLIC_WRITE_PROHIBITED` | Bucket allows public write |
| `RESTRICTED_INCOMING_TRAFFIC` | Security group allows unrestricted common ports |
| `INCOMING_SSH_DISABLED` | Security group allows SSH from anywhere |
| `RDS_INSTANCE_PUBLIC_ACCESS_CHECK` | Database is publicly accessible |
| `EBS_SNAPSHOT_PUBLIC_RESTORABLE_CHECK` | Snapshot is publicly restorable |
| `RDS_SNAPSHOTS_PUBLIC_PROHIBITED` | Database snapshot is public |
| `IAM_ROOT_ACCESS_KEY_CHECK` | Root access key exists |
| `ROOT_ACCOUNT_MFA_ENABLED` | Root has no multi-factor authentication |
| `CLOUD_TRAIL_ENABLED` | No trail is enabled |

## Group 2: encryption and authentication gaps

| Rule identifier | Meaning |
|---|---|
| `S3_BUCKET_SERVER_SIDE_ENCRYPTION_ENABLED` | Bucket has no default encryption |
| `S3_BUCKET_SSL_REQUESTS_ONLY` | Bucket does not require secure transport |
| `ENCRYPTED_VOLUMES` | Attached volume is not encrypted |
| `RDS_STORAGE_ENCRYPTED` | Database storage is not encrypted |
| `IAM_USER_MFA_ENABLED` | User has no multi-factor authentication |
| `MFA_ENABLED_FOR_IAM_CONSOLE_ACCESS` | Console user has no multi-factor authentication |
| `EC2_IMDSV2_CHECK` | Instance allows IMDSv1 |
| `CMK_BACKING_KEY_ROTATION_ENABLED` | Customer key has no rotation |

## Group 3: hygiene and visibility

| Rule identifier | Meaning |
|---|---|
| `ACCESS_KEYS_ROTATED` | Access key is older than the rule's maximum age |
| `IAM_PASSWORD_POLICY` | Password policy does not meet the rule |
| `VPC_FLOW_LOGS_ENABLED` | VPC has no flow logs |
| `VPC_DEFAULT_SECURITY_GROUP_CLOSED` | Default group has rules |
| `CLOUDTRAIL_S3_DATAEVENTS_ENABLED` | No data events for object-level logging |
| `GUARDDUTY_ENABLED_CENTRALIZED` | Threat detection not enabled as required |
| Tagging and naming rules | Governance only |

## Context adjustments

- Raise a rule one group if the resource holds data, is production, or is internet facing
- Lower a rule one group if the resource is a test resource or has a documented exception
- Custom rules and rules not listed here: rank by what the rule checks, and say so

## Treat these separately

- `INSUFFICIENT_DATA` and `NOT_APPLICABLE` are not violations. Report them in a different section
- Remediation exists for some rules. Having it configured is not the same as the resource being fixed
