# Scenario playbooks

Short procedures for the network scenarios customers raise most often on the path to RISE. Each names its trigger, the checks in order, how to decide and what the answer must contain. They use the checks in `check-aws-side.md` and `check-host-probes.md` and end in the decision table of `triage-playbook.md` or the verdict of `assessment.md`. Every one is read-only. When a scenario proposes a host probe, give the Systems Manager statement from `check-host-probes.md`.

## Contents
1. [Network health scorecard](#1-network-health-scorecard)
2. [504 from a load balancer in front of RISE](#2-504-from-a-load-balancer-in-front-of-rise)
3. [Latency from zone placement](#3-latency-from-zone-placement)
4. [Security group drift on one SAP port](#4-security-group-drift-on-one-sap-port)
5. [Capacity before a peak](#5-capacity-before-a-peak)
6. [Large transfers hang](#6-large-transfers-hang)
7. [HTTPS or Fiori slow, SAP GUI fine](#7-https-or-fiori-slow-sap-gui-fine)
8. [Slow first connect from dual-stack clients](#8-slow-first-connect-from-dual-stack-clients)
9. [New VPC in another Region cannot reach RISE](#9-new-vpc-in-another-region-cannot-reach-rise)
10. [Direct Connect resilience and failover](#10-direct-connect-resilience-and-failover)
11. [Stability check](#11-stability-check)
12. [Resiliency audit](#12-resiliency-audit)
13. [Baseline capture](#13-baseline-capture)

## 1. Network health scorecard

**Trigger:** "health check of our RISE network", "scorecard", a periodic review.

- [ ] Step 1: Load the map. Run the `scorecard` bundle (`run-protocol.md`) for each account and Region.
- [ ] Step 2: Score each area pass, warn or fail with its evidence:

| Area | Pass | Warn | Fail | Check |
|---|---|---|---|---|
| Connection point | `available` and associated, two zones | One zone | Not `available` | `check_tgw_inventory`, `check_endpoint_or_peering` |
| Routing | Forward and return routes `active`, no drops | Return route not visible (SAP half) | Missing or `blackhole`, drops above 0 | `check_tgw_routes`, `check_vpc_routes`, `check_tgw_metrics` |
| Filtering | Only `ACCEPT` on the SAP ports in 24 hours | `REJECT` on ports not in the map | `REJECT` on a SAP port in the map | `check_flow_log_summary`, `check_security_groups`, `check_network_acls` |
| Name resolution | Rule associated, resolvers in two zones | One zone | No rule or not associated | `check_dns_config` |
| Hybrid link | Both tunnels or two connections up, no flap in 7 days | Flapped in 7 days | One tunnel or one location only | `check_vpn_state`, `check_direct_connect` |
| Latency | Probe medians within the baseline | No baseline recorded | Above the baseline by the thresholds in `latency-attribution.md` | `probe_tcp_connect` (optional) |
| Capacity | Under 50% | 50% to 80% | At or above 80% | `check_capacity_trend` |
| Observability | Flow logs on VPCs and the Transit Gateway, alarms with actions | Alarms without actions | No flow logs or no alarms | `check_flow_logs`, `check_alarms` |

- [ ] Step 3: Score = passes divided by areas that were read. List the areas not read; they do not count as passes.
- [ ] Step 4: Answer with the score, the table, the worst finding first, the SAP-only open items (`assessment.md` section 4), and "traffic not tested" if no probe ran, with the reason.

## 2. 504 from a load balancer in front of RISE

**Trigger:** users get HTTP 504 Gateway Timeout from a customer Application Load Balancer that fronts RISE (Fiori, web services).

- [ ] Step 1: `check_load_balancer`: target health and reason, health check port and path, idle timeout, 504 count, connection errors, response time.
- [ ] Step 2: `check_security_groups` on the load balancer security group: egress to the RISE CIDR on the target and health check ports.
- [ ] Step 3: `check_vpc_routes` for the load balancer subnets, and `check_tgw_routes` or `check_endpoint_or_peering`.
- [ ] Step 4: Decide with the `check_load_balancer` table. `Target.Timeout` with a clean customer path is `SAP_Side` by elimination: the SAP request lists the load balancer subnet CIDRs and the health check port. Healthy targets with response time near the idle timeout is `Application_Layer` (ICM or ABAP processing time).
- [ ] Step 5: Optional, with approval: `probe_tls_handshake` from a host in a load balancer subnet to the RISE name on the target port, to separate connect, TLS and server time.

## 3. Latency from zone placement

**Trigger:** an interface server, SAP Native workload or other customer host that calls RISE is slower than in another environment; "is it cross-AZ?".

- [ ] Step 1: `check_zone_placement` for the source host, its subnet, the endpoint network interfaces or the attachment subnets. Compare zone IDs.
- [ ] Step 2: With approval, `probe_tcp_connect` from the slow host and from a host in the zone ID of the endpoint or attachment, same port, same samples.
- [ ] Step 3: With approval, `probe_host_network` on the slow host: C-state settings and ENA allowance counters.
- [ ] Step 4: Decide. A difference between the two hosts that matches a cross-zone hop is `Customer_Side`, owner zone customer cloud. Equal times on both hosts clear the customer placement.
- [ ] Step 5: Application-to-HANA latency inside RISE is SAP's to measure. Put the request in the SAP pack: `niping` per SAP Note 500235, compared with SAP Note 1100926, and the zone IDs of the RISE application servers and HANA.

## 4. Security group drift on one SAP port

**Trigger:** one SAP port (for example RFC 33`<NN>`) stopped working while others work; "did someone change a security group?".

- [ ] Step 1: `check_flow_log_query` or `check_flow_log_summary` for the failing port: when did `REJECT` start, and at which interface.
- [ ] Step 2: `check_security_groups` for the source and endpoint groups: does a rule cover the port now?
- [ ] Step 3: `check_sg_change_history` for those groups, from 24 hours before the first `REJECT`.
- [ ] Step 4: Decide with the `check_sg_change_history` table. A revoke that removed the port just before the first `REJECT` is confirmed `Customer_Side`.
- [ ] Step 5: Answer with the event (time, event name, user, group, rule removed), the first `REJECT`, and the change in words for the security group owner: which group, which port, which source CIDR. Do not write the command.

## 5. Capacity before a peak

**Trigger:** "do we have enough bandwidth for the year-end close", a migration wave, a new interface.

- [ ] Step 1: Run the `capacity` bundle.
- [ ] Step 2: Follow `capacity-forecast.md`.
- [ ] Step 3: Answer with the link that limits first, the days to 80%, and the failover check.

## 6. Large transfers hang

**Trigger:** logons and small screens work; large reports, file uploads, IDoc batches or print output hang or time out, often from one site.

- [ ] Step 1: Run the `packet-size` bundle and fill the segment table of `check_path_mtu_config` for the failing path.
- [ ] Step 2: With approval, `probe_path_mtu` and `probe_host_network` on the source host. For a site, a person runs `probe_path_mtu` on a Linux host there.
- [ ] Step 3: With approval, `probe_tls_handshake` on an HTTPS port: a stall after the TCP connect points at packet size.
- [ ] Step 4: Decide. The smallest MTU on the path with no MSS clamping or blocked ICMP is a `Customer_Side` likely cause, owner the device or network ACL owner. If the probe is inconclusive (no ICMP answer), say so and give `network-log-analyzer` the window for packet-level proof.

## 7. HTTPS or Fiori slow, SAP GUI fine

**Trigger:** Fiori, the SAP web GUI or HTTPS services are slow or fail, while SAP GUI on 32`<NN>` is fine.

- [ ] Step 1: With approval, `probe_tcp_connect` to the HTTPS port and to 32`<NN>`, and `probe_tls_handshake` to the HTTPS port.
- [ ] Step 2: Split the time with `latency-attribution.md` section 8: connect, TLS, server.
- [ ] Step 3: Decide. TLS time high with a TLS inspection device on the customer path: `Customer_Side`. No device: a SAP request with the TLS times. Server time high: `Application_Layer`.

## 8. Slow first connect from dual-stack clients

**Trigger:** clients in a new or dual-stack VPC take seconds to connect the first time; IPv4-only hosts are fine.

- [ ] Step 1: `check_ipv6` for the source VPC, subnets, attachment and routes.
- [ ] Step 2: With approval, `probe_dns_resolve` from the slow host: does the RISE name return an IPv6 address?
- [ ] Step 3: Decide with the `check_ipv6` table. An IPv6 answer for a RISE name that has no IPv6 path is the likely cause. Owner: whoever owns that DNS record (customer resolver configuration or SAP's zone).
- [ ] Step 4: Say that the Networking specialist does not cover IPv6 during preview.

## 9. New VPC in another Region cannot reach RISE

**Trigger:** a VPC in a second Region times out to RISE; VPCs in the RISE Region work.

- [ ] Step 1: `check_vpc_routes` in the new VPC's Region, then `check_tgw_routes` on the local hub.
- [ ] Step 2: `check_tgw_peering` in both Regions: peering state and static routes on each hub.
- [ ] Step 3: `check_tgw_routes` on the table associated with the RISE-facing attachment: does it hold the new VPC CIDR toward the peering?
- [ ] Step 4: Decide. A new CIDR missing on the peer hub or in the RISE-associated table is `Customer_Side` if the customer owns that table, otherwise a SAP request with the CIDR.
- [ ] Step 5: Pass the Region on every call, and compare connect times only with a baseline from the same pair of Regions.

## 10. Direct Connect resilience and failover

**Trigger:** "is our Direct Connect to RISE resilient", a design review, a planned failover test, a link that went down.

- [ ] Step 1: `check_direct_connect`: connections, LAGs, locations, AWS devices, BGP per virtual interface, MTU, allowed prefixes, failover test history.
- [ ] Step 2: `check_vpn_state` if a VPN is the backup, and `check_capacity_trend` for both paths.
- [ ] Step 3: Decide resilience: two locations on different devices (pass), one location with two devices (warn), one location or one device (HIGH), and whether the backup carries the peak.
- [ ] Step 4: For a failover test, describe the test for the owner's change window (which virtual interface, which BGP sessions, the expected outcome, what to watch). The agent never starts it.
- [ ] Step 5: Hand BGP prefix symmetry to `dx-vif-resilience` if it is installed.

## 11. Stability check

**Trigger:** "is the VPN stable", intermittent drops, a link that flaps, "what happened overnight".

- [ ] Step 1: Window: the period the user names, from 1 minute to 7 days; 24 hours if none.
- [ ] Step 2: `check_vpn_state` for the current tunnel and BGP state and the last change time of each tunnel.
- [ ] Step 3: `check_vpn_tunnel_logs` for every tunnel state transition and IKE or BGP event in the window, in UTC order.
- [ ] Step 4: Incident start: the time the user gives, or the earliest tunnel-down or BGP-down transition in the window.
- [ ] Step 5: `check_recent_changes` in every account in the map, from 60 minutes before the incident start to the incident start. For each event: name, account, principal, UTC time. If an account has none, say "no configuration change found in that window" for that account.
- [ ] Step 6: Ask the device owner for the tunnel and BGP state as the customer gateway device sees it, and mark any difference from the AWS view. The agent does not read the device.
- [ ] Step 7: Answer with a timeline, the likely cause with its label, and the sources that could not be read with the reason.

## 12. Resiliency audit

**Trigger:** "single points of failure", "are we resilient", a pre-go-live or annual review.

- [ ] Step 1: Return pass, fail or not applicable for each item, with the resource ids and observed values:

| Item | Pass when | Check |
|---|---|---|
| VPN tunnel redundancy | Every VPN connection has two tunnels and both are `UP` | `check_vpn_state` |
| Dynamic routing | Every VPN connection uses BGP (`StaticOnly` false) | `check_vpn_state` |
| Multi-AZ attachments | Every Transit Gateway VPC attachment, endpoint and resolver endpoint has subnets in two or more Availability Zones | `check_ipv6` (attachment subnets), `check_endpoint_or_peering`, `check_dns_config` |
| Blackhole routes | Zero `blackhole` routes in the Transit Gateway route tables and the customer VPC route tables | `check_tgw_routes`, `check_vpc_routes` |
| Overlapping CIDRs | No two attached networks overlap, and none overlaps the RISE CIDR (peering, Transit Gateway) | `check_vpc_cidrs` |
| Direct Connect redundancy | Two locations on different devices, or a VPN backup that carries the peak | `check_direct_connect`, `check_capacity_trend` |
| Appliance mode | On every attachment of an inspection VPC in the path | `check_ipv6` (`Appliance`) |
| Monitoring | Alarms with actions on tunnel or connection state and on Transit Gateway drops | `check_alarms` |
| SAP-side high availability | Not visible from the customer side | Question for SAP |

- [ ] Step 2: Mark an item not applicable when the resource is not in the map (for example no Direct Connect), and say why.
- [ ] Step 3: For each fail, give the impact (affected resources and what is lost: connectivity or redundancy) and at least one fix in words, naming the resource.

## 13. Baseline capture

**Trigger:** "record a baseline", after go-live, after a network change that was verified healthy.

- [ ] Step 1: Confirm the path is healthy now: the `first-pass` bundle shows no finding.
- [ ] Step 2: With approval, run every probe in `latency-attribution.md` section 1 with 5 samples, plus `probe_tls_handshake` on the HTTPS ports with 3 samples.
- [ ] Step 3: Record per probe, source and port: the median TCP and TLS times, the UTC date, and the Regions of source and target.
- [ ] Step 4: Note a local probe that was invalid on this healthy run (for example the gateway probe at 1000 ms or more); it is then dropped for this map, as `latency-attribution.md` section 4 describes.
- [ ] Step 5: Save the values in the connection map under Baselines, show what changed, and say that later latency verdicts use them.
