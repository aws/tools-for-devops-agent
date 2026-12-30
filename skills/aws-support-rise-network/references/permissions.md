# Permissions required

Everything the skill needs, in one place. The customer grants all of it. The skill grants nothing and changes nothing. If a call is denied, the agent names the missing action once, marks the check "not checked" and carries on.

## 1. Agent Space role (read-only, no approval)

The role of each customer account that owns a network resource: the network hub, the workload VPCs, the account with the VPN or Direct Connect. The default Ops Agent access policy already covers most of these. The JSON policy is in the README.

| Actions | Used by |
|---|---|
| `ec2:DescribeVpcs`, `ec2:DescribeVpcAttribute`, `ec2:DescribeSubnets`, `ec2:DescribeRouteTables`, `ec2:DescribeInstances`, `ec2:DescribeInstanceTypes`, `ec2:DescribeNetworkInterfaces` | `check_vpc_cidrs`, `check_source_context`, `check_vpc_routes`, `check_ipv6`, `check_zone_placement` |
| `ec2:DescribeSecurityGroups`, `ec2:DescribeNetworkAcls` | `check_security_groups`, `check_network_acls`, `check_path_mtu_config` |
| `ec2:DescribeVpcEndpoints`, `ec2:DescribeVpcPeeringConnections` | `check_endpoint_or_peering`, `check_tgw_peering`, `check_zone_placement` |
| `ec2:DescribeTransitGateways`, `ec2:DescribeTransitGatewayAttachments`, `ec2:DescribeTransitGatewayVpcAttachments`, `ec2:DescribeTransitGatewayPeeringAttachments`, `ec2:SearchTransitGatewayRoutes`, `ec2:GetTransitGatewayRouteTableAssociations`, `ec2:GetTransitGatewayRouteTablePropagations` | `check_tgw_inventory`, `check_tgw_routes`, `check_tgw_peering`, `check_ipv6` |
| `ec2:DescribeVpnConnections` | `check_vpn_state`. It returns the VPN configuration, which includes pre-shared keys; the skill projects only the fields it needs. Leave it out if the agent must not be able to read them: the VPN checks then report "not checked" |
| `ec2:DescribeVpcBlockPublicAccessOptions`, `ec2:DescribeVpcBlockPublicAccessExclusions` | `check_vpc_block_public_access` |
| `ec2:DescribeFlowLogs`, `logs:StartQuery`, `logs:GetQueryResults`, `logs:DescribeLogGroups` | `check_flow_logs`, `check_flow_log_query`, `check_tgw_flow_log_query`, `check_flow_log_summary`, `check_vpn_tunnel_logs`. Scope `logs:*` to the VPC, Transit Gateway and VPN tunnel log groups |
| `ec2:DescribeNetworkInsightsPaths`, `ec2:DescribeNetworkInsightsAnalyses` | `check_reachability_results` (reads analyses the owner ran; the agent creates none) |
| `directconnect:DescribeConnections`, `directconnect:DescribeLags`, `directconnect:DescribeVirtualInterfaces`, `directconnect:DescribeDirectConnectGatewayAssociations`, `directconnect:ListVirtualInterfaceTestHistory` | `check_direct_connect` |
| `route53resolver:ListResolverEndpoints`, `route53resolver:ListResolverRules`, `route53resolver:ListResolverRuleAssociations` | `check_dns_config` |
| `elasticloadbalancing:DescribeLoadBalancers`, `elasticloadbalancing:DescribeTargetGroups`, `elasticloadbalancing:DescribeTargetHealth`, `elasticloadbalancing:DescribeLoadBalancerAttributes` | `check_load_balancer` |
| `cloudwatch:GetMetricStatistics`, `cloudwatch:DescribeAlarms` | `check_vpn_state`, `check_direct_connect`, `check_tgw_metrics`, `check_load_balancer`, `check_capacity_trend`, `check_alarms` |
| `cloudtrail:LookupEvents` | `check_recent_changes`, `check_sg_change_history` |
| `health:DescribeEvents` | `check_health_events` (needs a Business or higher support plan) |
| `ssm:DescribeInstanceInformation`, `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations` | Is the probe host online; read probe results |

No `directconnect:StartBgpFailoverTest`, no write action of any kind.

## 2. Elevated role (directed actions, one approval per probe)

Only for the host probes. Without it the agent says the probes were not run and gives the script for a person.

| Action | Scope | Used for |
|---|---|---|
| `ssm:SendCommand` | The probe source instances (by tag) and the documents `AWS-RunShellScript` (Linux) and `AWS-RunPowerShellScript` (Windows) | Run one of the fixed probes |
| `ssm:GetCommandInvocation`, `ssm:ListCommandInvocations` | `*` | Read the output |

`AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Scope the role to the tagged probe hosts, give it no other write permission, and rely on the approval card to review the exact script. The trust policy must allow `sts:AssumeRole`, `sts:SetSourceIdentity` and `sts:TagSession` for the Ops Agent service principal, with the confused-deputy conditions from the Ops Agent security documentation.

## 3. Probe source hosts

| Need | Why |
|---|---|
| Linux or Windows EC2 instance in the customer network, on the path the users take | Linux runs all five probes (shell). Windows runs `probe_tcp_connect_windows` and `probe_dns_resolve_windows` (PowerShell) |
| Managed by AWS Systems Manager: SSM Agent running, `PingStatus` `Online`, an instance profile with `AmazonSSMManagedInstanceCore` or equivalent | Run Command reaches only managed hosts |
| Linux: `bash`, `timeout`, `getent`, `curl`, `ping` (iputils), `ethtool`. Windows: PowerShell 5.1 or later with `Resolve-DnsName` | Used by the probes. A missing tool is reported as "not read" |
| Outbound security group and network ACL rules to the RISE name on the probed ports, and ICMP for `probe_path_mtu` | The probe uses the host's own path |

An on-premises host cannot be probed by the agent. A person runs the same script on a host at the site and pastes the output.

## 4. Data sources the customer turns on

| Source | Needed for | Without it |
|---|---|---|
| VPC Flow Logs to CloudWatch Logs on the source VPCs | `check_flow_log_query`, `check_flow_log_summary`, the scorecard | "No data-plane evidence"; probes and metrics only |
| Transit Gateway Flow Logs to CloudWatch Logs | Drops and direction at the hub | Metrics only |
| AWS CloudTrail management events (on by default, 90 days in `lookup-events`) | `check_recent_changes`, `check_sg_change_history` | "Change history not read" |
| CloudWatch metrics (on by default for Transit Gateway, VPN, Direct Connect, NAT gateway, load balancers) | `check_tgw_metrics`, `check_capacity_trend` | Not checked |
