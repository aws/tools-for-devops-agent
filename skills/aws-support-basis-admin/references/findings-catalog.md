# Findings catalog

Raise a finding only from this catalog. Each finding has a stable ID, a severity, the value you observed and the check that produced it. Quote them as `BASIS-UPD-001 (HIGH)`. The thresholds are skill defaults: **no SAP or AWS document publishes them as limits**, so state them as defaults and let the customer's own limit override. A reading with no default here, or with no customer limit, is reported as `INFO` with the value and no severity claim. Severity meanings are in `severity-definitions.md`.

If the confirming signal is missing (the instance is stopped, a decode failed with SQL 258, a table is empty because the system is idle), report the finding as `INFO (unconfirmed)` and name the missing signal. Never raise a finding from an empty result or from a stale alert.

| ID | Finding | Source check | Default trigger | Severity |
|---|---|---|---|---|
| BASIS-INST-001 | An application instance is not running | `check_sap_state_preamble`, `check_sap_processes` | dispatcher GRAY, `GetProcessList` exit 4 or 1 | CRITICAL when users are affected; otherwise HIGH |
| BASIS-INST-002 | Central services not available | `check_sap_enqueue_server`, `check_sap_state_preamble` | no node answers the lock table, or the message server is missing in the instance list | CRITICAL |
| BASIS-INST-003 | Application restarted recently | `check_sap_state_preamble` | process start times within a few hours | INFO (cold buffers and counters; say so) |
| BASIS-WP-001 | Dialog work processes saturated | `check_sap_work_process_snapshot` | 80% or more of the `DIA` processes of one instance Running; all of them | MEDIUM; HIGH |
| BASIS-WP-002 | A request runs too long in a dialog process | `check_sap_work_process_snapshot` | longer than 300 s; longer than 1,200 s (`rdisp/max_wprun_time` may not be readable; use the customer's value if given) | MEDIUM; HIGH |
| BASIS-Q-001 | Dispatcher queue reached its limit | `check_sap_dispatcher_queue` | high-water mark at 50% or more of its maximum; equal to its maximum (requests were dropped) | MEDIUM; HIGH |
| BASIS-UPD-001 | Pending update records | `check_sap_update_records` | any older than 15 min; older than 1 h | MEDIUM; HIGH |
| BASIS-UPD-002 | Update deactivated | `check_sap_system_log` | message `R0R` in the window | CRITICAL |
| BASIS-LOCK-001 | Lock held by the same owner and object across two reads | `check_sap_locks`, `check_sap_enqueue_server` | same owner and object in two reads minutes apart while users report a block | HIGH |
| BASIS-JOB-001 | Canceled background jobs | `check_background_jobs` | one or more in 24 h; a job the customer names as critical | MEDIUM; HIGH |
| BASIS-JOB-002 | Jobs waiting for a batch process | `check_background_jobs` | any ready job older than 15 min; older than 60 min while all `BTC` processes are Running | MEDIUM; HIGH |
| BASIS-JOB-003 | Active job far beyond its usual runtime | `check_background_jobs` | more than twice the usual runtime; four times (ask the user for the usual) | MEDIUM; HIGH |
| BASIS-SPOOL-001 | Spool backlog growing | `check_spool_requests` | the count grows between two reads | LOW |
| BASIS-RFC-001 | tRFC or qRFC entries in an error state | `check_sap_rfc_errors`, `check_sap_qrfc_luw_errors` | oldest older than 1 h; older than 24 h | MEDIUM; HIGH |
| BASIS-IDOC-001 | IDoc errors or backlog | `check_sap_idoc_errors`, `check_sap_ale_distribution` | oldest older than 1 h; older than 24 h | MEDIUM; HIGH |
| BASIS-WF-001 | Work items in error | `check_sap_workflow_errors` | any in `ERROR`; oldest older than 7 days | MEDIUM; HIGH |
| BASIS-TRN-001 | Open customer transport requests | `check_transport_status` | modifiable and not owned by `SAP`, older than 30 days; older than 90 days. SAP-owned modifiable requests are shipped content: report their count separately | LOW; MEDIUM |
| BASIS-LOG-001 | RED system-log event naming a stop or signal | `check_sap_system_log` | `Q1V`, a signal, or a terminated ICM in the window | HIGH |
| BASIS-ALR-001 | Current CCMS alert | `check_sap_ccms_alert_tree` | RED or YELLOW with `AlTime` inside the window. An old time is history: INFO | MEDIUM; INFO |
| BASIS-KRN-001 | Kernel patch below the customer's floor | `check_sap_profile_parameters`, `disp+work -V` | below the customer's floor. The default floor of 100 is not an SAP recommendation: with no customer floor report INFO | MEDIUM; INFO |

Rules for using the catalog:
- A finding records the observed value, the instance and host, the UTC time and the threshold source ("skill default" unless the customer gave a limit).
- One finding per cause. A stopped instance (`BASIS-INST-001`) explains most other readings: report it first and say which readings it explains.
- Do not raise a finding for a check that did not run, or for a status letter whose decode failed with SQL 258 (report INFO (unconfirmed)).
- Do not combine findings into a score.
