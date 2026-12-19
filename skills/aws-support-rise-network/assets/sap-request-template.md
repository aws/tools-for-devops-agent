# RISE Connectivity Request: <customer>, <UTC timestamp>

## 1. Summary
- **Symptom:** <what fails, error text, ports>
- **Source:** <host or subnet, IP, site>, <Region>
- **Target:** <RISE host name>, port(s) <list>
- **Started:** <YYYY-MM-DDTHH:MM:SSZ>   **Last good:** <time>
- **Scope:** <one user | one site | all>   **Business impact:** <in the customer's words>

## 2. Verdict
- **Fault domain:** SAP_Side by elimination  |  Request for SAP action  |  Customer side not fully verified
- **Evidence:** <one paragraph: what reaches the connection point and what does not return>
- **Confidence:** confirmed | likely | hypothesis

## 3. Customer-side checks (all read-only, with times)
| Check | Result | Resource | UTC time | Method |
|---|---|---|---|---|
| Connection point state | <available / accepted> | <id> | <time> | read |
| Route to the RISE CIDR | <active, via attachment id> | <id> | <time> | read |
| Return routes in the RISE-associated table | <present / not visible> | <id> | <time> | read |
| Security group and ACL for <port> | <allowed> | <ids> | <time> | read |
| Tunnels or BGP | <both up> | <id> | <time> | read |
| Name resolution | <resolves to X> | <host> | <time> | probe |
| Transit Gateway drops | <0 over window> | <attachment id> | <time> | read |
| Path verification | <verified to the connection point> | | <time> | specialist-verified |
| Recent changes (60 min before) | <none, or list> | | <time> | read |
| Customer-side changes in the last 7 days | <time, principal, event, resource; or "no changes found in the 7-day period"> | | <time> | read |
| Reachability Analyzer (if the owner ran one) | <reachable or not, last hop, explanation code; or "not run"> | <analysis id> | <time> | read |

## 4. Data-plane evidence
<Up to 100 Transit Gateway or VPC flow-log records from the 30 minutes before the diagnosis, showing the requests into the RISE-facing attachment and whether any reply exists for the same source and destination pair; or the probe table: port, samples in ms, result code, median. If none: "No flow log records found in the query window.">

## 5. Latency attribution (only for a latency issue)
<Segment table from latency-attribution.md: baseline, measured, added time, share; probes used; sample counts; conditions that were clean.>

## 6. Not visible from the customer side
- RISE security groups and network ACLs
- RISE route tables and the return path
- Load balancer listeners, target groups and target health
- The SAP hosts and the services on them
- The path between the RISE connection point and the SAP hosts

## 7. Questions for SAP
1. Is the SAP system <SID> up and healthy, and are its services running?
2. Is the front door target for <RISE host name>, port <port>, healthy?
3. Do the RISE security groups and ACLs allow <source CIDR(s)> on <port list>?
4. Do return routes to <customer and site CIDRs> exist in the RISE VPC?
5. Is a connection request waiting for acceptance (<id>, since <time>)?
6. Was there a change window or a configuration change on the SAP side since <time>?
7. Please confirm the RISE CIDR, DNS zone and resolver addresses on record for this tenant.

## 8. Requested action
<The specific action SAP must take, or "diagnose and report".>

_Prepared by the agent from read-only checks; to be submitted by the customer._
