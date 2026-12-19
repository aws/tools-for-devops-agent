# Assessment: is the customer network ready for RISE, and what will break first

Use for a new or changed link, a go-live, a periodic review, or "what should we fix before it breaks". The assessment reads the customer's accounts, applies the design in `network-design.md`, and ends with a verdict, findings with owners, and what only SAP can confirm. It changes nothing.

## 1. Steps

1. **Map.** Load or build the connection map (`connection-map.md`). The model decides which checks apply.
2. **Read.** Run the `readiness` bundle (`run-protocol.md`) for each account and Region in the map. Run the checks in section 2 that apply to the model.
3. **Specialist.** If the Networking specialist is active, ask H1 (path from the main source network to the connection point), H5 (security findings) and H6 (resiliency and monitoring gaps), using `networking-specialist.md`. Merge by its rules.
4. **Prove (optional, with approval).** `probe_dns_resolve` and `probe_tcp_connect` from one source host, to confirm what the reads say, and `probe_tls_handshake` for the HTTPS ports. Give the Systems Manager statement from `check-host-probes.md`. Without probes the verdict says "configuration reviewed, traffic not tested" and why.
5. **SAP-side list.** Add the items only SAP can confirm (section 4).
6. **Verdict and report** (section 5).

## 2. Readiness matrix

`Applies` shows the model: P PrivateLink, T Transit Gateway, V VPC peering, H any model with a hybrid (VPN or Direct Connect) link, X a source in another Region, L a customer load balancer in front of RISE. `If not` is the severity when the pass criterion is not met.

| # | Area | Check | Pass criterion | Applies | If not | Owner |
|---|---|---|---|---|---|---|
| R1 | Addressing | `check_vpc_cidrs` | No customer or on-premises CIDR overlaps the RISE CIDR | T, V (INFO for P) | CRITICAL | Customer with SAP |
| R2 | Connection point | `check_tgw_inventory` | RISE-facing attachment `available` and `associated` | T | CRITICAL | Customer; SAP if `pendingAcceptance` |
| R3 | Connection point | `check_endpoint_or_peering` | Endpoint `available`, or peering `active` | P, V | CRITICAL | Customer; SAP if pending |
| R4 | Routing | `check_tgw_routes` | Active route to the RISE CIDR toward the RISE-facing attachment; no blackhole | T | CRITICAL | Customer |
| R5 | Routing | `check_tgw_routes` | Return routes to every customer and on-premises CIDR in the RISE-associated table | T | HIGH | Table owner |
| R6 | Routing | `check_vpc_routes` | The RISE CIDR (or a covering prefix) routes to the Transit Gateway or peering on every SAP-facing subnet; PrivateLink has no such route | T, V | HIGH | Customer |
| R7 | Segmentation | `check_tgw_inventory` | Default association and propagation are off where the hub carries RISE; only intended attachments are associated with the table that reaches RISE | T | MEDIUM | Customer |
| R8 | Filtering | `check_security_groups` | Egress and, for endpoints, ingress allow the SAP ports from the source CIDRs | all | HIGH | Customer |
| R9 | Filtering | `check_network_acls` | Ports out and ephemeral ports in are allowed; no earlier deny | all | HIGH | Customer |
| R10 | Name resolution | `check_dns_config` | VPC DNS on; a forwarding rule for the RISE zone, associated with each source VPC; resolver endpoints in two zones | all | HIGH | Customer |
| R11 | Hybrid link | `check_vpn_state` | Both tunnels `UP`, routes accepted, no flapping in 7 days | H | HIGH (one tunnel), CRITICAL (none) | Customer |
| R12 | Hybrid link | `check_direct_connect` | Connection and virtual interface `available`, BGP `up`, two connections or a VPN backup | H | HIGH | Customer |
| R13 | Hybrid link | `check_vpc_block_public_access` | A gateway instance in a VPC is not blocked from IKE and ESP | H (gateway on EC2) | HIGH | Customer |
| R14 | Resilience | `check_endpoint_or_peering`, `check_tgw_inventory` | Attachments and endpoints in two or more Availability Zones | all | MEDIUM | Customer |
| R15 | Observability | `check_flow_logs` | Active flow logs on the source VPCs and on the Transit Gateway | all | MEDIUM | Customer |
| R16 | Observability | `check_alarms` | Alarms with an action on tunnel or connection state and on Transit Gateway drops | all | MEDIUM | Customer |
| R17 | Change history | `check_recent_changes` | No unreviewed network change in the last 7 days | all | INFO | Customer |
| R18 | AWS events | `check_health_events` | No open event for the services in use | all | INFO | AWS |
| R19 | Cross-Region | `check_tgw_peering` | Peering `available`; static routes for every source and RISE CIDR on both hubs | X | HIGH | Customer; SAP if pending |
| R20 | IPv6 | `check_ipv6` | No dual-stack client gets an IPv6 answer for a RISE name without an IPv6 path; IPv6-only subnets have DNS64 and NAT64 | all with IPv6 | HIGH | Customer |
| R21 | Packet size | `check_path_mtu_config` | MSS clamped on the VPN device; Direct Connect router MTU equals the virtual interface MTU; inbound ICMP not denied by network ACLs | H | HIGH | Customer |
| R22 | Hybrid resilience | `check_direct_connect` | Connections in two locations on different devices, or a VPN backup; a completed failover test | H (Direct Connect) | HIGH (one location), MEDIUM (no test) | Customer |
| R23 | Load balancer | `check_load_balancer` | Targets healthy, two zones, egress allows target and health check ports | L | HIGH | Customer; SAP for the RISE security group |
| R24 | Placement | `check_zone_placement` | An attachment subnet or endpoint interface in every zone ID with SAP clients | T, P | MEDIUM | Customer |
| R25 | Capacity | `check_capacity_trend` | Peak under 80% of every link limit, now and at 90 days; backup path carries the peak | all | HIGH | Customer |
| R26 | Data plane | `check_flow_log_summary` | No `REJECT` on a SAP port in the map in 24 hours | all | HIGH | Customer |

If an item cannot be read (denied, account not in scope), record `not checked` with the reason. Do not mark it pass.

## 3. Severity

| Severity | Meaning | Act within |
|---|---|---|
| CRITICAL | No path now, or a configuration that drops traffic | Before go-live, or now |
| HIGH | A single failure causes an outage, or a port or name does not work | 7 days |
| MEDIUM | Gap against best practice; slower detection or recovery | 30 days |
| LOW | Hygiene | Next review |
| INFO | Informational, or the confirming signal was unavailable | None |

## 4. What only SAP can confirm

List these in every assessment as open items for SAP (they are not failures):

1. The RISE CIDR, the endpoint service name, the RISE DNS zone and resolver addresses, and the SAP host names and port list match what the customer used.
2. The connection request is accepted and SAP's return routes exist.
3. The RISE security groups and network ACLs allow the customer source CIDRs on the agreed ports.
4. The load balancer targets are healthy and no change window is open.
5. The reverse direction (RISE to customer) is built if the integrations need it.

## 5. Verdict and report

Verdict, one line:
- **Ready**: no CRITICAL or HIGH finding, and the reads covered the connection point, routes, filtering, name resolution and the link.
- **Ready with conditions**: no CRITICAL, one or more HIGH or MEDIUM findings with owners and dates.
- **Not ready**: at least one CRITICAL finding, or the connection point is missing.
- **Cannot assess**: the reads needed for the verdict were denied or out of scope. Name them.

Report order:
1. Verdict and one sentence why.
2. Scope: model, accounts, Regions, source networks, the time of the reads (UTC), and whether traffic was tested.
3. Findings table: id, severity, finding, evidence (resource id, value), owner, fix (the change for the owner to make).
4. Networking specialist findings, marked as its own, with what it could not verify.
5. Not checked and why.
6. Open items for SAP (section 4).
7. Next step and its owner.

Findings that need a change describe it in words for the owner (section 6). The agent does not run it and does not write the command. For a fix that SAP must make, put it in the issue pack (`raise-issues.md`). For a scored summary, use the scorecard in `scenario-playbooks.md` section 1.

## 6. Describing a fix for the owner

Describe each fix in words, never as a command, API call or script, not even for the owner to run. The owner's change process produces the command. Each fix names:

- the resource id, account and Region;
- what changes: the setting and the new value (for example "a static route for the RISE CIDR to the RISE-facing attachment in the customer route table");
- why: the finding and its evidence;
- the owner and that it needs change control;
- how it is reversed;
- which check to run afterwards to confirm it (the same check that found the fault).
