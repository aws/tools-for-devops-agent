# Triage playbook: where is the fault, and who owns it

Use when SAP in RISE is unreachable, a port fails, connections reset or drop, a site is cut off, or a VPN or Direct Connect session is down. The aim is a fault domain with evidence in about five minutes of reads, then a branch for the cause. For slow-but-working connections see `latency-attribution.md`.

## 1. Frame the incident

Collect in one message, from the user and the map. Do not ask for what the map holds.

| Item | Why |
|---|---|
| Symptom in the user's words, and the error text (timeout, refused, reset) | A timeout is a drop. Refused is something answering. Reset is a device or the server closing |
| Source: a host, a subnet, a site, or all | Scope decides the branch |
| Target: RISE host name and port | Use the name, never the IP |
| First seen and last good (UTC) | Sets the change window and the metric window |
| Scope: one user, one site, all, or one port | A single port failing on all sources points behind the line |
| Recent change by the customer, SAP or the carrier | Starts `check_recent_changes` |

State the incident back in one line before you read anything. A triage needs a source, a target name, a port (1 to 65535) and a start time. If one is missing or malformed, run no check: name each missing or invalid item and ask for it once.

The verdict comes within about 5 minutes. A check that has not returned by then is listed as "not completed", and the verdict is given on the rest.

## 2. First pass (read-only, about five minutes)

Run the `first-pass` bundle, then `filtering` if the first pass finds nothing. Read both directions.

| # | Check | Healthy result |
|---|---|---|
| 1 | `check_tgw_inventory` or `check_endpoint_or_peering` | Connection point `available` and `associated` or `active` |
| 2 | `check_tgw_routes` | Active route to the RISE CIDR; return routes present; no blackhole |
| 3 | `check_vpc_routes` | Source subnet routes the RISE CIDR to the connection point |
| 4 | `check_vpn_state` or `check_direct_connect` | Both tunnels `UP` with accepted routes, or BGP up |
| 5 | `check_recent_changes` | No unexpected network change before the first report |
| 6 | `check_tgw_metrics` | No drops, bytes in both directions |
| 6a | `check_tgw_flow_log_query`, if Transit Gateway Flow Logs exist | No loss to no route or blackhole; records in both directions on the RISE-facing attachment |
| 7 | Networking specialist H1, if active | Path verified from source to the connection point |

Then, if approved, from the source host: `probe_dns_resolve`, then `probe_tcp_connect` to the RISE name on the failing port and on one working port for comparison. Give the Systems Manager statement from `check-host-probes.md` when you propose them, and again if they cannot run.

## 3. Decision table

Work down the table. The first row that matches decides the fault domain. "Evidence" names the check.

| # | Observation | Fault domain | Evidence | Next |
|---|---|---|---|---|
| 1 | Connection point `pendingAcceptance`, `pending-acceptance`, `rejected` or `failed` | `SAP_Side` (waiting) or `Customer_Side` (failed to create) | `check_tgw_inventory`, `check_endpoint_or_peering` | Raise to SAP for acceptance; or fix the creation error |
| 2 | RISE route absent or `blackhole` in the customer table; or `PacketDropCountNoRoute` or `Blackhole` above 0 on the RISE-facing attachment; or flow log records lost to no route or blackhole (on the source attachment) | `Customer_Side` | `check_tgw_routes`, `check_tgw_metrics`, `check_tgw_flow_log_query` | Owner restores the route. Check `check_recent_changes` for the cause |
| 3 | Source subnet has no route to the RISE CIDR, or sends it to a NAT or internet gateway | `Customer_Side` | `check_vpc_routes` | Owner adds the route |
| 4 | Forward flow `REJECT` at the source; or egress or ACL rule missing for the port | `Customer_Side` | `check_flow_log_query`, `check_security_groups`, `check_network_acls` | Owner opens the port on the customer side |
| 4a | One SAP port newly `REJECT`, and a security group revoke or modify event removed it just before | `Customer_Side` (confirmed drift) | `check_sg_change_history`, `check_flow_log_summary` | Security group owner restores the rule |
| 4b | Source in another Region, and the source CIDR is missing on one of the two hubs | `Customer_Side`, or SAP if SAP owns that table | `check_tgw_peering` | Owner adds the route on that hub |
| 4c | Customer load balancer targets `Target.Timeout` with the load balancer egress or route missing | `Customer_Side` | `check_load_balancer` | Owner fixes the egress or route |
| 5 | Name does not resolve, or resolves to a public address, from the source VPC | `Customer_Side` | `check_dns_config`, `probe_dns_resolve` | Owner fixes the rule or the association; for deep DNS use `aws-vpc-dns-investigation` |
| 6 | Both tunnels down, or BGP down with the device healthy, no customer change | `AWS_Side` candidate | `check_vpn_state`, `check_health_events` | Open an AWS Support case (`raise-issues.md`) |
| 7 | Both tunnels down or flapping after a customer change; or `AcceptedRoutes` is 0 | `Customer_Side` | `check_vpn_state`, `check_recent_changes` | Customer network team checks the device and the BGP configuration |
| 8 | Works from the cloud source, fails from on-premises | `Customer_Side` (hybrid link or on-premises) | `probe_tcp_connect` from two sources, `check_vpn_state` | Look at the link, the on-premises routes and firewall |
| 9 | Fails from both the cloud source and on-premises, and routes and tunnels are healthy | Continue to row 10 | | |
| 10 | Customer side clean on rows 1 to 8 (every condition read, none violated), traffic reaches the RISE-facing attachment (`BytesIn` above 0, forward Transit Gateway flow records, or forward flow `ACCEPT`), and nothing returns; or only some ports fail on all sources | `SAP_Side` **by elimination** | `check_tgw_metrics`, `check_tgw_flow_log_query`, `check_flow_log_query`, probes, H7 | Build the evidence pack and raise to SAP |
| 11 | Every probe connects at baseline speed but users are slow or fail after connect | `Application_Layer` | `probe_tcp_connect` | Hand to `aws-support-basis-admin` or `aws-support-hana-dba` |
| 12 | Connects succeed but are slow | Latency | `probe_tcp_connect` | `latency-attribution.md` |
| 12a | Connects succeed, TLS stalls or large transfers hang | Packet size or TLS | `probe_tls_handshake`, `probe_path_mtu`, `check_path_mtu_config` | `scenario-playbooks.md` sections 6 and 7 |
| 12b | Slow first connect only from dual-stack clients | IPv6 | `check_ipv6`, `probe_dns_resolve` | `scenario-playbooks.md` section 8 |
| 13 | Intermittent failures | `Customer_Side` first | `check_vpn_state` (flapping), `check_vpn_tunnel_logs`, `check_recent_changes`, `check_alarms` | Stability check, `scenario-playbooks.md` section 11 |
| 14 | Any required check not run or denied, so no row can be matched | `Indeterminate` | | Name the checks still to run |

Rules for the table:
- **Row 10 needs all of its conditions.** If any customer-side condition is "not evaluable" the result is `Indeterminate`, not `SAP_Side`. List the conditions that could not be read.
- **Elimination covers only the paths probed.** A delay or block that applies only to one source range inside RISE looks identical to a customer fault from the outside. Say so.
- **Port-specific failure** (some ports work, others fail, on both sources and the same ports) points to a listener, a load balancer target group or a service behind the line. It is `SAP_Side` by elimination once the customer-side filtering is clean.
- **One source fails, another works:** compare their subnets, route tables, security groups and resolver rules. The fault is almost always customer-side between them.
- Before row 10 is reported, ask H7 if the specialist is active, and say what it could not verify.

## 4. Branches

**All ports fail from every source (timeouts).**
Rows 2 and 3 first. Then the connection point state. The usual causes: a deleted or blackholed route, a detached attachment, a changed security group. `check_recent_changes` usually names it.

**Only some ports fail.**
Compare a failing and a working port from the same source. If the customer filtering allows both and both sources agree, the cause is behind the line (row 10, port-specific). If only one source fails, it is customer filtering or a route on that source.

**Works from the cloud, fails from a site.**
`check_vpn_state` or `check_direct_connect`, the on-premises route and firewall (not visible: ask the on-premises owner), and `check_tgw_routes` for the site's CIDR. Check the return route for the site CIDR.

**Tunnel down or flapping.**
`check_vpn_state` for the status message, the last change time and the outside IPs. If a gateway instance is used, `check_vpc_block_public_access`. Compare the time with `check_recent_changes` and `check_health_events`. For `AWS_Side`, collect the VPN id, both outside IPs, the times and the status messages for the case.

**Resets or idle drops.**
Resets after minutes of idle on long-lived SAP connections can come from a firewall or a device that expires idle sessions, not from a route. Ask the Networking specialist (H2). For packet-level work, hand over to `network-log-analyzer`.

**Large transfers hang.**
A maximum transmission unit mismatch (for example across a VPN) hangs large packets while small ones work. Follow `scenario-playbooks.md` section 6: `check_path_mtu_config`, then `probe_path_mtu` and `probe_tls_handshake` with approval. For packet-level proof hand over to `network-log-analyzer`.

**504 from a customer load balancer, one port newly failing, a new VPC in another Region, a slow dual-stack client.**
Use the matching section of `scenario-playbooks.md`.

**Name resolution.**
`probe_dns_resolve` from two hosts. A different answer means a different resolver path.

## 5. False alarms

- Probing the RISE host IP instead of the name times out on a healthy network. Probe the name.
- An empty flow-log query within 10 minutes of a change is normal. Transit Gateway flow records take 1 to 4 minutes, and records for on-premises traffic can take more than 5.
- No-route drops are logged on the source attachment, not on the RISE-facing one.
- One forward record at the window edge, or retransmissions of a connection opened before the fault, are not live traffic.
- An empty list from a describe call on defaults means the wrong Region.
- A single slow first sample is a warm-up outlier. Use the median.
- RISE resources queried from the customer account return empty or `NotFound`, not `AccessDenied`. That is the boundary, not a fault.
- A `PacketDropCount` figure left by an earlier fault outside the incident window is not this incident. Keep the window.
- `pendingAcceptance` is a request waiting for SAP, not a customer defect.

## 6. Answer shape

1. Verdict: fault domain, one line, with the confidence label (confirmed, likely, hypothesis).
2. Evidence table: check, resource id, Region, UTC time, result, label (`read`, `specialist-verified`, `inferred`).
3. Not checked, and what is not visible from the customer side.
4. Next step and its owner. If an issue pack is needed, say so and build it (`raise-issues.md`).
5. For a change the customer must make, the change in words: resource id, setting, value, reason and owner. Do not write the command, and the agent never runs it.
