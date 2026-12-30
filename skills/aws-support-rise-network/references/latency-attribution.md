# Latency attribution: where is the added connect time

Use when the path is up (tunnels `UP`, routes present, connects succeed) and users report slowness, or when a TCP connect time is high. It attributes the added connect time to one segment of the path, then to an owner. It does not replace the decision table: a path that is down, or connects that fail or time out, stay with `triage-playbook.md`.

The method measures TCP connect time from several vantage points, subtracts a baseline, and uses elimination: a segment with no added time is cleared, and the segment that holds the added time is the cause. TCP timing names a segment, not a component.

## 1. What you need

| Need | Detail |
|---|---|
| Probes | `probe_tcp_connect` (Linux) or `probe_tcp_connect_windows` from SSM-managed hosts (approval each). Five probes cover the path, below; targets for the local probes are in section 9. Fewer probes give a coarser answer |
| Baseline | Median connect time per probe and port on a healthy day, from the map or from the user. Without a baseline the only test is the 50 ms floor and the report says so |
| Names | The RISE host name from the map, never its IP |

### The probes

| Probe | From | To | Port | Covers |
|---|---|---|---|---|
| `site_local` | A host at the site (or in the on-premises-facing VPC) | A local reference address in its own subnet, from the map | One local TCP port that is open (for example 443 on a local endpoint) | The host and its LAN. Never crosses the gateway |
| `site_gateway` | The same host | The customer gateway or router LAN address | A TCP port the device listens on (for example 179) | The device and its LAN interface. A refused connect is a valid sample |
| `site_rise` | The same host | The RISE name | The SAP ports | Site LAN, gateway, VPN or Direct Connect, Transit Gateway, RISE connection point, RISE front door |
| `cloud_local` | A host in the customer cloud VPC | A local reference address in its own subnet | One open local port | The cloud host and its VPC |
| `cloud_rise` | The same cloud host | The RISE name | The SAP ports | Cloud VPC, Transit Gateway or endpoint, RISE connection point, RISE front door |

The agent can run a probe only on an SSM-managed host. For a site host that is not SSM-managed, give the operator the script and ask for the numbers. Never take a probe target from free text. The probe bounds are in `check-host-probes.md`. Each time you propose these probes, give the Systems Manager statement from that chapter.

## 2. Numbers

- **Sample count:** 5 for local probes and a baseline, 3 per port for the RISE probes during a fault (each failed attempt waits 5 seconds). Hard cap 5 in this skill.
- **Per-port median:** `sorted(samples)[n // 2]`.
- **Probe value `m(p)`:** the lower median of the per-port medians, `sorted(v)[(n - 1) // 2]`.
- Ignore missing, NaN and negative samples.

## 3. Thresholds (defaults)

| Value | Meaning |
|---|---|
| 50 ms | A segment is elevated only if its added time (measured minus baseline) is at least 50 ms |
| 1.2 | With a baseline above 0, measured must also exceed 1.2 times the baseline |
| 5000 ms | A sample at or above this is a timeout and makes a probe invalid |
| 1000 ms | Validity limit for the `site_gateway` probe only: every sample under 1000 ms |

These are defaults, not AWS or SAP rules, and they have not been calibrated on the customer's network. Use the customer's limits if given. Prefer a recorded baseline from the same source, port and pair of Regions: without one, say that the verdict rests on the 50 ms floor only and is less certain.

## 4. Segments

Let `A` and `B` be clipped to 0 before `T` is taken. Without the clip, a fault local to a host turns into a false winner elsewhere.

```
A = max(0, m(site_rise)  - m(site_gateway))
B = max(0, m(cloud_rise) - m(cloud_local))
T = min(A, B)

site_host_lan    = m(site_local)
site_gateway_lan = max(0, m(site_gateway) - m(site_local))
site_wan         = A - T
cloud_host_vpc   = m(cloud_local)
cloud_attachment = B - T
shared_tail      = T
```

Apply the same formulas to the baseline medians. A derived baseline is "not recorded" if any probe baseline it uses is missing.

| Segment | What it covers | Owner zone |
|---|---|---|
| `site_host_lan` | Site host and LAN | On-premises |
| `site_gateway_lan` | LAN to the gateway device | On-premises |
| `site_wan` | Gateway egress, VPN or Direct Connect, the hop to the Transit Gateway attachment | On-premises and cloud hub (timing cannot split them) |
| `cloud_host_vpc` | Cloud host and VPC | Customer cloud |
| `cloud_attachment` | The VPC to Transit Gateway attachment hop | Customer cloud |
| `shared_tail` | Transit Gateway to the RISE connection point, the RISE VPC and front door | Shared, behind the line |

If the gateway probe is unusable (it was invalid on a healthy baseline), drop it and use `A = max(0, m(site_rise) - m(site_local))`, omit `site_gateway_lan`, and describe `site_wan` as "LAN to gateway, gateway egress, VPN, attachment hop". Never drop the gateway probe during an incident: an invalid gateway probe at incident time is `Indeterminate`.

## 5. Rules, in order (the first that returns ends it)

1. **Sanitise** the samples. A port with no valid sample is "no sample".
2. **Missing probes:** if a needed probe is absent, return `Indeterminate` and name the probes still to run.
3. **Validity:** a probe is invalid if any port has no successful connect, or any sample or the maximum is 5000 ms or more. For `site_gateway`, invalid if any sample is 1000 ms or more. An invalid probe means "intermittent or no connectivity on that probe, not a latency fault": return to the decision table. This catches `4, 4, 5000`, where the median looks fine.
4. **Elevation:** per port and per segment, apply the 50 ms floor and the 1.2 ratio. Without a baseline, elevated means at least 50 ms.
5. **Port-specific first.** For each RISE probe let `E` be the elevated ports. If some but not all ports are elevated on both RISE probes with the same `E`, the cause is port-specific behind the line: `SAP_Side` by elimination, segment `shared_tail`, evidence pack recommended. If exactly one probe is partial, or both are partial with different `E`: `Indeterminate`, repeat both and compare.
6. **Segment arithmetic:** compute the segments and apply rule 4 to each.
7. **Winner:** the elevated segment with the largest added time. List other elevated segments. If none is elevated: `Indeterminate`, "no anomaly against baseline". If connects are at baseline and the slowness is after connect, it is `Application_Layer`.
   - Winner `site_host_lan`, `site_gateway_lan`, `site_wan`, `cloud_host_vpc`, `cloud_attachment`: `Customer_Side` with that segment's owner zone.
   - Winner `shared_tail` and the customer side is clean (the control-plane conditions below): `SAP_Side` by elimination.
   - Winner `shared_tail` and a customer condition is violated: `Customer_Side`, cloud hub configuration, with the violated condition named.
   - Winner `shared_tail` and the conditions were not evaluated: `Indeterminate`, name them.
8. **Share:** `share_i = max(0, added_i) / sum of max(0, added_j)`, 0 for all if the sum is 0.

### Customer side clean (conditions)

All five must be read and satisfied; any violated gives `Customer_Side`; any unreadable gives `Indeterminate`:
1. Both VPN tunnels `UP` with accepted routes now, and `TunnelState` minimum at 1 over the window (`check_vpn_state`).
2. The customer table holds the RISE CIDR and the customer and site CIDRs, all `active` (`check_tgw_routes`).
3. All attachments `available`, the RISE-facing one associated, and return routes present (`check_tgw_inventory`, `check_tgw_routes`).
4. No drops on the RISE-facing attachment over the window (`check_tgw_metrics`). No data points count as 0 and the report says so.
5. Site and VPC route tables point the RISE CIDR at the intended next hop (`check_vpc_routes`).

The window runs from the incident start to now (last 15 minutes if unknown). Starting at the incident start keeps an older fault's drops from changing the verdict.

## 6. Worked example (reference vectors)

Baselines in ms: `site_local` 2, `site_gateway` 2, `site_rise` 4 on every port, `cloud_local` 1, `cloud_rise` 3 on every port. Incident samples:

| Probe | Samples | `m(p)` |
|---|---|---|
| `site_local` | 2, 2, 2, 2, 2 | 2 |
| `site_gateway` | 2, 2, 2, 2, 2 | 2 |
| `site_rise` | 3004, 3004, 3005 per port | 3004 |
| `cloud_local` | 1, 1, 1, 1, 1 | 1 |
| `cloud_rise` | 3, 3, 3 per port | 3 |

`A = 3004 - 2 = 3002`, `B = 3 - 1 = 2`, `T = 2`. Segments: `site_wan = 3000`, `shared_tail = 2`, `cloud_attachment = 0`, others unchanged. Baseline `site_wan` is 0, so its added time is 3000 ms, 100% of the share. Winner `site_wan`: `Customer_Side`, owner zone on-premises and cloud hub. With the customer side clean, `shared_tail` is not elevated, so SAP is cleared by elimination for this source range.

Next step for `site_wan`: ask the on-premises owner to check the gateway egress queueing and CPU, the tunnel state and the VPN device; read the gateway instance's CPU metrics if it is an EC2 instance; if the gateway and the hub configuration are clean, open an AWS Support case with the VPN id, the tunnel outside IPs and the measurements.

## 7. Limits

- TCP timing cannot separate the Transit Gateway, the RISE connection point and the RISE VPC. They sit in `shared_tail` and are told apart only by control-plane evidence.
- Elimination covers only the paths probed. A delay applied inside RISE only to one source range raises only that site's RISE probe and looks like `site_wan`. A confirming check by the gateway owner separates them.
- A TCP connect says nothing about TLS, authentication or SAP response time. For HTTPS ports, `probe_tls_handshake` splits the time after connect into TLS handshake and server time.
- A source in another Region adds the distance between the Regions to every probe. Compare only with a baseline from the same pair of Regions.
- A source in another Availability Zone from its attachment subnet or endpoint network interface adds a cross-zone hop. `check_zone_placement` shows it; compare zone IDs.

## 8. Beyond the TCP connect

| Measured | Where the time is | Next |
|---|---|---|
| TCP connect at baseline, `tls_s - tcp_s` high | TLS handshake: a TLS inspection device on the customer path, or the SAP TLS endpoint | Ask the customer network team about TLS devices; otherwise a SAP request with the numbers |
| TCP and TLS at baseline, `ttfb_s - tls_s` high | SAP processing | `Application_Layer`: Basis skill or SAP |
| TCP connect works, TLS stalls (`rc=28`, `tls_s` 0) | Often an MTU black hole | `check_path_mtu_config`, `probe_path_mtu` |
| Connect time high on one source only, same Region | That source's segment | Segment arithmetic above |
| RISE application to HANA slow | Inside RISE | SAP measures it (`niping`, SAP Note 500235) and compares with SAP Note 1100926 |
- Flow logs are one-minute or ten-minute buckets and cannot measure latency.
- The first sample on many probes is a 70 to 200 ms warm-up. The median handles it.

## 9. Choosing the local reference targets

The local probes must never cross the gateway, and their target must answer on a fixed port in the host's own subnet:
- `site_local` and `cloud_local`: the private address of the **Systems Manager** interface endpoint network interface in the host's subnet, port 443. Find it with `describe-instances` (the host's subnet), `describe-vpc-endpoints` (the `Interface` endpoint whose service name is exactly `com.amazonaws.<REGION>.ssm`, not `ssmmessages` or `ec2messages`), then the endpoint network interface in that subnet and its address from `describe-network-interfaces`. If several remain, take the lowest address. If none is in the subnet, skip the probe and report it as "not available". On premises, use an address the site owner names in the map.
- `site_gateway`: the LAN address of the customer gateway device, port 179 (BGP). A refused connect is a valid sample: it still measures the round trip to the device.
- Probe the RISE name from the map, never an address taken from the user's message.

## 10. Suspected components and confirming checks

TCP timing names a segment, not a component. Report the components as **suspected**, in this order, until a confirming check names one.

| Winning segment | Suspected components, in order | Confirming check |
|---|---|---|
| `site_host_lan` | The site host, its local firewall, the site LAN | Site owner |
| `site_gateway_lan` | The gateway device's CPU and LAN interface | `check_gateway_instance` if it runs on EC2; otherwise the device owner |
| `site_wan` | On premises: gateway egress queueing, the IPsec tunnels, the BGP process, gateway CPU and packet rate, site route tables. Customer cloud: the VPN connection, the customer gateway object, the Transit Gateway VPN attachment and its route for the site CIDR. AWS: the VPN tunnel endpoints | `check_gateway_instance`, `check_vpn_state`, `check_vpn_tunnel_logs`; the device owner's own read-only queue and tunnel status commands; then an AWS Support case with the VPN id and the tunnel outside IPs |
| `cloud_host_vpc` | The cloud host, its security group, its subnet | `check_source_context`, `probe_host_network` |
| `cloud_attachment` | The VPC attachment, the VPC route tables toward the Transit Gateway, the attachment's association | `check_tgw_inventory`, `check_vpc_routes`, `check_zone_placement` |
| `shared_tail`, customer side not clean | One entry per violated condition: tunnels and BGP, the customer table routes, attachment states and return routes, drops on the RISE-facing attachment, site route tables | The check named in the condition |
| `shared_tail`, customer side clean | Nothing to inspect from the customer side | SAP: the evidence pack lists the RISE security groups, ACLs, route tables, front door and SAP hosts |

## 11. After the connect: HTTPS and the application layer

When every TCP connect median is within the baseline plus 20%, and the HTTPS time to first byte from `probe_tls_handshake` exceeds its baseline by more than 20%, the delay is in the SAP application layer, not the network. Without a recorded baseline for a host or a measure, report the values, say that no baseline comparison could be made, and give no within-baseline or exceeds-baseline statement. If every TCP sample from a host fails or times out, report that host as unable to connect and do not compare its HTTPS times.

## 12. More reference vectors

Same baselines as section 6. Each probe's samples apply to every port of that probe.

| Vector | Samples that changed | Winning segment | Added time | Verdict |
|---|---|---|---|---|
| Gateway device slow | `site_gateway` 300 on every sample; `site_rise` 4 | `site_gateway_lan` (measured 298, baseline 0) | 298 ms | `Customer_Side`, on premises |
| Cloud host slow | `cloud_local` 300 on every sample; `cloud_rise` 3 | `cloud_host_vpc` (measured 300, baseline 1) | 299 ms | `Customer_Side`, customer cloud |

In the gateway vector `cloud_attachment` shows 2 ms and `shared_tail` 0 ms (added time -2 ms): both under the 50 ms floor and not elevated. Use these vectors to check your arithmetic before you report a winner.
