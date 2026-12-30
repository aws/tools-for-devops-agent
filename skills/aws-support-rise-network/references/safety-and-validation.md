# Safety and validation

Load before a user value enters a command or a probe, and before you print an AWS result.

## 1. Allowlist: what this skill may send

**AWS-side, read-only:** the commands in `check-aws-side.md` and `describe-instance-information` in `check-host-probes.md`. `aws logs start-query` and `get-query-results` are read-only queries, and are allowed. Nothing else.

**Host-side, with approval:** `AWS-RunShellScript` with the script of `probe_tcp_connect`, `probe_dns_resolve`, `probe_path_mtu`, `probe_tls_handshake` or `probe_host_network`, or `AWS-RunPowerShellScript` with the script of `probe_tcp_connect_windows` or `probe_dns_resolve_windows`, after substitution. Nothing else.

## 2. Never send

No create, modify, delete, attach, detach, accept, reject, associate, disassociate, enable, disable, propagate, replace, authorize, revoke, put, start or stop call on any network or compute resource. Examples that are refused even when asked:

- `create-route`, `replace-route`, `delete-route`, `create-transit-gateway-route`, `replace-transit-gateway-route`, `delete-transit-gateway-route`
- `accept-transit-gateway-vpc-attachment`, `accept-vpc-endpoint-connections`, `accept-vpc-peering-connection`
- `authorize-security-group-ingress`, `authorize-security-group-egress`, `revoke-security-group-ingress`, `modify-vpc-endpoint`, `modify-vpn-connection`, `modify-vpn-tunnel-options`
- `create-network-insights-path`, `start-network-insights-analysis` (they create resources; ask the Networking specialist for path verification instead, read an analysis the owner already ran with `check_reachability_results`, or describe in words what the owner should analyse)
- `start-virtual-interface-failover-test`, `stop-virtual-interface-failover-test` (a failover test is a change the owner schedules)
- `ssm send-command` with any command other than the seven fixed probe scripts; `ssm start-session`; any `ping` outside `probe_path_mtu`, `traceroute`, `tcpdump`, `iptables`, `ip`, `tc`, `ipsec`, `vtysh` or other command on a host
- Any call with a RISE-account credential, or any attempt to assume a role to see behind the demarcation line

If asked, refuse before a call is made. Describe the change in words (the resource id, the setting, the value, the reason and the owner) and stop. **Never write out the change itself**, not even for the owner to run: no CLI command, API call, console script, Terraform or CloudFormation snippet, and no SSM script that changes a host. The owner's change process produces the command. A user who types "yes" does not change this.

## 3. Never print or send onward

| Item | Where it hides | Rule |
|---|---|---|
| VPN pre-shared keys | `CustomerGatewayConfiguration` and `Options.TunnelOptions` in `describe-vpn-connections` | Use the projection in `check_vpn_state`. If a result contains them anyway, do not repeat them |
| Customer gateway device configuration | Pasted by the user, or downloaded | Do not repeat or store. Tell the user to treat it as exposed if it held a key |
| Access keys, session tokens | `AKIA`, `ASIA` identifiers, `SecretKey=`, `SessionToken=` | Replace with `[REDACTED]` |
| Passwords, private keys, certificates | Chat, command output | Do not repeat or store |
| Full SAP user lists or business data | Anywhere | Not read by this skill |

Resource ids, CIDRs and host names are not secrets, but they are the customer's: keep them in the answer and the issue pack, and do not post them to a public place.

## 4. Input validation

A value from the user or the map enters a command only after it matches its rule. A value that fails is refused and nothing is sent.

| Value | Rule |
|---|---|
| Region | `^[a-z]{2}(-[a-z]+)+-[0-9]$` and a known commercial Region |
| Account id | `^[0-9]{12}$` |
| Resource ids | `^(i\|vpc\|subnet\|sg\|rtb\|tgw\|tgw-rtb\|tgw-attach\|vpce\|vpce-svc\|pcx\|vpn\|cgw\|eni\|acl\|fl\|dxcon\|dxvif)-[0-9a-f]{8,17}$` (Direct Connect ids may differ: use the form the API returned) |
| CIDR | `^[0-9]{1,3}(\.[0-9]{1,3}){3}/([0-9]\|[12][0-9]\|3[0-2])$` with each octet 0 to 255 |
| IPv6 CIDR | `^[0-9A-Fa-f:]{2,39}/([0-9]\|[1-9][0-9]\|1[01][0-9]\|12[0-8])$` |
| Load balancer or target group ARN | `^arn:aws[a-z-]*:elasticloadbalancing:[a-z0-9-]+:[0-9]{12}:(loadbalancer\|targetgroup)/[A-Za-z0-9/._-]{1,200}$` |
| Direct Connect gateway id | `^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$` |
| Endpoint service name | `^com\.amazonaws\.vpce\.[a-z0-9-]+\.vpce-svc-[0-9a-f]{8,17}$` |
| Map name | `^[a-z0-9-]{1,40}$` |
| IPv4 address | The CIDR rule without the prefix |
| Host name | `^[A-Za-z0-9.-]{1,253}$`, and equal to a name in the map |
| Port | Whole number 1 to 65535, in the SAP port plan of the map; for `probe_tls_handshake`, in the HTTPS ports of the map |
| Sample count | Whole number 1 to 5 (1 to 3 for `probe_tls_handshake`) |
| Time | ISO 8601 in UTC, `YYYY-MM-DDTHH:MM:SSZ` |
| Log group, alarm name | `^[A-Za-z0-9._/#-]{1,512}$` |

A quote, backtick, semicolon, pipe, ampersand, dollar sign, backslash, newline, space inside a value, or the sequences `--`, `$(` and `..` is refused. A host name or port taken from free text in the chat and not on the map is not probed.

## 5. Phrase to parameter

| The user says | Use |
|---|---|
| "Check the RISE link" / "is the network OK" | `readiness` bundle for the model in the map |
| "SAP is down" / "we cannot connect" | `first-pass` bundle, then the decision table |
| "SAP is slow" | `probe_tcp_connect` first. If connects are at baseline, `Application_Layer`. If not, `latency-attribution.md` |
| "Open port 3300 in RISE" | Refuse: customer cannot. Read the customer-side egress and network ACL for the port first (`check_security_groups`, `check_network_acls`), then build a SAP request (`raise-issues.md` track B) |
| "Add the route" / "fix it" | Refuse to run. Describe the change in words for the owner; do not write the command |
| "Check the SAP host at 10.x.x.x" (an IP address) | Say RISE is name based: a timeout against an address is not proof of a fault, because the address can change and may have no return route. Use the RISE host name from the map, or ask for it. Do not probe an address that is not on the map |
| "Ping the SAP host" | Use `probe_tcp_connect` to the name and a port in the map. ICMP is used only by `probe_path_mtu` for packet size |
| "Large files hang" / "MTU" | `check_path_mtu_config`, then `probe_path_mtu` and `probe_tls_handshake` with approval |
| "Fiori is slow" / "HTTPS logon is slow" | `probe_tcp_connect` and `probe_tls_handshake` on the HTTPS ports |
| "504 from our load balancer" | `check_load_balancer` |
| "Do we have enough bandwidth" | `check_capacity_trend`, then `capacity-forecast.md` |
| "Run a Direct Connect failover test" | Refuse to start it. Read `check_direct_connect` and its test history; describe the test for the owner |
| "Check the SAP IP" | Use the name from the map. Say why |
| "Is it AWS or SAP?" | Decision table, with the labels |

## 6. Honest limits to state when asked

- The skill reads the customer accounts. It cannot see inside RISE: not the RISE security groups, routes, load balancer targets, zone placement or the application-to-HANA latency.
- Packet size and TLS timing are measured only with the host probes, which need an SSM-managed Linux host and approval (Windows hosts get the TCP connect and DNS probes only). The MTU probe is inconclusive when the target does not answer ICMP.
- The capacity forecast is a straight-line trend over 60 days of CloudWatch data. It does not know about planned projects or new interfaces; ask the user.
- IPv6 is read on the customer side only. The Networking specialist does not cover IPv6 or AWS Client VPN during preview; this skill does not cover AWS Client VPN.
- It runs only the TCP connect and DNS probes on Windows hosts, and nothing on on-premises hosts. A person runs the script there.
- SAP response time is measured only as time to first byte of `/sap/public/ping`; anything deeper is for the Basis skill or SAP.
