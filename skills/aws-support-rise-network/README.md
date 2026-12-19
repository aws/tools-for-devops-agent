# SAP RISE Network Assessment and Triage

> **Note:** This skill is sample code. It isn't intended for production use without additional review and testing. Validate it in a non-production environment first.

## Purpose

Read-only assessment, triage and escalation of the AWS network between a customer and SAP RISE, for AWS Ops Agent (formerly AWS DevOps Agent). RISE runs in an SAP-managed account. The customer owns the network up to one connection point (a Transit Gateway attachment, a VPC endpoint or a VPC peering connection). The skill reads the customer's own accounts, finds problems on the customer side, shows when the evidence points at the SAP side, and prepares the issue for the right owner. It never changes a network, never writes the change command, and never touches the RISE account.

It answers verdict first, with resource ids, Regions and UTC times, and it separates confirmed facts from inferences. It hands path verification, security and resiliency questions to the **Ops Agent Networking specialist** when that specialist is active in the Agent Space, and merges its answer with its own reads.

## Key Capabilities

| Area | What it covers |
|---|---|
| Assessment | Readiness for a new or changed link: CIDR overlap, connection point state, forward and return routes, segmentation, security groups and ACLs, DNS, VPN and Direct Connect redundancy, zones, flow logs, alarms, cross-Region routes, IPv6, packet size, load balancer, capacity |
| Health scorecard | Pass, warn or fail per area (connection point, routing, filtering, DNS, hybrid link, latency, capacity, observability) with accepted and rejected flows per SAP port |
| Stability and resiliency | Tunnel and BGP timeline from VPN tunnel logs with CloudTrail changes in every account; a pass or fail resiliency audit (tunnel redundancy, BGP, multi-AZ, blackhole routes, overlaps, Direct Connect, appliance mode, alarms); baseline capture |
| Network design | Segmented Transit Gateway hub, PrivateLink, peering, cross-VPC, cross-Region and on-premises patterns, name resolution, hybrid link design, MTU, IPv6, zone placement, capacity, and the check that proves each choice |
| Triage | A decision table that assigns the fault to `Customer_Side`, `AWS_Side`, `SAP_Side` (by elimination), `Application_Layer` or `Indeterminate`, using route tables, VPN state, Transit Gateway metrics and Transit Gateway Flow Logs (no-route and blackhole loss, forward-only flows) |
| Scenario playbooks | 504 from a load balancer in front of RISE, security group drift on one SAP port, large transfers that hang (MTU), slow HTTPS with SAP GUI fine (TLS), slow first connects from dual-stack clients (IPv6), a new VPC in another Region, Direct Connect resilience and failover, cross-zone latency |
| Latency | Attribution of added connect time to one path segment, using probes, a baseline and elimination; TLS and server time split for HTTPS ports |
| Capacity forecast | Up to 60 days of hourly CloudWatch data per link, a straight-line trend over a horizon of up to 30 days, confidence from history length and missing data, headroom, the 80% crossing, and whether the backup path carries the peak |
| Raising issues | An evidence pack for SAP, a case draft for AWS Support, a change request in words for the customer network team, and a hand-off to the Basis and HANA skills |
| Networking specialist | Seven hand-off points with question templates, rules to merge the answer, and a fallback when it is not active |

37 checks: 30 AWS-side read-only checks in `references/check-aws-side.md` and 7 optional host probes in `references/check-host-probes.md` (5 for Linux, 2 for Windows).

## When it loads

The skill loads when the network path between a customer network and SAP RISE is implicated. It does not load for an SAP application or HANA question with no network path in the failing chain, for self-managed SAP or general AWS networking without RISE, or for cost questions. In an investigation it commits to the most likely cause, records a Cause finding with a check-id, severity, owner and documentation source, and records what it could not read as a Gap finding.

## How it works

1. **Connection map.** The agent looks in memory for `understanding-agent-space-rise-network-<name>-map`. If it is missing, you upload the CSV template (below), or the agent discovers what it can from the AWS APIs and asks once for what only you or SAP know. It saves the confirmed map. The map holds names and ids only, never a key.
2. **Mode.** Assess, design, triage or raise, and a scenario playbook where one fits.
3. **Reads.** AWS-side checks run with the Agent Space role of the account that owns each resource. They need no approval.
4. **Specialist.** At fixed points the agent asks the Networking specialist a self-contained question and labels what it returns.
5. **Probes (optional).** Fixed scripts on an SSM-managed host: on Linux, name resolution, TCP connect time, packet size, TLS handshake time and host network allowances; on Windows, name resolution and TCP connect time. Each needs your approval.
6. **Verdict and pack.** Verdict, evidence, what was not checked, the next step and its owner, and the issue pack. A person submits it.

## Host probes need AWS Systems Manager

The agent says this every time it proposes a probe or reports one as not run:

> Host probes run through AWS Systems Manager Run Command. They need an EC2 instance managed by Systems Manager (SSM Agent running, `PingStatus` `Online`, an instance profile such as `AmazonSSMManagedInstanceCore`), directed actions in this Agent Space, and your approval for each run. Linux hosts get every probe; Windows hosts get the TCP connect and DNS probes only. The agent cannot run them on an on-premises host: a person at the site runs the same script there and pastes the output.

Without probes the skill still reads the AWS configuration and says "configuration reviewed, traffic not tested". Probes do not run in autonomous investigations.

## The Networking specialist

AWS Ops Agent for networking (preview) is a managed specialist. When it is active in the Agent Space, Ops Agent hands networking questions to it during chat and investigations. It verifies paths with automated reasoning, reads network security findings and recommends resiliency and monitoring improvements across the accounts and Regions in its network scope. It only reads.

A skill has no documented way to call it by name. This skill reaches it the way a user would, with a precise question in the same chat, and Ops Agent routes the question. If the specialist is not active, the skill runs its own checks and says that path verification was by inference. See `references/networking-specialist.md`. Preview availability, Regions and pricing can change: check the AWS documentation.

## Prerequisites

### In the Agent Space
- Agent type: **Chat tasks**.
- Secondary accounts added for each customer account that owns a network resource (the hub, the workload VPCs, the on-premises link).
- Directed actions enabled and an elevated role registered, only if you want the host probes.
- Optional: the Networking specialist added to the Agent Space (Capabilities, Specialists, Networking) with the Regions that hold the SAP workloads.

### IAM
Both roles are the customer's to grant. The skill grants nothing. Every action and the check that uses it is listed in `references/permissions.md`.

**Agent Space role, read-only, no approval.** The default Ops Agent access policy already covers most of this. Trim it to what you want the agent to read. If a call is denied the agent names the action and continues.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "NetworkReads",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVpcs", "ec2:DescribeVpcAttribute", "ec2:DescribeSubnets", "ec2:DescribeRouteTables",
        "ec2:DescribeSecurityGroups", "ec2:DescribeNetworkAcls", "ec2:DescribeNetworkInterfaces",
        "ec2:DescribeInstances", "ec2:DescribeInstanceTypes",
        "ec2:DescribeVpcEndpoints", "ec2:DescribeVpcPeeringConnections", "ec2:DescribeFlowLogs",
        "ec2:DescribeNetworkInsightsPaths", "ec2:DescribeNetworkInsightsAnalyses",
        "ec2:DescribeTransitGateways", "ec2:DescribeTransitGatewayAttachments",
        "ec2:DescribeTransitGatewayVpcAttachments", "ec2:DescribeTransitGatewayPeeringAttachments",
        "ec2:SearchTransitGatewayRoutes", "ec2:GetTransitGatewayRouteTableAssociations", "ec2:GetTransitGatewayRouteTablePropagations",
        "ec2:DescribeVpnConnections", "ec2:DescribeVpcBlockPublicAccessOptions", "ec2:DescribeVpcBlockPublicAccessExclusions",
        "directconnect:DescribeConnections", "directconnect:DescribeLags", "directconnect:DescribeVirtualInterfaces",
        "directconnect:DescribeDirectConnectGatewayAssociations", "directconnect:ListVirtualInterfaceTestHistory",
        "route53resolver:ListResolverEndpoints", "route53resolver:ListResolverRules", "route53resolver:ListResolverRuleAssociations",
        "elasticloadbalancing:DescribeLoadBalancers", "elasticloadbalancing:DescribeTargetGroups",
        "elasticloadbalancing:DescribeTargetHealth", "elasticloadbalancing:DescribeLoadBalancerAttributes",
        "cloudwatch:GetMetricStatistics", "cloudwatch:DescribeAlarms",
        "cloudtrail:LookupEvents",
        "logs:StartQuery", "logs:GetQueryResults", "logs:DescribeLogGroups",
        "ssm:DescribeInstanceInformation", "ssm:GetCommandInvocation", "ssm:ListCommandInvocations",
        "health:DescribeEvents"
      ],
      "Resource": "*"
    }
  ]
}
```

`ec2:DescribeVpnConnections` returns the VPN configuration, which includes pre-shared keys. The skill projects only the fields it needs and never prints the rest. If the agent role must not be able to read them, leave this action out: the VPN checks then report "not checked". Scope the `logs` actions to the flow log groups.

**Elevated role (directed actions, approval per call), only for the probes.** `AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. Scope the role to the probe hosts by tag, give it no other write permission, and rely on the approval card to review the exact script.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SendToTaggedSourceHosts",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": "arn:aws:ec2:*:*:instance/*",
      "Condition": {"StringEquals": {"ssm:resourceTag/<PROBE_TAG_KEY>": "<PROBE_TAG_VALUE>"}}
    },
    {
      "Sid": "ProbeDocuments",
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": ["arn:aws:ssm:*:*:document/AWS-RunShellScript", "arn:aws:ssm:*:*:document/AWS-RunPowerShellScript"]
    },
    {
      "Sid": "ReadResults",
      "Effect": "Allow",
      "Action": ["ssm:GetCommandInvocation", "ssm:ListCommandInvocations"],
      "Resource": "*"
    }
  ]
}
```

The trust policy of the elevated role must allow `sts:AssumeRole`, `sts:SetSourceIdentity` and `sts:TagSession` for the Ops Agent service principal with the confused-deputy conditions from the [Ops Agent security documentation](https://docs.aws.amazon.com/devopsagent/latest/userguide/aws-devops-agent-security-devops-agent-iam-permissions.html). Tag only the hosts you want to use as probe sources.

### On the probe hosts
A Linux or Windows EC2 instance on the path your users take, managed by Systems Manager, with outbound rules to the RISE name on the probed ports. Linux needs `bash`, `timeout`, `getent`, `curl`, `ping` and `ethtool`; Windows needs PowerShell 5.1 or later.

### Flow logs, CloudTrail and alarms
The data-plane checks and the scorecard need VPC Flow Logs in CloudWatch Logs on the source VPCs and, for drop and direction evidence, Transit Gateway Flow Logs. The stability check reads Site-to-Site VPN tunnel logs in CloudWatch Logs if they are turned on. Security group drift needs CloudTrail management events (on by default). Without them the skill says so and falls back to metrics and probes. The assessment reports their absence as a finding.

### From SAP
The RISE CIDR, endpoint service name, DNS zone and resolver addresses, host names, instance numbers and port list from the SAP onboarding document, the RISE Region, and the customer's ticket route to SAP. The skill does not guess them.

### First run and several RISE systems or sites
The agent keeps one connection map per environment in its memory. On a new Agent Space the memory is empty, so the first question starts with a short set-up:
1. Download the [CSV template](https://github.com/aws/tools-for-devops-agent/blob/main/skills/aws-support-rise-network/assets/rise-connection-map-template.csv) and fill in one row per path from one source network to one RISE system. Names and ids only: no passwords or keys. Several values in one cell are separated by `;`.
2. Attach the CSV to the chat, or paste its rows. The agent checks every cell, rejects any value that fails its rule, shows one summary table per map, cross-checks the connection point and test host in AWS, and asks once for your go-ahead.
3. It saves one memory per `map_name`. Later questions use that map.

The main columns:

| Column | Example | Meaning |
|---|---|---|
| `environment`, `map_name` | `prod`, `example-prod` | The map the row belongs to |
| `sap_sid`, `rise_fqdn`, `sap_instance_number`, `sap_ports`, `https_ports` | `ABC`, `sapabc.rise.example.com`, `00`, `3200;3300;3600;44300`, `44300` | The RISE system, from the SAP onboarding document |
| `connectivity_model`, `customer_region`, `rise_region` | `TransitGateway`, `eu-central-1`, `eu-central-1` | How and where the path runs |
| `customer_account_id`, `source_vpc_id`, `source_vpc_cidrs`, `source_subnet_ids` | `111122223333`, `vpc-0a1b2c3d4e5f60001`, `10.10.0.0/16` | The source network |
| `rise_cidr`, `tgw_*`, `vpc_endpoint_id`, `endpoint_service_name`, `vpc_peering_id` | `10.200.0.0/22`, `tgw-0a1b2c3d4e5f60021` | The connection point; fill the columns of your model |
| `vpn_connection_ids`, `dx_connection_ids`, `dx_vif_ids`, `dx_gateway_id`, `onprem_site_name`, `onprem_cidrs` | `vpn-0a1b2c3d4e5f60031`, `plant-1`, `192.168.10.0/24` | Hybrid links and sites |
| `dns_zone`, `dns_resolver_ips` | `rise.example.com`, `10.200.0.10;10.200.1.10` | Name resolution, from SAP |
| `load_balancer_arn` | | A customer load balancer in front of RISE, if any |
| `test_instance_id`, `comparison_instance_id` | `i-0123456789abcdef0` | SSM-managed Linux probe hosts |
| `flow_log_group`, `sap_ticket_route`, `baseline_tcp_ms`, `baseline_tls_ms`, `baseline_date`, `ip_version`, `notes` | `/vpc/flowlogs/sap-prod`, `4`, `12`, `2026-11-02`, `IPv4` | Evidence sources, escalation route and healthy-day baselines |

The full legend, with required columns, formats and where to find each value, is in `references/connection-map.md` section 3a.

## Limitations

- Customer accounts only. The skill cannot see inside RISE, and says "not available from customer side" for the RISE security groups, route tables, load balancer targets, zone placement and SAP hosts.
- `SAP_Side` is a conclusion by elimination. It needs every customer-side condition read and clean, and it stays unconfirmed until SAP confirms.
- The latency thresholds (50 ms floor, 1.2 ratio, 5000 ms timeout, 1000 ms gateway limit) and the 80% capacity threshold are conservative defaults, not AWS or SAP rules. Record a baseline per source, port and pair of Regions on a healthy day and give the agent your own limits; until then, a latency verdict is less certain and says so.
- Host probes need directed actions, an approval per host, and a host managed by Systems Manager. Windows hosts get only the TCP connect and DNS probes. Probes cannot run in autonomous investigations or on on-premises hosts.
- The MTU probe uses ICMP. If RISE does not answer ICMP, it is inconclusive and the skill relies on the configuration check and the TLS probe.
- The capacity forecast is a straight-line trend over up to 60 days of hourly data, for a horizon of up to 30 days. It needs at least 14 days of data, states its confidence, and does not know about planned projects or load tests unless you say.
- The Networking specialist is a preview feature, covers only the accounts and Regions in its scope, does not cover IPv6 or AWS Client VPN, and sees VPN and Direct Connect up to the AWS edge only. Hand-off depends on Ops Agent routing.
- AWS Client VPN paths are not covered.

## Agent Types

- **Chat tasks** (`CHAT`): assessments, scorecards, design review, triage with optional probes, capacity forecasts and issue packs.

## Uploading to AWS Ops Agent

**Option A: Import from GitHub.** With a GitHub connection configured in the Agent Space, go to Settings, Add Skill, Import from repository, and point to the `skills/aws-support-rise-network` directory.

**Option B: Upload a zip.** Build it so that `SKILL.md` sits at the root of the archive and leave out `README.md`, `CHANGELOG.md`, `.skilleval.yaml` and `evals/`:

```bash
cd skills/aws-support-rise-network && zip -r ../aws-support-rise-network.zip . -x 'README.md' 'CHANGELOG.md' '.skilleval.yaml' 'evals/*'
```

In the Ops Agent web app open Skills, Add skill, Upload skill, drag in the zip, select **Chat tasks**, and upload. Do not upload with `devops-agent skills upload-skill`: it creates a new asset on every run instead of a new version.

**Option C: Asset API.** Manage the skill with the Ops Agent Asset API and assign it to `CHAT`.

## How to use this skill

### Chat

- "Is our network ready for the RISE go-live? We use a Transit Gateway in our hub account."
- "Give me a health scorecard for our RISE connection."
- "Here is our RISE connection map CSV." (attach the filled template)
- "Nobody at plant 1 can reach SAP since 14:00 UTC. Where is the fault?"
- "Port 3300 fails from every VPC but 3200 works. Did someone change a security group?"
- "Our load balancer in front of Fiori returns 504."
- "Logons work from the plant, but large reports and uploads hang."
- "Fiori is slow but SAP GUI is fine."
- "Our new VPC in eu-west-1 cannot reach RISE in eu-central-1."
- "Will our VPN and Direct Connect to RISE carry the year-end close?"
- "Was the VPN to RISE stable overnight?"
- "Run a resiliency audit of our RISE connection."
- "Is our Direct Connect to RISE resilient?"
- "Prepare what we send to SAP for this issue."

### Investigation

This skill is for Chat tasks. Its host probes are directed actions that need an operator's approval for every script, so they do not run in autonomous investigations. In an investigation the agent can still use the AWS-side reads, and the decision table and finding layout apply to what it reports.

## Related

- `network-log-analyzer`: flow-log and packet-level analysis
- `aws-vpc-dns-investigation`: Route 53 Resolver and private DNS faults
- `dx-vif-resilience`: Direct Connect BGP prefix symmetry
- `aws-support-basis-admin`: SAP Basis diagnosis when the path is healthy
- `aws-support-hana-dba`: HANA diagnosis when the path is healthy
- [AWS Ops Agent specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html)
- [Networking specialist](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-networking.html)
- [AWS Transit Gateway](https://docs.aws.amazon.com/vpc/latest/tgw/what-is-transit-gateway.html)
- [Accelerate SAP network troubleshooting from hours to minutes: an agentic AI approach](https://aws.amazon.com/blogs/awsforsap/accelerate-sap-network-troubleshooting-from-hours-to-minutes-agentic-ai-approach/)
