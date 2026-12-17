# Severity definitions

| Severity | Meaning | Response (derived) |
|---|---|---|
| **CRITICAL** | Active outage or imminent freeze (HANA down, log volume above 90%) | 24 to 48 hours |
| **HIGH** | Serious risk: act within a week (licence under 7 days, data backup older than 30 days, a blocked transaction over 600 s, replication not in sync) | Within 1 week |
| **MEDIUM** | Gap against best practice | Within 30 days |
| **LOW** | Minor hardening | When convenient |
| **INFO** | Observation with no published limit, or the confirming signal was unavailable | Document or monitor |

Response times are operational guidance derived by this skill, not commitments by AWS or SAP. The thresholds that set a severity are skill defaults: the customer's own limits override them (`findings-catalog.md`).
