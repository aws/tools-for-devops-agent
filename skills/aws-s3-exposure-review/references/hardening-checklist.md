# S3 hardening checklist

These checks are in addition to exposure. Report each as pass, gap, or not readable.

| Check | Pass | Gap |
|---|---|---|
| Default encryption | SSE-S3 or SSE-KMS configured | No configuration, or a KMS key that is disabled or pending deletion |
| Encryption in transit | Policy denies requests where secure transport is false | No such statement |
| Versioning | Enabled where data is not reproducible | Not enabled on buckets that hold records or backups |
| Access logging | Server access logging or object-level trail data events enabled for sensitive buckets | Neither enabled |
| ACLs | Disabled through bucket owner enforced ownership | ACLs still active |
| External principals | None, or restricted by conditions and documented | Cross-account principal with no condition |
| Lifecycle | Expiration or transition rules exist where data is temporary | None where the bucket is used for temporary data |

## Notes

- A KMS-encrypted bucket depends on the key policy. If the bucket is shared with another account, check that the key policy allows that account
- Logging to the same bucket being logged is a finding, because it can create loops and grows the bucket
- Do not recommend turning on public access to fix an application error
- When recommending a transport security statement, describe its intent and have a human review the exact policy before applying
