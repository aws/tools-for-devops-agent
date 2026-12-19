# Severity definitions

| Severity | Meaning | Response (derived) |
|---|---|---|
| **CRITICAL** | Active outage or data-loss risk (application down, central services missing, updates deactivated) | 24 to 48 hours |
| **HIGH** | Serious risk: act within a week (tRFC or IDoc errors older than 24 h, canceled critical jobs, all dialog processes busy, a queue that dropped requests) | Within 1 week |
| **MEDIUM** | Gap against best practice | Within 30 days |
| **LOW** | Minor hardening or hygiene | When convenient |
| **INFO** | Observation with no published limit, or the confirming signal was unavailable | Document or monitor |

Response times are operational guidance derived by this skill, not commitments by AWS or SAP. The thresholds that set a severity are skill defaults: the customer's own limits override them (`findings-catalog.md`).
