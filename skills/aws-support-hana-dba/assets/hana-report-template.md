# HANA diagnosis report

Use this layout for a full review. Keep a short question to the first three parts. One table at most; no raw dumps of SQL text.

## 1. Verdict
One line: healthy, degraded, at risk, down or unknown, the system (SID) and the host. Example: "HANA `<SID>` on `<host>` is healthy; the last full data backup is 12 days old."

## 2. Evidence
Numbers with units, the host, the UTC time and the source check. State the window and, for counters, the uptime.

| Finding ID | Severity | Observed (value, unit) | Host | UTC time | Source check | Threshold source |
|---|---|---|---|---|---|---|
| `HANA-xxx-nnn` | `SEVERITY` | `<value>` | `<host>` | `<time>` | `check_hana_...` | skill default, or the customer's limit |

Label each cause confirmed, likely or hypothesis. Say which reading a restart explains.

## 3. Not checked or not available
Checks not run and why (no directed actions, no grant, a trace off, a host that refused SQL), empty results with the likely reason, truncated output, history limits, and anything outside this skill (`failover readiness: not assessed`).

## 4. Next step and owner
The single next step, who owns it (DBA, SAP Basis, the cluster owner, the AWS administrator) and what would confirm it. Describe fixes; never run them. Include the exact script for a human when a check could not run.

## 5. Scope line
"Read-only review, SID `<SID>`, Region `<region>`, window `<UTC start to end>`. Thresholds are defaults unless stated."
