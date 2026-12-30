# Using the Ops Agent Networking specialist

Load this before the first hand-off. It says when to ask the Networking specialist, what to ask, how to merge its answer with this skill's checks, and what to do when it is not available.

## 1. What it is

A specialist is an AWS-managed agent with deep knowledge of one domain. When one is added to an Agent Space, Ops Agent hands questions in that domain to it during investigations, chat and custom agent runs, and the specialist returns its findings to Ops Agent, which uses them in its answer. The Networking specialist (preview) maps the network in the Regions you select and investigates connectivity, latency, packet loss, load balancer errors and VPN or BGP sessions that are down. It applies AWS networking runbooks, builds a topology ahead of time, and uses automated reasoning to verify paths instead of inferring them. It only reads. It does not change the network.

There is no tool name or API for a skill to call it directly. **A skill reaches it the way a user does: by asking a networking question in plain language, in the same chat or investigation.** Ops Agent decides to route the question. So this skill does three things to make the hand-off dependable: it names the points where to ask, it gives a self-contained question for each point, and it requires the answer to be attributed and merged by the rules below.

Sources: [Specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html), [Networking specialist](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-networking.html), [Supported resources](https://docs.aws.amazon.com/network-manager/latest/ops-agent-networking/ops-agent-networking-supported-resources.html).

## 2. What each side adds

| The specialist adds | This skill adds |
|---|---|
| A verified (not inferred) path between two customer resources, across accounts and Regions in its scope | The RISE demarcation, so the question is asked about the customer half and the answer is read at the right boundary |
| Network security findings: missing or misconfigured firewalls, WAF web ACLs, prioritised by Internet reachability | The SAP port plan and which ports must be open to RISE |
| Resiliency and monitoring-gap recommendations across the network | What RISE needs: two tunnels or two connections, two Availability Zones, alarms on the link |
| Runbook-driven causes a route check misses (idle connection expiry on a firewall, asymmetric routing) | The decision table: customer, AWS, SAP or application layer, and by elimination only |
| Topology at the scale of the Organization | The issue pack for SAP and AWS Support |

## 3. Is it available?

It is available when the Agent Space has the Networking specialist with status **Active** in its Capabilities tab. During preview it exists only in these Regions: US East (N. Virginia, Ohio), US West (Oregon), Asia Pacific (Mumbai, Singapore, Sydney, Tokyo), Europe (Frankfurt, Ireland, Stockholm). It covers the accounts and Regions in the network scope that Ops Agent creates when the specialist is added.

How to know, in order:
1. If the user or the map says it is active, use it.
2. Otherwise ask the first networking question (point H1 below). If the answer carries a networking-specialist finding, it is active. If Ops Agent answers from API calls only, or says the specialist is not available, treat it as not available.
3. Never state that it is active or inactive without one of these. Never name a tool you have not seen.

If it is not available, say once: "The Networking specialist is not active in this Agent Space, so path verification below is by inference from route and security group reads." Then run the skill's own checks. Offer the setup once, at the end of an assessment, not in the middle of an incident (section 7).

## 4. Hand-off points

Ask at these points and only these. Each question is self-contained: it names account, Region, source, destination, port, protocol, time window and symptom, because the specialist does not see this skill's notes.

| Point | When | Ask |
|---|---|---|
| H1 Path verification | After `check_vpc_routes` and `check_tgw_routes` (or `check_endpoint_or_peering`), before any verdict that the customer path is clean or broken | Is there a verified network path from the source to the RISE-facing connection point on the port? |
| H2 First blocking component | A path is not verified, or a probe timed out | Which component first blocks it, and what is the evidence? |
| H3 Link health | A VPN or Direct Connect session is down or flapping | Why is the session down, and what changed? |
| H4 Latency or loss | Connects succeed but are slow, or packets drop | Where is the latency or loss on the customer-owned path, against baseline? |
| H5 Security | An assessment, or a security group or firewall change is suspected | Which security, firewall or WAF findings affect the path to RISE, ordered by risk? |
| H6 Resiliency | An assessment | Which single points of failure and monitoring gaps are on the customer path to RISE? |
| H7 Pre-escalation | Before sending an issue to SAP | Confirm that nothing on the customer side blocks this path, and say what you could not verify |

### Question templates

Fill every placeholder from the map and the incident. Do not paste secrets. Use `<RISE_HOST>` as a name, and give the resolved address only if the specialist needs it.

**H1 / H2 / H7 (path):**
```
Using verified path analysis, not inference: can <SOURCE_DESCRIPTION> (<SOURCE_ID>, <SOURCE_IP>, account <ACCOUNT>, Region <REGION>) reach <CONNECTION_POINT_ID> (<CONNECTION_POINT_DESCRIPTION>, Region <REGION>) on TCP <PORT>? The target is the customer-side connection point for SAP RISE, and the RISE VPC is in an account you cannot see. If the path is blocked, name the first blocking component and the evidence. State what you could not verify.
```

**H3 (link):**
```
The Site-to-Site VPN <VPN_ID> (or Direct Connect <DX_ID>) in <REGION> to <TGW_ID> shows <STATE> since <UTC_TIME>. What explains it, which tunnel or BGP session is affected, and what changed in the 60 minutes before? Separate what is AWS-side from what is on the customer gateway device. State what you could not verify.
```

**H4 (latency or loss):**
```
Connect times from <SOURCE_ID> to <CONNECTION_POINT_ID> on TCP <PORT> rose from <BASELINE_MS> ms to <MEASURED_MS> ms at <UTC_TIME> in <REGION>. Where on the customer-owned path (instance, subnet, firewall, Transit Gateway, VPN or Direct Connect) is the added time or the packet loss? Use metrics, flow data and runbooks; state what is measured and what is inferred.
```

**H5 (security):**
```
List the network security findings for the path from <VPC_ID_OR_SUBNET_IDS> to <CONNECTION_POINT_ID> in <REGION>: security groups, network ACLs, Network Firewall rules and any WAF web ACLs on the way. Prioritise by Internet reachability and by whether they block or over-expose the SAP ports <PORT_LIST>.
```

**H6 (resiliency):**
```
Review the resiliency of the customer path from <VPC_IDS> and <ON_PREM_DESCRIPTION> to SAP RISE through <TGW_ID> (VPN <VPN_ID>, Direct Connect <DX_ID>, endpoint or peering <ID>) in <REGION>. Name single points of failure (tunnels, connections, Availability Zones, route tables) and monitoring gaps such as missing alarms or flow monitors.
```

## 5. Merging its answer

1. **Attribute it.** Write "Networking specialist:" before its claims, and keep its own wording for the evidence. Do not rewrite a verified result as your own read.
2. **Label by method.** Use three labels in the evidence table: `specialist-verified` (it states the path was verified), `read` (this skill read it from the API), `inferred` (reasoned from other facts).
3. **Cross-check the verdict-changing claims.** If the specialist says a route, security group or attachment is the cause, read that one resource with the matching check and compare. Agreement strengthens the finding. Disagreement is reported, not hidden: show both, say which is newer, and prefer the live read for current state. Ask the specialist again with the resource id if they differ.
4. **Respect its limits.** Carry its "could not verify" list into the answer. It does not see behind the demarcation line, it does not cover IPv6 or AWS Client VPN during preview, and Site-to-Site VPN and Direct Connect are analysed only up to the AWS edge, so the customer gateway device and carrier are not covered. A verified path to the connection point is not a verified path to SAP.
5. **Do not let it widen the scope.** If it proposes changes, treat them as recommendations for the owner (safety contract 1), not as actions.
6. **No answer is also a result.** If the specialist returns nothing usable, say "no specialist finding", run the skill's checks, and continue.

## 6. How the hand-offs sit in each mode

- **Assessment:** H5 and H6 once, after the AWS-side reads, to add findings the checks do not make (firewall and WAF exposure, resiliency gaps). H1 for the main source network to the connection point as the headline reachability result.
- **Triage:** H1 right after the control-plane checks, H2 or H3 or H4 as the symptom needs, and H7 before any `SAP_Side` or "send to SAP" conclusion.
- **Raise:** H7 first, so the issue pack states that the customer side was verified clean and by what method. Attach the specialist's findings in the pack, marked as such.

## 7. Telling the user how to turn it on

Do this only when it is missing and would have changed the answer, and say that it is a preview feature.

1. In the Ops Agent console, open the Agent Space, choose the **Capabilities** tab, and in **Specialists** choose **Add specialist**, then **Networking**. Select the Regions where the SAP workloads and the RISE link are.
2. The IAM identity doing this needs the Ops Agent specialist permissions (`aidevops:ListAssociations`, `aidevops:AssociateService`, `aidevops:DisassociateService`) and the Network Manager scope permissions listed on the [Networking specialist page](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-networking.html). The `AIDevOpsAgentFullAccess` policy does not include the Network Manager ones.
3. Each account in the scope needs the `AWSServiceRoleForNetworkManager` service-linked role, or trusted access for Networking in organization mode.
4. The status shows **Pending**, then **Active**. **Broken** shows its reason.
5. To change the Regions, remove the specialist and add it again.

AWS lists preview pricing as no charge. Do not quote a price; point to the [FAQ](https://aws.amazon.com/ops-agent/networking/faqs/) for the current statement. The skill never adds the specialist itself.
