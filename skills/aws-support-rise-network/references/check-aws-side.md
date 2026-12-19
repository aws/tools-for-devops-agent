# AWS-side checks

Every check here is a read-only AWS API call in a customer account, defined once. The other chapters name the check and say what to conclude from it. Run each with the Agent Space role of the account that owns the resource, and pass the Region.

Placeholders come from the connection map. Do not invent values. The `--query` filters are part of the check: they keep the output small and keep secrets out of it. Do not remove them.

Each check has a `Reference` line (the AWS documentation for the concept and for each API) and, where it applies, a "Read the result" table. Cite the `Reference` line as the source of a finding. The results feed the decision tables in `triage-playbook.md` and `assessment.md`.

## Contents
1. [Inventory and addressing](#inventory-and-addressing): `check_tgw_inventory`, `check_vpc_cidrs`, `check_source_context`
2. [Connection point and routing](#connection-point-and-routing): `check_tgw_routes`, `check_vpc_routes`, `check_endpoint_or_peering`
3. [Filtering and DNS](#filtering-and-dns): `check_security_groups`, `check_network_acls`, `check_dns_config`
4. [Hybrid link](#hybrid-link): `check_vpn_state`, `check_vpn_tunnel_logs`, `check_direct_connect`
5. [Data plane and monitoring](#data-plane-and-monitoring): `check_tgw_metrics`, `check_flow_logs`, `check_flow_log_query`, `check_tgw_flow_log_query`, `check_flow_log_summary`, `check_alarms`, `check_vpc_block_public_access`
6. [Change and AWS events](#change-and-aws-events): `check_recent_changes`, `check_sg_change_history`, `check_health_events`
7. [Cross-Region, IPv6 and packet size](#cross-region-ipv6-and-packet-size): `check_tgw_peering`, `check_ipv6`, `check_path_mtu_config`
8. [Load balancer in front of RISE](#load-balancer-in-front-of-rise): `check_load_balancer`
9. [Placement and capacity](#placement-and-capacity): `check_zone_placement`, `check_capacity_trend`
10. [Path analysis and the customer gateway](#path-analysis-and-the-customer-gateway): `check_reachability_results`, `check_gateway_instance`

---

## Inventory and addressing

### `check_tgw_inventory`
**Why:** find the Transit Gateway, its attachments and the route table each is associated with. A Transit Gateway shared by SAP through AWS RAM shows its attachments in the sharing account; read the ones you own.

```
aws ec2 describe-transit-gateways --region <REGION> --query 'TransitGateways[].{Id:TransitGatewayId,State:State,Owner:OwnerId,Asn:Options.AmazonSideAsn,DefaultAssoc:Options.DefaultRouteTableAssociation,DefaultProp:Options.DefaultRouteTablePropagation}'
aws ec2 describe-transit-gateway-attachments --region <REGION> --filters Name=transit-gateway-id,Values=<TGW_ID> --query 'TransitGatewayAttachments[].{Id:TransitGatewayAttachmentId,Type:ResourceType,Resource:ResourceId,ResourceOwner:ResourceOwnerId,State:State,RouteTable:Association.TransitGatewayRouteTableId,Assoc:Association.State}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/tgw/how-transit-gateways-work.html); CLI: [describe-transit-gateways](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-transit-gateways.html), [describe-transit-gateway-attachments](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-transit-gateway-attachments.html)

| Read the result | Meaning |
|---|---|
| Every attachment `available` and `associated` | Control plane is healthy for the attachment |
| `pendingAcceptance` on the RISE-facing attachment | Waiting for SAP to accept: a request to SAP, not a customer fault |
| `failed`, `rejected`, `deleted`, or `Assoc` not `associated` | Customer-side finding (or SAP rejected it: ask) |
| No attachment to the RISE side exists | The link is not built: assessment finding, CRITICAL for go-live |

### `check_vpc_cidrs`
**Why:** overlap with the RISE CIDR breaks peering and Transit Gateway routing.

```
aws ec2 describe-vpcs --region <REGION> --query 'Vpcs[].{Id:VpcId,State:State,Cidrs:CidrBlockAssociationSet[].CidrBlock,DnsDefaultDhcp:DhcpOptionsId}'
```

Compare every customer CIDR, and every on-premises prefix from the map or from the Transit Gateway routes, with `<RISE_CIDR>`. Two ranges overlap if each starts at or before the other's end. Show the arithmetic (first and last address of each) and do not decide by eye. For IPv6 ranges use `check_ipv6`.

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html); CLI: [describe-vpcs](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpcs.html)

| Read the result | Meaning |
|---|---|
| No overlap | Pass |
| Overlap, model is peering or Transit Gateway | CRITICAL: SAP cannot route the range. Fix is a customer re-address or a switch to PrivateLink; owner: customer, with SAP |
| Overlap, model is PrivateLink | INFO: allowed, but record it, because a later move to Transit Gateway would fail |

### `check_source_context`
**Why:** the subnet, security groups and address of the host that cannot connect decide which route table, ACL and flow log apply.

```
aws ec2 describe-instances --region <REGION> --instance-ids <SOURCE_INSTANCE_ID> --query 'Reservations[].Instances[].{Id:InstanceId,State:State.Name,Ip:PrivateIpAddress,Vpc:VpcId,Subnet:SubnetId,Az:Placement.AvailabilityZone,Sgs:SecurityGroups[].GroupId,Eni:NetworkInterfaces[].NetworkInterfaceId}'
```

For an on-premises source there is no instance: take the site CIDR from the map and say which VPN or Direct Connect attachment carries it.

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/configure-subnets.html); CLI: [describe-instances](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-instances.html)

---

## Connection point and routing

### `check_tgw_routes`
**Why:** the Transit Gateway route table must hold a route to `<RISE_CIDR>` through the RISE-facing attachment, and routes back to every customer CIDR must exist in the table that the RISE attachment is associated with. The second table is often in the SAP-owned or shared half: read what you can see.

```
aws ec2 search-transit-gateway-routes --region <REGION> --transit-gateway-route-table-id <TGW_RT_ID> --filters Name=state,Values=active,blackhole --query 'Routes[].{Cidr:DestinationCidrBlock,Type:Type,State:State,Attachment:TransitGatewayAttachments[0].TransitGatewayAttachmentId,AttachmentType:TransitGatewayAttachments[0].ResourceType}'
aws ec2 get-transit-gateway-route-table-associations --region <REGION> --transit-gateway-route-table-id <TGW_RT_ID> --query 'Associations[].{Attachment:TransitGatewayAttachmentId,Type:ResourceType,State:State}'
aws ec2 get-transit-gateway-route-table-propagations --region <REGION> --transit-gateway-route-table-id <TGW_RT_ID> --query 'TransitGatewayRouteTablePropagations[].{Attachment:TransitGatewayAttachmentId,Type:ResourceType,State:State}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-route-tables.html); CLI: [search-transit-gateway-routes](https://docs.aws.amazon.com/cli/latest/reference/ec2/search-transit-gateway-routes.html), [get-transit-gateway-route-table-associations](https://docs.aws.amazon.com/cli/latest/reference/ec2/get-transit-gateway-route-table-associations.html), [get-transit-gateway-route-table-propagations](https://docs.aws.amazon.com/cli/latest/reference/ec2/get-transit-gateway-route-table-propagations.html)

| Read the result | Meaning |
|---|---|
| `<RISE_CIDR>` present, `active`, via the RISE attachment | Forward route exists |
| `<RISE_CIDR>` present, `blackhole` | CRITICAL, `Customer_Side` if the attachment is yours; the attachment is detached or deleted |
| `<RISE_CIDR>` absent | CRITICAL: nothing routes to RISE. Missing static route or propagation. Owner: customer |
| Customer or on-premises CIDR absent from the RISE-associated table | Return route missing. Owner: the table owner (customer if you own it, otherwise SAP) |
| `Type` is `static` | Fine for RISE CIDR if the target attachment is healthy; record who added it |

### `check_vpc_routes`
**Why:** the source subnet must send `<RISE_CIDR>` to the Transit Gateway, the peering connection or the endpoint, not to a NAT gateway, an internet gateway or nowhere.

```
aws ec2 describe-route-tables --region <REGION> --filters Name=vpc-id,Values=<VPC_ID> --query 'RouteTables[].{Id:RouteTableId,Subnets:Associations[].SubnetId,Main:Associations[?Main==`true`]|length(@),Routes:Routes[].{Dst:DestinationCidrBlock,Target:TransitGatewayId||VpcPeeringConnectionId||NatGatewayId||GatewayId||VpcEndpointId||NetworkInterfaceId,State:State}}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html); CLI: [describe-route-tables](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-route-tables.html)

| Read the result | Meaning |
|---|---|
| A route for `<RISE_CIDR>` (or a covering prefix) to the Transit Gateway or peering id, `active`, on the table of the source subnet | Pass |
| Only `0.0.0.0/0` to a NAT gateway or internet gateway | HIGH: traffic to RISE leaves toward the internet. Owner: customer |
| Route state `blackhole` | CRITICAL for that subnet |
| Source subnet not associated with the table you read | Read the main route table of the VPC instead and say so |

For PrivateLink there is no route to `<RISE_CIDR>`: the traffic goes to the endpoint network interfaces inside the VPC. Do not report a missing RISE route for PrivateLink.

### `check_endpoint_or_peering`
**Why:** PrivateLink and peering have their own states, and "waiting for SAP" is a state, not a fault.

```
aws ec2 describe-vpc-endpoints --region <REGION> --filters Name=service-name,Values=<RISE_ENDPOINT_SERVICE_NAME> --query 'VpcEndpoints[].{Id:VpcEndpointId,State:State,Type:VpcEndpointType,Vpc:VpcId,Subnets:SubnetIds,Sgs:Groups[].GroupId,PrivateDns:PrivateDnsEnabled,Enis:NetworkInterfaceIds,ServiceRegion:ServiceRegion,IpType:IpAddressType,LastError:LastError}'
aws ec2 describe-vpc-peering-connections --region <REGION> --filters Name=status-code,Values=active,pending-acceptance,failed,rejected,expired --query 'VpcPeeringConnections[].{Id:VpcPeeringConnectionId,Status:Status.Code,Message:Status.Message,RequesterCidr:RequesterVpcInfo.CidrBlock,AccepterCidr:AccepterVpcInfo.CidrBlock,RequesterDns:RequesterVpcInfo.PeeringOptions.AllowDnsResolutionFromRemoteVpc,AccepterDns:AccepterVpcInfo.PeeringOptions.AllowDnsResolutionFromRemoteVpc}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/privatelink/concepts.html); CLI: [describe-vpc-endpoints](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpc-endpoints.html), [describe-vpc-peering-connections](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpc-peering-connections.html)

| Read the result | Meaning |
|---|---|
| Endpoint `available`, subnets in two or more Availability Zones | Pass |
| Endpoint `pendingAcceptance` or `pending` | Waiting for SAP to accept: raise to SAP, not a customer fault |
| Endpoint `rejected`, `failed` or `LastError` set | Customer-side finding or SAP rejected it; include the message in the issue |
| Endpoint in one Availability Zone only | MEDIUM: no zone redundancy |
| `ServiceRegion` differs from the endpoint Region | Cross-Region PrivateLink: expect added connect time against an in-Region baseline, and record both Regions in the map |
| Peering `active` | Pass for state; check both route tables and DNS options |
| Peering `pending-acceptance`, `failed`, `rejected`, `expired` | Raise to SAP with the status message |
| `AllowDnsResolutionFromRemoteVpc` false and names are private | HIGH: private names will not resolve across the peering |

---

## Filtering and DNS

### `check_security_groups`
**Why:** the customer half of the filter on the path. This is the source security group and the security group on the endpoint network interfaces. The RISE security group is not visible and is never changed by the customer.

```
aws ec2 describe-security-groups --region <REGION> --group-ids <SG_ID> --query 'SecurityGroups[].{Id:GroupId,Name:GroupName,Vpc:VpcId,Egress:IpPermissionsEgress[].{Proto:IpProtocol,From:FromPort,To:ToPort,Cidrs:IpRanges[].CidrIp,Groups:UserIdGroupPairs[].GroupId},Ingress:IpPermissions[].{Proto:IpProtocol,From:FromPort,To:ToPort,Cidrs:IpRanges[].CidrIp,Groups:UserIdGroupPairs[].GroupId}}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-security-groups.html); CLI: [describe-security-groups](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-security-groups.html)

| Read the result | Meaning |
|---|---|
| Egress allows the SAP ports to `<RISE_CIDR>` (or to all) and, for endpoints, ingress allows the source CIDRs on those ports | Pass for the customer half |
| Egress rules exist but none cover the port | HIGH: customer must add it. Owner: customer |
| Protocol `-1` to `0.0.0.0/0` egress | Pass for reachability; note it under hygiene |
| Port is closed only inside RISE | Not visible: raise to SAP |

### `check_network_acls`
**Why:** network ACLs are stateless; a missing ephemeral-port return rule drops replies.

```
aws ec2 describe-network-acls --region <REGION> --filters Name=association.subnet-id,Values=<SUBNET_ID> --query 'NetworkAcls[].{Id:NetworkAclId,Default:IsDefault,Entries:Entries[].{Rule:RuleNumber,Egress:Egress,Proto:Protocol,Action:RuleAction,Cidr:CidrBlock,From:PortRange.From,To:PortRange.To}}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-network-acls.html); CLI: [describe-network-acls](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-network-acls.html)

| Read the result | Meaning |
|---|---|
| Default ACL, or explicit allow for the SAP ports out and ephemeral ports (1024-65535) in | Pass |
| A `deny` with a lower rule number than the allow for `<RISE_CIDR>` | HIGH: lowest matching rule wins |
| No inbound ephemeral-port allow | HIGH: replies are dropped |

### `check_dns_config`
**Why:** RISE hosts resolve by name. Resolution must work from the source, and forwarding must exist for the RISE zone.

```
aws ec2 describe-vpc-attribute --region <REGION> --vpc-id <VPC_ID> --attribute enableDnsSupport
aws ec2 describe-vpc-attribute --region <REGION> --vpc-id <VPC_ID> --attribute enableDnsHostnames
aws route53resolver list-resolver-endpoints --region <REGION> --query 'ResolverEndpoints[].{Id:Id,Direction:Direction,Status:Status,Vpc:HostVPCId,IpCount:IpAddressCount}'
aws route53resolver list-resolver-rules --region <REGION> --query 'ResolverRules[].{Id:Id,Domain:DomainName,Type:RuleType,Status:Status,Targets:TargetIps[].Ip}'
aws route53resolver list-resolver-rule-associations --region <REGION> --query 'ResolverRuleAssociations[].{Rule:ResolverRuleId,Vpc:VPCId,Status:Status}'
```

**Reference:** [concept](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver.html); CLI: [describe-vpc-attribute](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpc-attribute.html), [list-resolver-endpoints](https://docs.aws.amazon.com/cli/latest/reference/route53resolver/list-resolver-endpoints.html), [list-resolver-rules](https://docs.aws.amazon.com/cli/latest/reference/route53resolver/list-resolver-rules.html), [list-resolver-rule-associations](https://docs.aws.amazon.com/cli/latest/reference/route53resolver/list-resolver-rule-associations.html)

| Read the result | Meaning |
|---|---|
| Both VPC attributes `true`, a FORWARD rule for the RISE zone, targets are the resolver addresses SAP gave, rule associated with the source VPC and `COMPLETE` | Pass for the customer half |
| `enableDnsSupport` false | CRITICAL: the VPC resolver is off; every name fails |
| No rule for the RISE zone, or the rule is not associated with the source VPC | HIGH: names do not resolve from that VPC |
| Rule target addresses differ from what SAP provided | HIGH: ask SAP to confirm; do not guess |
| Outbound endpoint `OPERATIONAL` with addresses in two Availability Zones | Pass; one zone is MEDIUM |

To prove resolution, run `probe_dns_resolve` from the source host (needs approval).

---

## Hybrid link

### `check_vpn_state`
**Why:** a Site-to-Site VPN carries on-premises users to RISE through the Transit Gateway. Both tunnels should be up with routes accepted.

```
aws ec2 describe-vpn-connections --region <REGION> --vpn-connection-ids <VPN_ID> --query 'VpnConnections[].{Id:VpnConnectionId,State:State,Category:Category,TransitGateway:TransitGatewayId,StaticOnly:Options.StaticRoutesOnly,Tunnels:VgwTelemetry[].{Ip:OutsideIpAddress,Status:Status,Message:StatusMessage,AcceptedRoutes:AcceptedRouteCount,Changed:LastStatusChange}}'
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/VPN --metric-name TunnelState --dimensions Name=VpnId,Value=<VPN_ID> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Minimum
```

**Do not print** `CustomerGatewayConfiguration` or `Options.TunnelOptions`: they carry the pre-shared keys. The projection above leaves them out.

**Reference:** [concept](https://docs.aws.amazon.com/vpn/latest/s2svpn/VPNTunnels.html); CLI: [describe-vpn-connections](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpn-connections.html), [get-metric-statistics](https://docs.aws.amazon.com/cli/latest/reference/cloudwatch/get-metric-statistics.html)

| Read the result | Meaning |
|---|---|
| Both tunnels `UP`, `AcceptedRoutes` at least 1 on BGP | Pass |
| One tunnel `DOWN` | HIGH: no redundancy. Record the outside IP and the message |
| Both `DOWN` | CRITICAL, `Customer_Side` or `AWS_Side` (see `triage-playbook.md`) |
| `TunnelState` minimum below 1 in the window | The tunnel flapped; a current `UP` does not clear it |
| `AcceptedRoutes` 0 while `UP` | BGP not advertising from the on-premises device: customer network team |

The tunnel outside IPs, the VPN id and the last status change are what AWS Support needs.

### `check_vpn_tunnel_logs`
**Why:** a stability check needs the history, not just the current state: every tunnel up and down, every IKE or BGP event, in order. Site-to-Site VPN tunnel logs in CloudWatch Logs hold those events. Find the log group for each tunnel first; project only the log options, never the rest of `TunnelOptions`.

```
aws ec2 describe-vpn-connections --region <REGION> --vpn-connection-ids <VPN_ID> --query 'VpnConnections[].Options.TunnelOptions[].{Tunnel:OutsideIpAddress,LogEnabled:LogOptions.CloudWatchLogOptions.LogEnabled,LogGroup:LogOptions.CloudWatchLogOptions.LogGroupArn}'
aws logs start-query --region <REGION> --log-group-name <VPN_TUNNEL_LOG_GROUP> --start-time <START_EPOCH_SECONDS> --end-time <END_EPOCH_SECONDS> --query-string 'fields @timestamp, @message | sort @timestamp asc | limit 200'
aws logs get-query-results --region <REGION> --query-id <QUERY_ID>
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/VPN --metric-name TunnelState --dimensions Name=VpnId,Value=<VPN_ID> Name=TunnelIpAddress,Value=<TUNNEL_OUTSIDE_IP> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Minimum
```

Window: the period the user names, from 1 minute to 7 days, or 24 hours if none is named. Run the metric once per tunnel outside IP. Do not print any field of `TunnelOptions` other than the three in the projection: the pre-shared keys are in that structure.

**Reference:** [Site-to-Site VPN logs](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-logs.html), [VPN metrics](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html); CLI: [describe-vpn-connections](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpn-connections.html)

| Read the result | Meaning |
|---|---|
| Logging off for a tunnel | MEDIUM for the assessment; for a stability check say "tunnel history not available" and use `TunnelState` only |
| `TunnelState` minimum 0 in a 5-minute period | The tunnel was down in that period. List each down and up transition in UTC order |
| IKE or DPD events just before a down transition | Phase 1 or dead-peer timeouts: the customer gateway device or the internet path; compare with `check_recent_changes` and `check_vpc_block_public_access` |
| BGP events with the tunnel up | The BGP session flapped while IPsec stayed up: the customer device's BGP configuration or its route limits |
| Down transitions at a regular interval | Rekey problems; compare the interval with the rekey settings the device owner reports |

### `check_direct_connect`
**Why:** a Direct Connect link carries on-premises traffic. This check reads up to the AWS edge; the customer router and the carrier are not visible. It covers state, physical redundancy (connections, LAGs, locations), BGP per virtual interface, MTU, the prefixes the gateway allows, and failover test history.

```
aws directconnect describe-connections --region <REGION> --query 'connections[].{Id:connectionId,State:connectionState,Location:location,Bandwidth:bandwidth,Lag:lagId,Jumbo:jumboFrameCapable,Device:awsDeviceV2}'
aws directconnect describe-lags --region <REGION> --query 'lags[].{Id:lagId,State:lagState,Location:location,MinLinks:minimumLinks,Links:numberOfConnections,Bandwidth:connectionsBandwidth,Members:connections[].{Id:connectionId,State:connectionState}}'
aws directconnect describe-virtual-interfaces --region <REGION> --query 'virtualInterfaces[].{Id:virtualInterfaceId,Type:virtualInterfaceType,State:virtualInterfaceState,Connection:connectionId,Location:location,Gateway:directConnectGatewayId,Mtu:mtu,Jumbo:jumboFrameCapable,SiteLink:siteLinkEnabled,Bgp:bgpPeers[].{Status:bgpStatus,Peer:bgpPeerState,Family:addressFamily}}'
aws directconnect describe-direct-connect-gateway-associations --region <REGION> --direct-connect-gateway-id <DX_GATEWAY_ID> --query 'directConnectGatewayAssociations[].{Id:associationId,State:associationState,Gateway:associatedGateway.id,Type:associatedGateway.type,Allowed:allowedPrefixesToDirectConnectGateway[].cidr}'
aws directconnect list-virtual-interface-test-history --region <REGION> --virtual-interface-id <DX_VIF_ID> --query 'virtualInterfaceTestHistory[].{Test:testId,Status:status,Start:startTime,End:endTime,Peers:bgpPeers}'
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/DX --metric-name ConnectionState --dimensions Name=ConnectionId,Value=<DX_CONNECTION_ID> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Minimum
```

Leave out the BGP auth key: the projection above does not include `authKey`. Never print it.

**Reference:** [concept](https://docs.aws.amazon.com/directconnect/latest/UserGuide/Welcome.html), [resiliency](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resiliency_toolkit.html), [failover test](https://docs.aws.amazon.com/directconnect/latest/UserGuide/resiliency_failover.html); CLI: [describe-connections](https://docs.aws.amazon.com/cli/latest/reference/directconnect/describe-connections.html), [describe-lags](https://docs.aws.amazon.com/cli/latest/reference/directconnect/describe-lags.html), [describe-virtual-interfaces](https://docs.aws.amazon.com/cli/latest/reference/directconnect/describe-virtual-interfaces.html), [describe-direct-connect-gateway-associations](https://docs.aws.amazon.com/cli/latest/reference/directconnect/describe-direct-connect-gateway-associations.html), [list-virtual-interface-test-history](https://docs.aws.amazon.com/cli/latest/reference/directconnect/list-virtual-interface-test-history.html)

| Read the result | Meaning |
|---|---|
| Connection `available`, virtual interface `available`, BGP `up` | Pass to the AWS edge |
| All connections in one location, or one LAG only | HIGH for production: a LAG protects against a port failure, not a location failure. Two locations, or one location plus a VPN backup |
| Two connections on the same `awsDeviceV2` | HIGH: one AWS device failure takes both |
| LAG `Links` at `MinLinks`, or a member `down` | HIGH: one more failure takes the LAG down |
| BGP `down` with the connection `available` | Customer router or AWS edge; open a case with the ids and times |
| Only one BGP session `up` across all virtual interfaces that carry RISE traffic | HIGH: no failover path at the BGP layer |
| Connection `down` | Physical layer: the colocation or carrier owner, then AWS Support |
| `Allowed` prefixes on the gateway association do not cover the customer VPC CIDRs that must reach on-premises, or the RISE CIDR when it is advertised to on-premises | HIGH: the prefix is not announced to on-premises |
| No `completed` failover test in the test history | MEDIUM: failover has not been proven. The test itself is a change the owner schedules; the agent does not start it |
| Transit virtual interface `Mtu` 8500 and a VPN backup on the same prefixes | INFO: on failover the path MTU falls to the VPN value; see `check_path_mtu_config` |

BGP prefix symmetry across virtual interfaces is deeper work for `dx-vif-resilience`.

---

## Data plane and monitoring

### `check_tgw_metrics`
**Why:** packet drops on the RISE-facing attachment distinguish a routing fault from silence.

```
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name PacketDropCountBlackhole --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<RISE_FACING_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 60 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name PacketDropCountNoRoute --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<RISE_FACING_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 60 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name BytesIn --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<RISE_FACING_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 60 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name BytesOut --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<RISE_FACING_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 60 --statistics Sum
```

Use the attachment that faces RISE. Say which attachment each number belongs to. No data points means 0 and the answer says "no data points, counted as 0".

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-cloudwatch-metrics.html); CLI: [get-metric-statistics](https://docs.aws.amazon.com/cli/latest/reference/cloudwatch/get-metric-statistics.html)

| Read the result | Meaning |
|---|---|
| `PacketDropCountBlackhole` or `PacketDropCountNoRoute` above 0 in the window | Routing fault on the customer-owned table: `Customer_Side` |
| `BytesIn` above 0 and `BytesOut` about 0 on the RISE-facing attachment | Traffic enters toward RISE and nothing returns: points past the line (see decision table) |
| Both about 0 | Traffic is not reaching the Transit Gateway: look at the source, the VPN or Direct Connect, and the source routes |

### `check_flow_logs`
**Why:** find out whether flow logs exist at the points you need, before you try to query them.

```
aws ec2 describe-flow-logs --region <REGION> --filter Name=resource-id,Values=<VPC_ID_OR_TGW_ID_OR_ENI_ID> --query 'FlowLogs[].{Id:FlowLogId,Resource:ResourceId,Status:FlowLogStatus,Traffic:TrafficType,Destination:LogDestinationType,LogGroup:LogGroupName,Aggregation:MaxAggregationInterval,Format:LogFormat}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/flow-logs.html); CLI: [describe-flow-logs](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-flow-logs.html)

| Read the result | Meaning |
|---|---|
| A flow log `ACTIVE` with `ALL` traffic on the source VPC or interface, and on the Transit Gateway | Pass; the format string tells you the field order |
| No flow log | MEDIUM for the assessment. For triage, say "no data-plane evidence available" and use probes |
| `REJECT` only | You cannot see accepted traffic; say so |

### `check_flow_log_query`
**Why:** show whether packets in both directions reached the source network interface, and whether they were accepted. Needs flow logs in CloudWatch Logs.

```
aws logs start-query --region <REGION> --log-group-name <FLOW_LOG_GROUP> --start-time <START_EPOCH_SECONDS> --end-time <END_EPOCH_SECONDS> --query-string 'fields @timestamp, interfaceId, srcAddr, srcPort, dstAddr, dstPort, protocol, action, packets | filter (srcAddr = "<SOURCE_IP>" and dstAddr = "<RESOLVED_RISE_IP>" and dstPort = <PORT>) or (srcAddr = "<RESOLVED_RISE_IP>" and dstAddr = "<SOURCE_IP>" and srcPort = <PORT>) | sort @timestamp desc | limit 100'
aws logs get-query-results --region <REGION> --query-id <QUERY_ID>
```

Resolve `<RESOLVED_RISE_IP>` from the name at the time of the test and say that it was resolved then. This is the only place the address is used. Poll `get-query-results` until `status` is `Complete`.

**Reference:** [concept](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html); CLI: [start-query](https://docs.aws.amazon.com/cli/latest/reference/logs/start-query.html), [get-query-results](https://docs.aws.amazon.com/cli/latest/reference/logs/get-query-results.html)

| Read the result | Meaning |
|---|---|
| Forward `ACCEPT` and return `ACCEPT` | Traffic left and came back at this interface; the fault is not a network drop at this point |
| Forward `ACCEPT`, no return records | Return traffic did not arrive here: look at the return route and past the line |
| Forward `REJECT` | A security group or network ACL on the customer side denied it: name the one that applies |
| No records at all | The traffic never reached this interface, or the flow log is delayed. Within 10 minutes of a change an empty result is normal |

### `check_tgw_flow_log_query`
**Why:** Transit Gateway Flow Logs show, per attachment, whether a flow was dropped for no route or a blackhole, and whether replies came back. They are the strongest evidence for the `Customer_Side` route rows and for the forward-only pattern of `SAP_Side` by elimination. Needs Transit Gateway Flow Logs in CloudWatch Logs; `check_flow_logs` with the Transit Gateway id finds the log group.

```
aws logs start-query --region <REGION> --log-group-name <TGW_FLOW_LOG_GROUP> --start-time <START_EPOCH_SECONDS> --end-time <END_EPOCH_SECONDS> --query-string 'fields @timestamp, @message | filter @message like "<RISE_FACING_ATTACHMENT_ID>" or @message like "<SOURCE_ATTACHMENT_ID>" | sort @timestamp desc | limit 100'
aws logs get-query-results --region <REGION> --query-id <QUERY_ID>
```

Window: from 15 minutes before the incident start to now (30 minutes before for an SAP evidence pack). The default Transit Gateway flow log format has no field names in Logs Insights, so parse each `@message` by position. In the default format the 0-based tokens are: `[4]` attachment id, `[16]` source address, `[17]` destination address, `[19]` destination port, `[21]` packets, `[25]` log status, `[27]` packets lost to no route, `[28]` packets lost to a blackhole, `[33]` flow direction. If `check_flow_logs` shows a custom `Format`, take the positions from that format string instead.

**Reference:** [Transit Gateway Flow Logs](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-flow-logs.html), [flow log records](https://docs.aws.amazon.com/vpc/latest/tgw/flow-log-records.html); CLI: [start-query](https://docs.aws.amazon.com/cli/latest/reference/logs/start-query.html)

| Read the result | Meaning |
|---|---|
| Packets lost to no route or blackhole above 0 for the flow | `Customer_Side`: name the Transit Gateway route table that lacks the route, and whether the route is absent or `blackhole`. The drop is logged on the **source** attachment (the ingress side), not on the RISE-facing one: read both |
| Forward records into the RISE-facing attachment for the source and port, and no reverse records for the same pair in the window | Forward-only pattern: evidence for `SAP_Side` by elimination (decision table row 10), when the other customer-side conditions are clean |
| Records in both directions with no loss | The Transit Gateway carried the flow both ways: the fault is not a drop at the hub |
| No records for the source at all | The traffic never reached the Transit Gateway (look at the VPN, Direct Connect and the source routes), or the log is still delayed |

Flow log records arrive 1 to 4 minutes after the traffic, and records for traffic from on premises can take longer than 5 minutes. An empty result within about 5 minutes of a change is not evidence of no drops: wait and query again once. A few records at the window edge, or ingress records that are retransmissions of a connection opened before the fault, are not live traffic. Flow logs use 60-second buckets and cannot measure latency.

### `check_flow_log_summary`
**Why:** a count of accepted and rejected flows to and from RISE, per port, for a health scorecard or to spot a port that started failing. Needs flow logs in CloudWatch Logs.

```
aws logs start-query --region <REGION> --log-group-name <FLOW_LOG_GROUP> --start-time <START_EPOCH_SECONDS> --end-time <END_EPOCH_SECONDS> --query-string 'fields dstPort, action | filter isIpv4InSubnet(dstAddr, "<RISE_CIDR>") | stats count(*) as flows by action, dstPort | sort flows desc | limit 50'
aws logs get-query-results --region <REGION> --query-id <QUERY_ID>
```

For PrivateLink the RISE CIDR is not on the customer path. Replace the filter with `filter interfaceId in ["<ENDPOINT_ENI_ID_1>", "<ENDPOINT_ENI_ID_2>"]` and group by `dstPort, action`. Use a 24-hour window for a scorecard and the incident window for triage.

**Reference:** [flow log records](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html), [query syntax](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html); CLI: [start-query](https://docs.aws.amazon.com/cli/latest/reference/logs/start-query.html)

| Read the result | Meaning |
|---|---|
| Only `ACCEPT` rows for the SAP ports in the map | Pass for the scorecard |
| `REJECT` rows on a SAP port in the map | A customer security group or network ACL drops part of the traffic: run `check_sg_change_history` and `check_security_groups` for that port |
| `REJECT` only on ports that are not in the map | Not a RISE finding: traffic the port plan does not allow. Note it, do not score it |
| A SAP port in the map with no rows at all | No traffic on that port in the window, or it never reached this interface. Not a pass |

### `check_alarms`
**Why:** a link with no alarm is found by users first.

```
aws cloudwatch describe-alarms --region <REGION> --query 'MetricAlarms[?Namespace==`AWS/VPN` || Namespace==`AWS/TransitGateway` || Namespace==`AWS/DX`].{Name:AlarmName,Namespace:Namespace,Metric:MetricName,State:StateValue,Actions:AlarmActions|length(@)}'
```

**Reference:** [concept](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html); CLI: [describe-alarms](https://docs.aws.amazon.com/cli/latest/reference/cloudwatch/describe-alarms.html)

| Read the result | Meaning |
|---|---|
| An alarm on `TunnelState` (VPN) or `ConnectionState` (Direct Connect), with at least one action | Pass |
| No alarm for the link in use | MEDIUM |
| Alarm with 0 actions | MEDIUM: it changes color and tells nobody |

### `check_vpc_block_public_access`
**Why:** an account-wide VPC Block Public Access setting in block-ingress mode drops the AWS-initiated IKE and rekey traffic that a Site-to-Site VPN with a gateway instance in a VPC needs, unless an exclusion covers the gateway subnet. The tunnel then drops at each rekey. Read it only when the customer gateway is an instance in the customer's own VPC.

```
aws ec2 describe-vpc-block-public-access-options --region <REGION> --query 'VpcBlockPublicAccessOptions.{State:State,Mode:InternetGatewayBlockMode}'
aws ec2 describe-vpc-block-public-access-exclusions --region <REGION> --query 'VpcBlockPublicAccessExclusions[].{Id:ExclusionId,State:State,Mode:InternetGatewayExclusionMode,Subnet:ResourceArn}'
```

**Reference:** [concept](https://docs.aws.amazon.com/vpc/latest/userguide/security-vpc-bpa.html); CLI: [describe-vpc-block-public-access-options](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpc-block-public-access-options.html), [describe-vpc-block-public-access-exclusions](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-vpc-block-public-access-exclusions.html)

| Read the result | Meaning |
|---|---|
| Mode `off`, or `block-ingress` with an `allow-bidirectional` exclusion on the gateway subnet | Pass |
| Mode `block-ingress` or `block-bidirectional` with no exclusion for the gateway subnet, and tunnels flapping | HIGH: likely cause of rekey failures. Owner: customer network team |
| The gateway is not an instance in an AWS VPC | Not applicable |

---

## Change and AWS events

### `check_recent_changes`
**Why:** most sudden faults follow a change. Look 60 minutes before the first report, and further for an intermittent fault.

```
aws cloudtrail lookup-events --region <REGION> --lookup-attributes AttributeKey=EventSource,AttributeValue=ec2.amazonaws.com --start-time <START_UTC> --end-time <END_UTC> --max-items 50 --query 'Events[].{Time:EventTime,Name:EventName,User:Username,Resource:Resources[0].ResourceName}'
```

`lookup-events` takes one attribute, so filter the names yourself, or look up one event name at a time with `AttributeKey=EventName`. Read the change from `requestParameters` in the event's `CloudTrailEvent`: for Transit Gateway route events the values sit one level down, for example `requestParameters.DeleteTransitGatewayRouteRequest.TransitGatewayRouteTableId` and `.DestinationCidrBlock`. Read every account in the map (hub, workload, the account with the VPN), because a change in one account does not appear in another's trail, and a change inside RISE appears in none. For an SAP evidence pack, list the changes of the last 7 days. Events of interest: `CreateRoute`, `DeleteRoute`, `ReplaceRoute`, `CreateTransitGatewayRoute`, `DeleteTransitGatewayRoute`, `ReplaceTransitGatewayRoute`, `DisassociateTransitGatewayRouteTable`, `DisableTransitGatewayRouteTablePropagation`, `ModifyTransitGatewayVpcAttachment`, `DeleteTransitGatewayVpcAttachment`, `ModifyVpnConnection`, `ModifyVpnTunnelOptions`, `AuthorizeSecurityGroupIngress`, `AuthorizeSecurityGroupEgress`, `RevokeSecurityGroupIngress`, `RevokeSecurityGroupEgress`, `ModifyVpcEndpoint`, `DeleteVpcEndpoints`, `CreateNetworkAclEntry`, `ReplaceNetworkAclEntry`, `DeleteNetworkAclEntry`. If the tool cannot call CloudTrail, say "change history not read" and ask for it; do not infer "no change".

**Reference:** [concept](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html); CLI: [lookup-events](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/lookup-events.html)

| Read the result | Meaning |
|---|---|
| A matching event shortly before the first report | Likely change-induced: `Customer_Side`, include the event in the issue |
| More than 50 events in the window | The list is cut at 50: narrow the window or use `check_sg_change_history` for one event name |
| No matching event | Not change-induced as far as this account shows; the change may be on the SAP side or on-premises |

### `check_sg_change_history`
**Why:** security group drift. A rule removed or narrowed on the source or endpoint security group stops one SAP port while the others keep working. Search CloudTrail by the security group id, then by event name, and match the time with the first `REJECT` for the port.

```
aws cloudtrail lookup-events --region <REGION> --lookup-attributes AttributeKey=ResourceName,AttributeValue=<SG_ID> --start-time <START_UTC> --end-time <END_UTC> --max-items 50 --query 'Events[].{Time:EventTime,Name:EventName,User:Username}'
aws cloudtrail lookup-events --region <REGION> --lookup-attributes AttributeKey=EventName,AttributeValue=RevokeSecurityGroupIngress --start-time <START_UTC> --end-time <END_UTC> --max-items 50 --query 'Events[].{Time:EventTime,User:Username,Resources:Resources[].ResourceName}'
```

Run the second call once for each event name that can narrow a rule: `RevokeSecurityGroupIngress`, `RevokeSecurityGroupEgress`, `ModifySecurityGroupRules`, `ReplaceNetworkAclEntry`, `CreateNetworkAclEntry`, `DeleteNetworkAclEntry`. To see which ports an event removed, read only `requestParameters` from that event's `CloudTrailEvent` field. Do not print `accessKeyId`, `sourceIPAddress`, `userAgent` or any session detail from it. `lookup-events` holds 90 days of management events for the Region.

**Reference:** [concept](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/view-cloudtrail-events.html), [security group rules](https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html); CLI: [lookup-events](https://docs.aws.amazon.com/cli/latest/reference/cloudtrail/lookup-events.html)

| Read the result | Meaning |
|---|---|
| A revoke or modify event on the source or endpoint security group, the removed rule covers the failing port, and the first `REJECT` for that port follows it | Confirmed drift: `Customer_Side`, with the event time, the user and the rule. Owner: the security group owner restores the rule through change control |
| An event on the group, but the removed rule is for another port | Not the cause. Say so and keep looking |
| No event, and the current rule does not cover the port | The rule never existed or was changed before the window. Widen the window once, then report it as a missing rule |
| No event, and the current rule covers the port | The customer security group is not the cause. Look at network ACLs, then behind the line |

### `check_health_events`
**Why:** rules out an AWS service event in the Region. The AWS Health API needs a Business or higher support plan.

```
aws health describe-events --region us-east-1 --filter eventTypeCategories=issue,eventStatusCodes=open,regions=<REGION> --query 'events[].{Arn:arn,Service:service,Type:eventTypeCode,Region:region,Start:startTime,Status:statusCode}'
```

**Reference:** [concept](https://docs.aws.amazon.com/health/latest/ug/aws-health-api.html); CLI: [describe-events](https://docs.aws.amazon.com/cli/latest/reference/health/describe-events.html)

| Read the result | Meaning |
|---|---|
| An open event for VPC, EC2, Direct Connect or Site-to-Site VPN in the Region | `AWS_Side` candidate: quote the event, and check whether it covers your resource |
| No open event | AWS Health shows nothing; it does not prove AWS is healthy |
| `SubscriptionRequiredException` | Not checked: the support plan does not include the API |

---

## Cross-Region, IPv6 and packet size

### `check_tgw_peering`
**Why:** when the source and RISE are in different Regions, traffic crosses a Transit Gateway peering attachment, an inter-Region VPC peering, or cross-Region PrivateLink. Transit Gateway peering between two transit gateways uses static routes, so each hub needs its own route to the far side. The path has a route table per hub in each direction, in two Regions.

```
aws ec2 describe-transit-gateway-peering-attachments --region <REGION> --query 'TransitGatewayPeeringAttachments[].{Id:TransitGatewayAttachmentId,State:State,Message:Status.Message,ReqTgw:RequesterTgwInfo.TransitGatewayId,ReqOwner:RequesterTgwInfo.OwnerId,ReqRegion:RequesterTgwInfo.Region,AccTgw:AccepterTgwInfo.TransitGatewayId,AccOwner:AccepterTgwInfo.OwnerId,AccRegion:AccepterTgwInfo.Region}'
aws ec2 search-transit-gateway-routes --region <REGION> --transit-gateway-route-table-id <TGW_RT_ID> --filters Name=attachment.resource-type,Values=peering --query 'Routes[].{Cidr:DestinationCidrBlock,Type:Type,State:State,Attachment:TransitGatewayAttachments[0].TransitGatewayAttachmentId}'
aws ec2 describe-vpc-peering-connections --region <REGION> --query 'VpcPeeringConnections[].{Id:VpcPeeringConnectionId,Status:Status.Code,ReqRegion:RequesterVpcInfo.Region,AccRegion:AccepterVpcInfo.Region,ReqCidr:RequesterVpcInfo.CidrBlock,AccCidr:AccepterVpcInfo.CidrBlock}'
```

Run the second call in both Regions, each with its own `--region` and the route table id from the map, and read `check_tgw_routes` on the peer hub too. For cross-Region PrivateLink, `check_endpoint_or_peering` shows `ServiceRegion`.

**Reference:** [Transit Gateway peering](https://docs.aws.amazon.com/vpc/latest/tgw/tgw-peering.html), [VPC peering](https://docs.aws.amazon.com/vpc/latest/peering/what-is-vpc-peering.html); CLI: [describe-transit-gateway-peering-attachments](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-transit-gateway-peering-attachments.html), [search-transit-gateway-routes](https://docs.aws.amazon.com/cli/latest/reference/ec2/search-transit-gateway-routes.html)

| Read the result | Meaning |
|---|---|
| Peering `available`, a static route to the far-side CIDR on each hub, both `active` | Pass for the peering hop |
| Peering `pendingAcceptance` | Waiting for the accepter (SAP, if it is SAP's hub): a request, not a fault |
| The route exists on one hub only | HIGH: traffic goes out and nothing returns. Name the hub and the table that lacks it |
| A new VPC CIDR is in the local table but not in the peer hub's table | HIGH: the usual cause when a new VPC in another Region cannot reach RISE. Owner: the peer hub's owner |
| Routes are `blackhole` | CRITICAL: the peering attachment was deleted or is not `available` |
| Inter-Region path | INFO: compare connect times only with a baseline from the same pair of Regions. Distance between Regions adds time |

### `check_ipv6`
**Why:** SAP RISE connectivity is normally IPv4; confirm with SAP. A dual-stack client can try IPv6 first, and an IPv6-only subnet cannot reach an IPv4-only service without DNS64 and NAT64. IPv6 has its own routes, security group rules, network ACL entries and attachment option, so an IPv4 check that passes says nothing about IPv6. The Networking specialist does not cover IPv6 during preview.

```
aws ec2 describe-vpcs --region <REGION> --vpc-ids <VPC_ID> --query 'Vpcs[].{Id:VpcId,Ipv6:Ipv6CidrBlockAssociationSet[].{Cidr:Ipv6CidrBlock,State:Ipv6CidrBlockState.State}}'
aws ec2 describe-subnets --region <REGION> --filters Name=vpc-id,Values=<VPC_ID> --query 'Subnets[].{Id:SubnetId,ZoneId:AvailabilityZoneId,V4:CidrBlock,V6:Ipv6CidrBlockAssociationSet[].Ipv6CidrBlock,Ipv6Only:Ipv6Native,Dns64:EnableDns64}'
aws ec2 describe-transit-gateway-vpc-attachments --region <REGION> --filters Name=transit-gateway-id,Values=<TGW_ID> --query 'TransitGatewayVpcAttachments[].{Id:TransitGatewayAttachmentId,Vpc:VpcId,Ipv6:Options.Ipv6Support,Appliance:Options.ApplianceModeSupport,Subnets:SubnetIds}'
aws ec2 describe-route-tables --region <REGION> --filters Name=vpc-id,Values=<VPC_ID> --query 'RouteTables[].{Id:RouteTableId,Subnets:Associations[].SubnetId,V6Routes:Routes[?DestinationIpv6CidrBlock].{Dst:DestinationIpv6CidrBlock,Target:TransitGatewayId||EgressOnlyInternetGatewayId||GatewayId||NatGatewayId,State:State}}'
```

Read `check_security_groups` and `check_network_acls` again for `Ipv6Ranges` and `Ipv6CidrBlock` entries. `probe_dns_resolve` prints every address the name resolves to, IPv6 included.

**Reference:** [IPv6 in a VPC](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-migrate-ipv6.html), [DNS64 and NAT64](https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateway-nat64-dns64.html); CLI: [describe-subnets](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-subnets.html), [describe-transit-gateway-vpc-attachments](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-transit-gateway-vpc-attachments.html)

| Read the result | Meaning |
|---|---|
| No IPv6 block on the source VPC | Not applicable: INFO |
| Dual-stack source, the RISE name resolves to IPv4 only | Clients use IPv4: pass. IPv6 is not on the RISE path |
| Dual-stack source, the RISE name also resolves to an IPv6 address | Ask SAP whether RISE serves IPv6. If it does not, clients try IPv6, wait, then fall back: slow first connects. If it does, the IPv6 route, `Ipv6Support` on the attachment and the IPv6 rules must all exist |
| IPv6-only subnet (`Ipv6Only` true) and `Dns64` false, or no NAT64 route | HIGH: the subnet cannot reach an IPv4-only RISE. Owner: customer network team |
| IPv6 route to the RISE prefix but `Ipv6Support` `disable` on the attachment | HIGH: IPv6 traffic is dropped at the Transit Gateway |
| Security group or network ACL allows the SAP ports for IPv4 only, and clients use IPv6 | HIGH for those clients |

### `check_path_mtu_config`
**Why:** packets larger than the smallest MTU on the path are dropped when Path MTU Discovery does not work. The symptom: connects and logons work, while large transfers, reports, file uploads or TLS handshakes with large certificates hang. This check takes the MTU of each segment from the other checks and finds the smallest.

| Segment | MTU (bytes) | Path MTU Discovery |
|---|---|---|
| Inside a VPC | 9001 on current instance types | Yes |
| Transit Gateway between VPC, Direct Connect, Connect and peering attachments | 8500 | Generated for traffic entering on VPC and Connect attachments; not on VPN, Direct Connect or peering attachments |
| Site-to-Site VPN | 1446, MSS 1406 (less with some algorithms) | Not supported |
| Direct Connect private virtual interface | 1500 or 9001 | Depends on the routers |
| Direct Connect transit virtual interface | 1500 or 8500 | Depends on the routers |
| Inter-Region VPC peering | 8500 | |
| Between Regions without a Transit Gateway; internet gateway | 1500 | |

The Transit Gateway clamps the TCP MSS on every packet, so TCP that crosses a Transit Gateway usually avoids a black hole in the AWS part. The remaining risk is the on-premises device (MSS clamping on the VPN, router MTU on Direct Connect) and paths without a Transit Gateway. Read:
- `Mtu` and `Jumbo` from `check_direct_connect`;
- whether a VPN is on the path, from `check_vpn_state`;
- whether the source subnet network ACL allows inbound ICMP (protocol `1`), from `check_network_acls`. A deny drops the "fragmentation needed" message;
- the interface MTU and the ICMP results from `probe_host_network` and `probe_path_mtu`, with approval.

**Reference:** [EC2 network MTU](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html), [Transit Gateway MTU](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html#mtu-quotas), [VPN MTU](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html#vpn-quotas-mtu), [Direct Connect MTU](https://docs.aws.amazon.com/directconnect/latest/UserGuide/set-jumbo-frames-vif.html)

| Read the result | Meaning |
|---|---|
| Every segment at 1500 or more, and the host sends no more than the smallest | Pass |
| A VPN on the path and the on-premises device does not clamp MSS to 1406 or less (ask the device owner) | HIGH: large packets from the site can be dropped. Owner: on-premises network team |
| Direct Connect virtual interface at 8500 or 9001 and the on-premises router at 1500 | HIGH: jumbo frames are dropped at the router. Owner: on-premises network team |
| Source network ACL denies inbound ICMP | MEDIUM: Path MTU Discovery replies are dropped |
| Connects work, `probe_tls_handshake` stalls after the TCP connect, and `probe_path_mtu` shows large packets failing where small ones pass | Likely MTU black hole on that path. Hand packet-level confirmation to `network-log-analyzer` |

---

## Load balancer in front of RISE

### `check_load_balancer`
**Why:** some customers publish Fiori or web services through their own Application Load Balancer, with IP targets that are the RISE front door, reached over the Transit Gateway, peering or an endpoint. A 504 Gateway Timeout or unhealthy targets can come from the customer load balancer, the path, or behind the line. Only the customer half is visible. The load balancer ARN comes from the map.

```
aws elbv2 describe-load-balancers --region <REGION> --load-balancer-arns <LB_ARN> --query 'LoadBalancers[].{Name:LoadBalancerName,Type:Type,Scheme:Scheme,State:State.Code,Vpc:VpcId,Zones:AvailabilityZones[].ZoneName,Sgs:SecurityGroups}'
aws elbv2 describe-target-groups --region <REGION> --load-balancer-arn <LB_ARN> --query 'TargetGroups[].{Arn:TargetGroupArn,Proto:Protocol,Port:Port,TargetType:TargetType,HcProto:HealthCheckProtocol,HcPort:HealthCheckPort,HcPath:HealthCheckPath,HcTimeout:HealthCheckTimeoutSeconds,HcInterval:HealthCheckIntervalSeconds,Matcher:Matcher.HttpCode}'
aws elbv2 describe-target-health --region <REGION> --target-group-arn <TG_ARN> --query 'TargetHealthDescriptions[].{Target:Target.Id,Port:Target.Port,Zone:Target.AvailabilityZone,State:TargetHealth.State,Reason:TargetHealth.Reason,Detail:TargetHealth.Description}'
aws elbv2 describe-load-balancer-attributes --region <REGION> --load-balancer-arn <LB_ARN> --query 'Attributes[?Key==`idle_timeout.timeout_seconds` || Key==`access_logs.s3.enabled`]'
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/ApplicationELB --metric-name HTTPCode_ELB_504_Count --dimensions Name=LoadBalancer,Value=<LB_DIMENSION> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/ApplicationELB --metric-name TargetConnectionErrorCount --dimensions Name=LoadBalancer,Value=<LB_DIMENSION> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/ApplicationELB --metric-name TargetResponseTime --dimensions Name=LoadBalancer,Value=<LB_DIMENSION> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Average Maximum
```

`<LB_DIMENSION>` is the part of the load balancer ARN after `loadbalancer/`, for example `app/<name>/<id>`. Then read the load balancer security group with `check_security_groups`: its egress must allow the target port and the health check port to the RISE CIDR.

**Reference:** [target health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html), [troubleshooting, HTTP 504](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-troubleshooting.html), [ALB metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-cloudwatch-metrics.html); CLI: [describe-target-health](https://docs.aws.amazon.com/cli/latest/reference/elbv2/describe-target-health.html)

| Read the result | Meaning |
|---|---|
| Targets `healthy`, no 504 in the window | Pass |
| `Target.Timeout`, and the load balancer security group egress lacks the health check port (for example 44300) to the RISE CIDR | `Customer_Side`: the health check never leaves. Owner: customer |
| `Target.Timeout`, and egress and routes from the load balancer subnets are clean | Likely `SAP_Side` by elimination: the RISE security group may not allow the load balancer subnet CIDRs. SAP request with those CIDRs and the port |
| `Target.ResponseCodeMismatch` | The SAP web server answered with another code. The health check path (for example `/sap/public/ping`) may be inactive in SAP, or the matcher is wrong. Matcher: customer. ICF service: SAP |
| `TargetConnectionErrorCount` above 0 together with 504s | The load balancer cannot open a connection to the target: path or filtering, as for `Target.Timeout` |
| 504s with `TargetResponseTime` close to the idle timeout, targets healthy | The SAP side answers too slowly: `Application_Layer`. Hand the times to the Basis skill or SAP |
| Load balancer or targets in one zone | MEDIUM: no zone redundancy |

---

## Placement and capacity

### `check_zone_placement`
**Why:** a hop between Availability Zones adds time to every round trip, which matters for chatty SAP traffic (RFC, SQL, interfaces) from customer hosts to RISE. Compare **zone IDs**, not zone names: the same name maps to different zones in different accounts, and RISE is another account.

```
aws ec2 describe-instances --region <REGION> --instance-ids <SOURCE_INSTANCE_ID> --query 'Reservations[].Instances[].{Id:InstanceId,Type:InstanceType,Zone:Placement.AvailabilityZone,PlacementGroup:Placement.GroupName,Subnet:SubnetId}'
aws ec2 describe-subnets --region <REGION> --subnet-ids <SUBNET_ID> --query 'Subnets[].{Id:SubnetId,Zone:AvailabilityZone,ZoneId:AvailabilityZoneId}'
aws ec2 describe-network-interfaces --region <REGION> --network-interface-ids <ENDPOINT_ENI_ID> --query 'NetworkInterfaces[].{Id:NetworkInterfaceId,Zone:AvailabilityZone,Subnet:SubnetId}'
aws ec2 describe-vpc-endpoints --region <REGION> --vpc-endpoint-ids <VPC_ENDPOINT_ID> --query 'VpcEndpoints[].DnsEntries[].DnsName'
aws ec2 describe-instance-types --region <REGION> --instance-types <INSTANCE_TYPE> --query 'InstanceTypes[].{Type:InstanceType,Perf:NetworkInfo.NetworkPerformance,BaselineGbps:NetworkInfo.NetworkCards[0].BaselineBandwidthInGbps,PeakGbps:NetworkInfo.NetworkCards[0].PeakBandwidthInGbps}'
```

Map each subnet to its zone ID with `describe-subnets`. For the Transit Gateway model, take the attachment subnets from the `describe-transit-gateway-vpc-attachments` call in `check_ipv6` and map them too.

**Reference:** [zone IDs](https://docs.aws.amazon.com/ram/latest/userguide/working-with-az-ids.html), [instance network bandwidth](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-network-bandwidth.html); CLI: [describe-subnets](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-subnets.html), [describe-instance-types](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-instance-types.html)

| Read the result | Meaning |
|---|---|
| Source and its endpoint network interface or attachment subnet in the same zone ID | Pass for the customer half |
| No attachment subnet in the source's zone ID | MEDIUM: traffic crosses zones before it reaches the Transit Gateway. Owner: customer |
| A latency-sensitive interface host uses the Regional endpoint DNS name | INFO: the name can return an address in another zone. The zonal name keeps the host in its zone, at the cost of zone failover |
| The RISE application servers may be in another zone ID than the customer host | Not visible from the customer side. Ask SAP for the zone ID of the RISE front door and application servers |
| `BaselineGbps` close to the measured peak from `check_capacity_trend` | The instance, not the network, limits throughput |

Latency between the RISE application servers and HANA is inside RISE, and only SAP can measure it, for example with `niping` (SAP Note 500235). SAP Note 1100926 gives the reference values for application-to-database round trips; the commonly used values are 0.3 ms or less as good and above 0.7 ms as below average. Ask SAP for the measurement and compare it with the note.

### `check_capacity_trend`
**Why:** a link close to its limit drops or queues traffic at month-end, quarter-end or year-end batch peaks. Read 60 days of hourly data for each link on the RISE path, then forecast with `capacity-forecast.md`. 60 days at a 3600-second period is 1,440 data points, the most one call returns.

```
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name BytesOut --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<TGW_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name BytesIn --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<TGW_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/TransitGateway --metric-name PacketsOut --dimensions Name=TransitGateway,Value=<TGW_ID> Name=TransitGatewayAttachment,Value=<TGW_ATTACHMENT_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/VPN --metric-name TunnelDataOut --dimensions Name=VpnId,Value=<VPN_ID> Name=TunnelIpAddress,Value=<TUNNEL_OUTSIDE_IP> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/VPN --metric-name TunnelDataIn --dimensions Name=VpnId,Value=<VPN_ID> Name=TunnelIpAddress,Value=<TUNNEL_OUTSIDE_IP> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/DX --metric-name ConnectionBpsEgress --dimensions Name=ConnectionId,Value=<DX_CONNECTION_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Maximum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/DX --metric-name ConnectionBpsIngress --dimensions Name=ConnectionId,Value=<DX_CONNECTION_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Maximum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/NATGateway --metric-name BytesOutToDestination --dimensions Name=NatGatewayId,Value=<NAT_GATEWAY_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/EC2 --metric-name NetworkOut --dimensions Name=InstanceId,Value=<SOURCE_INSTANCE_ID> --start-time <START_UTC> --end-time <END_UTC> --period 3600 --statistics Sum
```

Read only the links in the map that carry RISE traffic. A NAT gateway is on the path only when SAP integrations leave through it; skip it otherwise. Run each VPN metric once per tunnel outside IP. Compare with these limits:

| Link | Limit |
|---|---|
| Transit Gateway VPC, Direct Connect gateway or peering attachment | Up to 100 Gbps per direction per Availability Zone |
| Site-to-Site VPN standard tunnel | Up to 1.25 Gbps and 140,000 packets per second per tunnel; more only with ECMP over BGP across tunnels |
| Site-to-Site VPN large bandwidth tunnel | Up to 5 Gbps per tunnel |
| Direct Connect connection | The `Bandwidth` from `check_direct_connect` |
| EC2 instance | `BaselineGbps` from `check_zone_placement` |

**Reference:** [Transit Gateway metrics](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-cloudwatch-metrics.html), [VPN metrics](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html), [Direct Connect metrics](https://docs.aws.amazon.com/directconnect/latest/UserGuide/monitoring-cloudwatch.html), [NAT gateway metrics](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway-cloudwatch.html), [Transit Gateway quotas](https://docs.aws.amazon.com/vpc/latest/tgw/transit-gateway-quotas.html), [VPN quotas](https://docs.aws.amazon.com/vpn/latest/s2svpn/vpn-limits.html)

| Read the result | Meaning |
|---|---|
| Fewer than 14 days of data points | Not enough history to forecast: report the current and peak throughput and the headroom only |
| Peak utilisation under 50% and flat | Pass |
| Peak utilisation at or above 80% of the limit now, or forecast to reach it within the horizon (default 30 days) | HIGH: plan capacity before the next peak. Owner: customer network team |
| One VPN tunnel near 1.25 Gbps while the other carries little | One tunnel takes the load: static routing or no ECMP. More tunnels or Direct Connect is the owner's decision |

---

## Path analysis and the customer gateway

### `check_reachability_results`
**Why:** VPC Reachability Analyzer explains why a path is blocked and names the first blocking component. Creating a path and an analysis creates resources, so the agent never starts one (the Networking specialist verifies paths instead). If the customer's network team has already run one, the agent reads its result.

```
aws ec2 describe-network-insights-paths --region <REGION> --query 'NetworkInsightsPaths[].{Id:NetworkInsightsPathId,Source:Source,SourceIp:SourceIp,Destination:Destination,DestinationIp:DestinationIp,Port:DestinationPort,Created:CreatedDate}'
aws ec2 describe-network-insights-analyses --region <REGION> --network-insights-path-id <NETWORK_INSIGHTS_PATH_ID> --query 'NetworkInsightsAnalyses[].{Id:NetworkInsightsAnalysisId,Status:Status,Found:NetworkPathFound,Started:StartDate,Explanation:Explanations[0].{Code:ExplanationCode,Component:Component.Id}}'
```

**Reference:** [Reachability Analyzer](https://docs.aws.amazon.com/vpc/latest/reachability/what-is-reachability-analyzer.html), [explanation codes](https://docs.aws.amazon.com/vpc/latest/reachability/explanation-codes.html); CLI: [describe-network-insights-analyses](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-network-insights-analyses.html)

| Read the result | Meaning |
|---|---|
| `Found` true, analysis after the incident start | The network path to the analysed destination exists at that time. It ends at the connection point: it does not prove the path inside RISE |
| `Found` false | The first explanation names the blocking component and its code (for example a missing route, security group rule or network ACL rule). Read that resource with its check and compare |
| Analysis older than the incident, or a different source, destination or port | Context only: say how it differs |
| No analysis | Not checked. If the owner wants one, describe in words the source, destination and port to analyse; the agent does not create it |

### `check_gateway_instance`
**Why:** when the customer gateway device is a software router on EC2 (strongSwan, FRR or a vendor appliance), a throttled or overloaded instance adds delay or drops on the VPN segment. Read only the instance metrics; the agent never runs a command on the gateway.

```
aws ec2 describe-instances --region <REGION> --instance-ids <GATEWAY_INSTANCE_ID> --query 'Reservations[].Instances[].{Id:InstanceId,Type:InstanceType,State:State.Name,SrcDstCheck:SourceDestCheck}'
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/EC2 --metric-name CPUUtilization --dimensions Name=InstanceId,Value=<GATEWAY_INSTANCE_ID> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Average Maximum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/EC2 --metric-name CPUCreditBalance --dimensions Name=InstanceId,Value=<GATEWAY_INSTANCE_ID> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Minimum
aws cloudwatch get-metric-statistics --region <REGION> --namespace AWS/EC2 --metric-name NetworkPacketsOut --dimensions Name=InstanceId,Value=<GATEWAY_INSTANCE_ID> --start-time <START_UTC> --end-time <END_UTC> --period 300 --statistics Sum
```

**Reference:** [burstable instances](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances.html), [EC2 metrics](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/viewing_metrics_with_cloudwatch.html)

| Read the result | Meaning |
|---|---|
| CPU normal, credits not at 0 | The gateway instance is not throttled. Remaining suspects on the VPN segment are its software (ask the owner), the VPN connection and the AWS tunnel endpoints |
| `CPUCreditBalance` at or near 0 on a burstable type, or CPU at 100% | The gateway instance is throttled: `Customer_Side`, on-premises or gateway owner. The fix (right-size, or a non-burstable type) is described in words |
| `SrcDstCheck` true | HIGH: a routing instance needs source and destination check off |
| Not a gateway on EC2 | Not applicable: the device is on premises. Ask the owner for its CPU, queue and tunnel state |

The owner's confirming checks on a Linux software gateway are read-only commands they run themselves through Session Manager, for example the queue disciplines on the tunnel interfaces (an unexpected delay or shaping rule there confirms the gateway segment) and the IPsec and BGP status of the router software. Describe them; do not run them.
