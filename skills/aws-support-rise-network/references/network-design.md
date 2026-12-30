# Core network design and cross-VPC connectivity for RISE

Load this in assessment mode, when a new link is planned, and when a triage finding traces back to a design choice. It states the design the checks assume, why each choice matters, and which check proves it. It is guidance for the customer's network team. The agent never builds any of it.

The pattern has three parties: an on-premises network, a landing-zone (hub) account that owns the Transit Gateway, and the SAP-managed RISE account. The RISE side is a black box behind one connection point.

## 1. Design principles

1. **One connection point, owned and documented.** Know exactly which attachment, endpoint or peering is the line. Everything on the customer side of it is the customer's to design and prove.
2. **Non-overlapping addressing for routed models.** Peering and Transit Gateway need unique CIDRs across the customer VPCs, the on-premises sites and the RISE CIDR. Fix addressing before building anything. PrivateLink tolerates overlap but do not rely on it.
3. **Explicit routing over defaults.** Disable default route table association and propagation on the Transit Gateway when it carries RISE, and associate each attachment on purpose. That keeps non-production VPCs from learning a route to RISE by accident.
4. **Routes in both directions.** Forward route to the RISE CIDR on every source route table, and a return route to every customer and on-premises CIDR in the table that the RISE-facing attachment is associated with.
5. **Name based access.** RISE exposes SAP through a front door (for example an internal load balancer) and host names. Applications use the names. A direct connection to the SAP host's private address usually has no return route and fails even when the network is healthy.
6. **Two of everything on the hybrid link.** Two tunnels per VPN connection (both configured on the customer device), a second connection or a VPN backup for Direct Connect, two Availability Zones for attachments and endpoints.
7. **Least-privilege filtering, stateful where possible.** Open the SAP ports from known source CIDRs. Keep network ACLs simple, with ephemeral return ports open.
8. **Observable by default.** Flow logs on the source VPCs and the Transit Gateway, alarms on tunnel and connection state, and a recorded healthy baseline for connect times.
9. **Separate who can change what.** Network changes go through change control with a named owner. The skill's output is the evidence for that process.

## 2. Reference design: segmented Transit Gateway hub

Use when there is more than one VPC, or on-premises users, or both.

| Item | Design | Why |
|---|---|---|
| Transit Gateway | In a network or landing-zone account; default association and propagation **disabled** when it carries RISE | Routing is explicit. Nothing reaches RISE unless its attachment is associated with the right table |
| Customer route table | Associated with the customer VPC attachments and the VPN or Direct Connect attachment. Holds a **static route to the RISE CIDR** toward the RISE-facing attachment, plus propagated customer and on-premises CIDRs | One place where "what can reach RISE" is decided. A static route is easy to audit; it is also what a mistaken delete or a detached attachment turns into a blackhole |
| RISE route table | Associated with the RISE-facing attachment. Holds the customer and on-premises CIDRs (propagated or static) | The return path. Without it, traffic reaches RISE and nothing comes back |
| RISE-facing attachment | The demarcation point. A VPC attachment in the RISE account shared through AWS RAM, or the Transit Gateway peering SAP agrees to | Everything behind it is SAP's |
| Attachments | Subnets in at least two Availability Zones | An attachment in one zone is a single point of failure |
| Customer VPC route tables | The RISE CIDR to the Transit Gateway on every SAP-facing subnet | A default route to a NAT gateway sends RISE traffic to the internet |
| Appliance or inspection VPC | If traffic passes a firewall VPC, enable appliance mode on that attachment | Keeps both directions of a flow on the same zone; without it return traffic can arrive at a different firewall and be dropped |

Proof: `check_tgw_inventory` (options, associations), `check_tgw_routes` (forward and return routes, blackholes), `check_vpc_routes`.

## 3. Choosing the model (restated for design)

| Model | Choose when | Needs from SAP | Customer owns |
|---|---|---|---|
| PrivateLink | The default for RISE. Specific services, least coupling, overlap tolerated | Endpoint service name; acceptance of the endpoint | Interface endpoints in two or more zones, endpoint security group, DNS, reverse endpoint service if RISE must call back |
| Transit Gateway | Many VPCs, on-premises users, hub and spoke, an existing hub | RAM share or attachment acceptance, return routes, port opening | Hub, attachments, both route tables on the customer side, VPN or Direct Connect |
| VPC peering | A simple one-to-one link with unique CIDRs | Request or acceptance, reverse routes, port opening | Route tables, security groups, DNS option on the peering |

The choice belongs to the customer and SAP together. If the customer already runs a hub, extend it. If the need is one service in one direction, use PrivateLink.

## 4. Cross-VPC and hybrid connectivity patterns

| Source | Path to RISE | Notes |
|---|---|---|
| SAP Native workload VPC (same Region) | VPC route table → Transit Gateway → RISE-facing attachment (or PrivateLink endpoint in the VPC) | Both are the shortest paths; check the return route |
| Workload VPC in another account | Same, with the VPC attachment created in that account and accepted by the hub | Cross-account attachments show `pendingAcceptance` until the hub accepts |
| Workload VPC in another Region | Transit Gateway peering between Regional hubs, cross-Region PrivateLink, or inter-Region VPC peering | Peering attachments need static routes on both hubs, and a new VPC CIDR must be added on both. Latency rises with distance: keep a baseline per pair of Regions. Proof: `check_tgw_peering` |
| Customer load balancer in front of RISE (Fiori, web services) | Internet-facing or internal Application Load Balancer with IP targets in the RISE range, over the Transit Gateway, peering or endpoint | The load balancer subnets must be allowed by SAP on the target and health check ports; health check on an SAP public path such as `/sap/public/ping`. Proof: `check_load_balancer` |
| On-premises site | VPN or Direct Connect → Transit Gateway → RISE-facing attachment | The on-premises router must advertise the site CIDR and accept the RISE CIDR |
| Between customer VPCs | Peering, or the Transit Gateway customer table | Keep non-production out of the table that reaches production RISE |
| RISE to customer (callbacks, output) | A customer-owned endpoint service behind a load balancer, with SAP creating the endpoint, or routing plus SAP egress rules | Only SAP can create their side |

## 5. Name resolution

- Create outbound Route 53 Resolver endpoints in at least two zones, a forwarding rule for the RISE zone to the resolver addresses SAP provides, and associate the rule with every VPC that needs it.
- For PrivateLink, use the endpoint's private DNS name or a private hosted zone that maps the RISE names to the endpoint addresses.
- For on-premises clients, forward the RISE zone from the corporate DNS to an inbound Resolver endpoint, or to SAP's resolvers over the link, as SAP specifies.
- If RISE must resolve a customer zone, an inbound endpoint is needed, and SAP configures its forwarder.
- Proof: `check_dns_config`, `probe_dns_resolve`. For deeper DNS faults use `aws-vpc-dns-investigation`.

## 6. Hybrid link design

- **VPN:** both tunnels established on the customer device, BGP preferred over static routes, one tunnel is not redundancy. For more bandwidth or resilience, add VPN connections to the Transit Gateway with BGP and equal-cost multipath. The customer device must accept the RISE CIDR and advertise the site CIDRs.
- **Software gateway on EC2:** if the customer gateway is an instance, it needs a static public address, source and destination check off, and a gateway subnet that accepts IKE (UDP 500, 4500) and ESP (IP protocol 50) in both directions. An account-wide VPC Block Public Access setting in block-ingress mode drops the AWS-initiated IKE and rekey traffic unless an exclusion covers the gateway subnet. Proof: `check_vpn_state`, `check_vpc_block_public_access`.
- **Direct Connect:** at least two connections in different locations, or one plus a VPN backup. Advertise the same prefixes on every virtual interface so failover works. For BGP route symmetry use `dx-vif-resilience`.
- **Direct Connect resilience:** a LAG protects against a port failure, not a location failure. For production, connections in two locations on different AWS devices, or one location plus a VPN backup. Prove failover with the Direct Connect failover test in a change window. Proof: `check_direct_connect`.
- **Autonomous system numbers:** the customer ASN must not collide with the Amazon side ASN of the Transit Gateway.

## 6a. Packet size, IPv6, placement and capacity

- **MTU:** know the smallest MTU on each path: 1446 inside a VPN tunnel, 1500 or 8500/9001 on Direct Connect, 8500 through a Transit Gateway, 9001 inside a VPC. Clamp the TCP MSS on the on-premises VPN device, keep the Direct Connect router MTU equal to the virtual interface MTU, and allow inbound ICMP "fragmentation needed" in network ACLs. Proof: `check_path_mtu_config`, `probe_path_mtu`.
- **IPv6:** decide with SAP whether RISE is reached over IPv4 only. If so, make sure dual-stack clients do not get an IPv6 answer for the RISE names, and give IPv6-only subnets DNS64 and NAT64. Proof: `check_ipv6`.
- **Zones:** place latency-sensitive customer hosts (interface servers, SAP Native workloads that call RISE) in a subnet whose zone ID has an attachment subnet or endpoint interface. Ask SAP for the zone ID of the RISE front door. Proof: `check_zone_placement`.
- **Capacity:** size VPN, Direct Connect and instances for the month-end and year-end peaks, alarm at 80% of the limit, and review the 60-day trend before each peak. A standard VPN tunnel carries up to 1.25 Gbps; ECMP over BGP spreads load across tunnels. Proof: `check_capacity_trend`, `capacity-forecast.md`.

## 7. Filtering

- Source security group: egress to the SAP ports. Endpoint security group: ingress from the source CIDRs on the SAP ports, egress as needed.
- RISE security groups are SAP's. The customer sends the source CIDRs and ports, and SAP applies them.
- Network ACLs: allow the ports out and ephemeral ports in. Remember they are stateless.
- Proof: `check_security_groups`, `check_network_acls`. For flow-log rejects, SG versus NACL attribution and packet-level work use `network-log-analyzer`.

## 8. Observability

- Flow logs on each source VPC and on the Transit Gateway, to CloudWatch Logs, with a format that includes the packet-loss fields for the Transit Gateway.
- CloudWatch alarms with a notification target on VPN `TunnelState`, Direct Connect `ConnectionState`, and Transit Gateway `PacketDropCountBlackhole` and `PacketDropCountNoRoute` for the RISE-facing attachment.
- A baseline of connect times per SAP port from each vantage point, recorded on a healthy day (`latency-attribution.md`).
- Proof: `check_flow_logs`, `check_alarms`.

## 9. Common design mistakes and what they look like

| Mistake | Symptom | Check |
|---|---|---|
| Overlapping CIDR with peering or Transit Gateway | SAP rejects the request, or traffic goes to the wrong network | `check_vpc_cidrs` |
| Static RISE route deleted, or attachment detached | Every port times out from every source; blackhole drops on the Transit Gateway metrics | `check_tgw_routes`, `check_tgw_metrics` |
| Default association and propagation left on | Non-production VPCs can reach RISE; unintended routes appear | `check_tgw_inventory` |
| No return route in the RISE-associated table | Forward traffic accepted, nothing returns | `check_tgw_routes`, `check_flow_log_query` |
| Source subnet default route to a NAT gateway | Timeouts only from that subnet | `check_vpc_routes` |
| Connect to the SAP host IP instead of the name | Timeouts everywhere with a healthy network | `triage-playbook.md` false alarms |
| Resolver rule not associated with the VPC | Name resolves to a public address or not at all | `check_dns_config`, `probe_dns_resolve` |
| One VPN tunnel configured, or one Direct Connect | Works until a maintenance event, then a total outage | `check_vpn_state`, `check_direct_connect` |
| VPN gateway subnet blocked by an account guardrail | Tunnel drops at rekey, flaps every few hours | `check_vpn_state`, `check_vpc_block_public_access`, `check_recent_changes` |
| Security group or ACL drift after a change | One port fails from one source | `check_recent_changes`, `check_security_groups` |
| Endpoint in one zone | Fails when that zone is impaired | `check_endpoint_or_peering` |
| No alarms or flow logs | Users report the outage first, no data to triage with | `check_alarms`, `check_flow_logs` |
| New VPC CIDR added on one hub only in a cross-Region design | The new VPC times out to RISE, older VPCs work | `check_tgw_peering` |
| No MSS clamping on the VPN device, or a jumbo virtual interface with a 1500 router | Logons work, large reports and uploads hang | `check_path_mtu_config`, `probe_path_mtu` |
| Dual-stack clients get an IPv6 answer for RISE | Slow first connects, then IPv4 fallback | `check_ipv6`, `probe_dns_resolve` |
| Load balancer subnets not sent to SAP for the RISE security group | Targets `Target.Timeout`, 504 for users | `check_load_balancer` |
| Direct Connect LAG in one location as the only link | Total outage when the location fails | `check_direct_connect` |
| VPN sized for normal days | Slow or failing transfers at month-end | `check_capacity_trend` |

## 10. Design review questions (ask the customer)

1. Which model is in use or planned, and who decided it with SAP?
2. What are the RISE CIDR and the customer and on-premises CIDRs, and does any pair overlap?
3. Which route tables decide who can reach RISE, and who owns them?
4. How many tunnels, connections and zones carry the traffic, and what happens when one fails?
5. How do names resolve from the cloud and from each site?
6. Where are flow logs and alarms, and who receives the alarms?
7. What does a healthy connect time to each SAP port look like from each vantage point?
8. Who raises changes with SAP, and what is the ticket route?
