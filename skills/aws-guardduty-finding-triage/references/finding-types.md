# GuardDuty finding types and affected-resource classes

Findings follow `ThreatPurpose:ResourceTypeAffected/ThreatFamilyName.DetectionMechanism!Artifact`.

## Reading the type

| Part | Meaning |
|---|---|
| Threat purpose | What the actor is trying to do, for example `Backdoor`, `CryptoCurrency`, `Recon`, `UnauthorizedAccess`, `Persistence`, `Stealth`, `Exfiltration`, `Impact`, `Policy`, `Trojan` |
| Resource type affected | `EC2`, `IAMUser`, `S3`, `Kubernetes`, `Lambda`, `RDS`, and others |
| Threat family and mechanism | The specific behavior and how it was detected, such as `InstanceCredentialExfiltration.OutsideAWS` or `BitcoinTool.B!DNS` |

## Classes used by this skill

| Class | Typical finding types | Evidence path |
|---|---|---|
| Credential | `UnauthorizedAccess:IAMUser/...`, `Persistence:IAMUser/...`, `Stealth:IAMUser/CloudTrailLoggingDisabled`, `UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.OutsideAWS`, `UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.InsideAWS`, `UnauthorizedAccess:IAMUser/ConsoleLoginSuccess.B` | Principal and access key evidence in CloudTrail |
| Workload | `CryptoCurrency:EC2/BitcoinTool.B!DNS`, `Backdoor:EC2/C&CActivity.B!DNS`, `Trojan:EC2/...`, `UnauthorizedAccess:EC2/SSHBruteForce`, `Recon:EC2/PortProbeUnprotectedPort` | Instance, network interface, security group, and flow log evidence |
| Data store | `Policy:S3/BucketPublicAccessGranted`, `Policy:S3/BucketAnonymousAccessGranted`, `Exfiltration:S3/AnomalousBehavior`, `Impact:S3/...` | Bucket policy, public access block, and access log evidence |
| Other | Kubernetes, Lambda, RDS, runtime findings | CloudTrail on the resource identifier, then report limits |

## Interpretation notes

- `InstanceCredentialExfiltration.OutsideAWS` means credentials issued to an instance role were used from an IP outside AWS. Treat as high priority until the IP is explained.
- `InstanceCredentialExfiltration.InsideAWS` means the credentials were used from a different AWS account or resource than the one they were issued to. Check for cross-account automation first.
- `Recon:EC2/PortProbeUnprotectedPort` is common internet background noise on public instances. It becomes meaningful when it is followed by successful logins or by a Backdoor or Trojan finding on the same instance.
- `Policy:` findings describe a configuration change, not an attack in progress. Confirm who made the change in CloudTrail before treating it as malicious.
- Counts above 1 mean the behavior repeated. Compare first seen and last seen to judge whether it is ongoing.
