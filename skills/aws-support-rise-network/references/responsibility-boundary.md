# Responsibility boundary

Read this to decide who owns a finding, what the agent can see, and what only SAP can do.

## 1. The line

SAP RISE runs the SAP system in an AWS account and VPC that SAP manages. The customer never has access to it. The two sides meet at one **connection point**, which depends on the model:

| Model | Connection point (last thing the customer owns) | Behind the line (SAP) |
|---|---|---|
| PrivateLink | The interface VPC endpoint and its network interfaces in the customer VPC | The endpoint service, its load balancer, targets, security groups, SAP hosts |
| VPC peering | The customer side of the peering connection and the customer route tables | The accepter VPC, its route tables, security groups, SAP hosts |
| Transit Gateway | The customer VPC attachment, the Transit Gateway route tables the customer owns, and the attachment toward RISE | The RISE VPC, its route tables and security groups, the load balancer, the SAP hosts |

Anything behind the line is "not available from customer side". Report it that way, list it as a question for SAP, and do not retry with another role or account.

## 2. Who owns what

| Area | Customer | SAP (ECS) | AWS |
|---|---|---|---|
| Customer VPCs, subnets, route tables, security groups, network ACLs | Owns and changes | none | none |
| CIDR allocation for the customer | Owns; must not overlap the RISE CIDR for peering or Transit Gateway | Assigns the RISE CIDR and tells the customer | none |
| Customer Transit Gateway, attachments, route tables | Owns | Accepts or creates its side of a shared or peered attachment | Runs the service |
| Endpoint, peering connection (customer side) | Creates and configures | Accepts, publishes the service name, adds reverse routes | none |
| Security groups and network ACLs in the RISE VPC | **No access** | Owns; opens ports for customer source CIDRs after a request | none |
| DNS: customer resolver rules and endpoints | Owns | Provides the RISE zone name and resolver addresses | none |
| On-premises router, firewall and customer gateway device | Owns | none | none |
| Site-to-Site VPN tunnel endpoints on the AWS side | Cannot change | none | Owns |
| Direct Connect colocation, carrier, AWS edge | Carrier and customer router | none | AWS owns the edge |
| SAP application, HANA, message server, gateway, web dispatcher | Customer owns the business use | Owns the platform | none |

## 3. Requests only SAP can action

The customer cannot do these. They are tickets to SAP (see `raise-issues.md`):

1. Tell the customer the RISE CIDR, the endpoint service name, the RISE DNS zone and resolver addresses, the application host names and the instance numbers (port list).
2. Accept the customer's endpoint connection, peering request or Transit Gateway attachment, or create their side of a shared Transit Gateway or a Transit Gateway peering.
3. Add the return routes on the SAP side.
4. Open or change security groups and network ACLs in the RISE VPC for the customer source CIDRs and ports.
5. Create an endpoint toward a customer endpoint service for reverse traffic (RISE to customer).
6. Forward a customer DNS zone from the RISE resolvers.
7. Confirm health of the SAP load balancer targets, the SAP hosts and the services behind the line, and any change window on their side.

## 4. SAP port plan (typical, confirm with SAP)

`<NN>` is the SAP instance number. SAP provides the instance numbers; use the ones in the map.

| Service | Port pattern | Example (NN = 00) | Direction |
|---|---|---|---|
| SAP GUI (dispatcher) | 32`<NN>` | 3200 | customer to RISE |
| Message server (logon groups) | 36`<NN>` | 3600 | customer to RISE |
| Gateway (RFC) | 33`<NN>` | 3300 | both |
| Gateway, secured | 48`<NN>` | 4800 | both |
| HANA SQL (tenant) | 3`<NN>`15 | 30015 | customer to RISE |
| HANA SQL (system database) | 3`<NN>`13 | 30013 | customer to RISE |
| HTTP (ICM, Fiori) | 80`<NN>` | 8000 | customer to RISE |
| HTTPS (ICM, Fiori) | 443`<NN>` | 44300 | customer to RISE |
| Web Dispatcher | 80xx and 443xx | 8080, 44380 | customer to RISE |
| DNS | 53, TCP and UDP | 53 | both |
| Other integration | as agreed | | as agreed |

The plan above is a reference pattern. SAP's onboarding document for the tenant is authoritative. If the map has a port list from SAP, use that and ignore this table. Reverse traffic (RISE to customer, for example RFC callbacks) needs a reverse endpoint service or routing plus an opening on the SAP side.

## 5. What the customer side can and cannot prove

| Question | From the customer side |
|---|---|
| Does my route table send RISE traffic to the connection point? | Yes: `check_vpc_routes`, `check_tgw_routes` |
| Is the connection point up and accepted? | Yes: `check_tgw_inventory`, `check_endpoint_or_peering` |
| Do my security groups and ACLs allow the ports? | Yes: `check_security_groups`, `check_network_acls` |
| Does a name resolve from my host? | Yes: `probe_dns_resolve` |
| Does a connect to the RISE name and port succeed, and how fast? | Yes, with approval: `probe_tcp_connect` |
| Do large packets pass, and how long does the TLS handshake take? | Yes, with approval: `probe_path_mtu` (if the target answers ICMP), `probe_tls_handshake` |
| Which zone are the RISE servers in, and how fast is RISE application to HANA? | **No.** Ask SAP for the zone IDs and a `niping` measurement |
| Does the RISE security group allow my source? | **No.** Ask SAP |
| Are the SAP load balancer targets healthy? | **No.** Ask SAP |
| Is a SAP service running behind the line? | **No.** Ask SAP, or use the Basis skill if the customer has access to the SAP hosts |
| Why does only one SAP port fail on all my sources? | Not provable from here. Likely behind the line; send the evidence pack |

## 6. Demarcation of evidence

A finding goes to one owner:
- It is `Customer_Side` only if a customer-owned resource shows the fault, or the evidence proves the traffic did not leave the customer's network.
- It is `AWS_Side` only if an AWS service event or an AWS-owned endpoint is shown to be the cause (for example an open AWS Health event, or a tunnel that is down with the customer device healthy).
- It is `SAP_Side` only by elimination, with every customer-side condition checked and clean, and it stays labelled "by elimination" until SAP confirms.
- Otherwise it is `Indeterminate`, and the answer names the checks still to run.
