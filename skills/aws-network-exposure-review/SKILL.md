---
name: aws-network-exposure-review
description: Use this skill when a user asks what in an AWS account is reachable from the
  internet or whether security groups are too open. Activate on prompts such as
  "which security groups allow 0.0.0.0/0", "is SSH or RDP open to the world",
  "which instances are internet facing", "is my database publicly accessible",
  "review security group rules", "find unused security groups", "network ACL
  review", "is IMDSv2 enforced", or "Recon:EC2/PortProbeUnprotectedPort
  finding". Reviews security groups, network ACLs, route tables, public IP
  addresses, public databases, and instance metadata settings, and decides which
  exposures are actually reachable. Read-only.
metadata:
  author: rahulisationn
  version: "1.0.0"
  summary: Review security groups, NACLs, routes, public IPs, public databases, and IMDS settings and decide which exposures are reachable from the internet.
  aws-devops-agent-skills.agent-types: "CHAT, PREVENTION, INCIDENT_TRIAGE"
  aws-devops-agent-skills.aws-services: "Amazon EC2, Amazon VPC, Amazon RDS"
  aws-devops-agent-skills.technical-domains: "Security, Networking"
---

# AWS network exposure review

Find resources reachable from the internet and rate which exposures are real.

This skill uses **read-only EC2, VPC, RDS, and load balancer describe APIs**. It never authorizes, revokes, modifies, or deletes security group rules, network ACLs, routes, addresses, or instance settings. Every fix is a recommendation for a human to approve.

## When to use

- A user asks which security groups allow traffic from anywhere
- A user asks whether SSH, RDP, or database ports are open to the internet
- A user asks which instances or databases are internet facing
- A user asks about IMDSv2, default security groups, or unused security groups
- A GuardDuty finding such as a port probe needs the actual exposure checked

## Hard AWS constraints

1. EC2 and VPC resources are **regional**. Report which regions were reviewed and which were not.
2. A security group rule alone does not make a resource reachable. A resource is internet reachable only when **all** are true: it has a public IP address or sits behind an internet-facing load balancer, its subnet routes to an internet gateway, the security group allows the traffic, and the network ACL allows the traffic in both directions.
3. Security groups are **allow-only and stateful**. There are no deny rules, and return traffic is allowed automatically. Network ACLs are **stateless**, are evaluated in rule number order, and the first match wins.
4. Open means `0.0.0.0/0` for IPv4 and `::/0` for IPv6. Check both. Broad private ranges are a separate, lower finding.
5. A rule with protocol `-1` allows all ports and protocols, even if the port range appears empty.
6. A rule can reference another security group instead of a CIDR. That is not internet exposure by itself, but it widens access to anything in the referenced group.
7. Ports 80 and 443 open to the world are expected on an internet-facing web tier. They are findings only on resources that should not be public.
8. IMDSv2 is enforced on an instance when the metadata option for tokens is `required`. `optional` means IMDSv1 is still allowed.

## Prerequisites

- Host identity already available in the Ops Agent space (do **not** ask for access keys)
- IAM permissions listed in `references/iam-readonly.json`

Load `references/exposure-matrix.md` for sensitive ports and severity, and `references/reachability.md` for the reachability decision.

## Procedure

### 1. Scope

- Use the regions the user names. Otherwise use the current region first, then ask before expanding to all enabled regions
- Record the VPCs in scope

### 2. Find open rules

List security group rules in each region that allow `0.0.0.0/0` or `::/0`. For each, record the group, protocol, port range, and description.

### 3. Rate the rule

Use `references/exposure-matrix.md`:

- Sensitive administration or database port open to the world → high or critical
- All ports and protocols open to the world → critical
- Web ports on a resource that is meant to be public → informational
- Large private ranges → low

### 4. Find what the group protects

For each rated group, list the network interfaces and resources that use it. A group attached to nothing is an unused group, not an exposure.

### 5. Decide reachability

For each resource with a rated group, apply `references/reachability.md`:

1. Does it have a public IP address, an Elastic IP, or an internet-facing load balancer in front of it
2. Does its subnet route table have a route to an internet gateway
3. Does the network ACL allow the port in and the ephemeral return range out

Result:

- All yes → **reachable from the internet**
- Rule is open but any step is no → **latent exposure**, which becomes reachable if the missing control changes
- Resource has no public path but the group is open → report as rule hygiene and rate lower

### 6. Databases and managed endpoints

- List database instances and clusters and report any marked publicly accessible, then apply the same reachability decision to their subnet and security group
- List load balancers and report internet-facing ones with their listeners and the groups attached

### 7. Instance metadata and hygiene

- Report instances where IMDSv2 is not required
- Report the default security group in each VPC if it allows any traffic
- List unused groups and groups with many near-duplicate rules as hygiene findings

### 8. Prioritize and recommend

Order findings by severity and reachability. For each finding give the resource, group and rule, reachability result, evidence, and recommendation. Prefer restricting to specific source ranges, a bastion or Session Manager, or private subnets. Mark every fix as needing human approval.

## Output

1. Summary: regions reviewed, reachable exposures, latent exposures, hygiene findings
2. Findings table: severity, resource, rule, reachability, recommendation
3. Databases and load balancers that are internet facing
4. IMDS and default group findings
5. Gaps: regions not reviewed and permissions denied

## Constraints

- Read-only
- Do not ask the user for AWS access keys
- Do not invent resource IDs, rules, or IP addresses
- Do not call a rule reachable without checking the public address, route, and network ACL
- Do not claim a change was made
