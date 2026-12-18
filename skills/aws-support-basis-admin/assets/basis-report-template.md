# SAP Basis diagnosis report

Use this layout for a full review. Keep a short question to the first three parts. One table at most; no raw dumps of log lines, SQL text or user lists.

## 1. Verdict
One line: healthy, degraded, at risk, down or unknown, the SID and the instance or host. Example: "SAP `<SID>`: central services up, both application servers stopped since `<UTC time>`."

## 2. Evidence
Numbers with units, the instance and host, the UTC time and the source check. State the window and how long the instance has run.

| Finding ID | Severity | Observed (value, unit) | Instance / host | UTC time | Source check | Threshold source |
|---|---|---|---|---|---|---|
| `BASIS-xxx-nnn` | `SEVERITY` | `<value>` | `<instance, host>` | `<time>` | `check_sap_...` | skill default, or the customer's limit |

Label each cause confirmed, likely or hypothesis. Say which reading a stopped instance or a restart explains. Quote the system-log time range you read and collapse repeated lines into one event with a count.

## 3. Not checked or not available
Checks not run and why (no directed actions, a host not managed by SSM, a grant missing so a status decode is unconfirmed), instances not read, empty results with the likely reason, truncated output, and anything outside this skill (`failover readiness: not assessed`).

## 4. Next step and owner
The single next step, who owns it (SAP Basis, the DBA, the cluster owner, the AWS administrator, the functional team) and what would confirm it. Describe fixes; never run them. Include the exact script for a human when a check could not run.

## 5. Scope line
"Read-only review, SID `<SID>`, Region `<region>`, window `<UTC start to end>`. Thresholds are defaults unless stated."
