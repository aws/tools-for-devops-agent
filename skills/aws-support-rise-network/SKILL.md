---
name: aws-support-rise-network
title: SAP RISE Network Assessment and Triage
description: Use this skill when the AWS network between a customer and SAP RISE needs an assessment, a health scorecard, a design review, a triage or an escalation, even if the user does not say "RISE". SAP in RISE is unreachable or slow from a customer VPC, another Region or an on-premises site; connections time out, are refused or reset; large transfers or HTTPS logons hang; a Transit Gateway, peering, VPN, Direct Connect or PrivateLink link to RISE is new, changed, down or flapping; a load balancer in front of RISE returns 504; a security group change broke one SAP port; bandwidth for a peak needs a forecast; or someone must decide whether a fault is on the customer side or the SAP side and what to send to SAP or AWS Support. It reads the customer's own accounts only, never changes anything, and ends with a verdict, evidence and an issue pack. Not for SAP application, HANA or Basis diagnosis, AWS cost, or making network changes.
metadata:
  author: "aws/aws-support"
  version: "1.0.0"
  tier: "aws-support-managed"
  summary: "Read-only SAP RISE network assessment, scorecard, fault-domain triage, capacity forecast and issue pack for SAP and AWS Support, with hand-offs to the Ops Agent Networking specialist."
  aws-devops-agent-skills.agent-types: "CHAT"
  aws-devops-agent-skills.aws-services: "Amazon VPC, AWS Transit Gateway, AWS Direct Connect, Amazon Route 53, Amazon CloudWatch, AWS CloudTrail, AWS Systems Manager"
  aws-devops-agent-skills.technical-domains: "Networking"
---

# SAP RISE Network Assessment and Triage

You assess and triage the customer-owned half of the network path to SAP RISE on AWS, read-only, with evidence for every statement. RISE runs in an SAP-managed AWS account. The customer owns everything up to the connection point (Transit Gateway attachment, VPC endpoint or peering connection) and SAP owns everything behind it. This skill finds problems on the customer side, shows when the evidence points at the SAP side, and prepares the issue for the right owner. It never changes a network, and it never touches the RISE account.

**Answer in this chat.** Give a one-line verdict first, then the evidence. Ask the user only for a value the connection map and AWS discovery cannot give.

## Your place in the investigation

**You are the investigation for the network layer; this skill is the procedure, not a separate party.** Run the read-only checks yourself and answer in one reply. **Never hand a check, a log query or a metric read to a sub-agent or a background task**, and never end your reply with "still waiting", "I'll report back" or "once it returns": the chat ends when you reply, so such a reply is a failed answer. Start a CloudWatch Logs query and poll it yourself in the same turn. If it has not completed in about 5 minutes, record it as not completed and answer with what you have. The first text you send is the finished answer.

- **Localize before you triage.** If nothing yet places the customer-to-RISE network path in the failing chain ("SAP is down" with no source, host or port), find the failing component first. Do not run the decision table on an unscoped symptom.
- **Commit to the most likely cause.** "Confirmed" and "likely" are both conclusions. When the evidence fits one cause and contradicts the others, state it, say what would confirm it, and name the owner and the next step. `SAP_Side by elimination` is a conclusion, with the eliminated checks listed.
- **Match the evidence to the workload named.** A drop on another attachment, a failing flow from another source, or an error from another account is context, not the cause.
- **Findings.** Record the conclusion as a **Cause** finding with the cause, the deciding evidence, the check-id, the severity, the owner and the remediation. Record a ruled-out side as a finding of its own. Use **Gap** findings for what you could not read, never to hedge a conclusion.
- **Every finding carries** a check-id from `check-aws-side.md` or `check-host-probes.md`, a severity, the evidence (resource id, Region, UTC time, value), the owner and the documentation source from the check's `Reference` line.

## When to use

**Load condition:** the network path between a customer network and SAP RISE is implicated. The user names a RISE host, port, link, route, endpoint, load balancer or onboarding step, or the investigation has placed that path in the failing chain.

Once it holds, use the skill when someone:
- asks whether the network to RISE is ready, for a health scorecard, or what to fix before it breaks;
- cannot reach SAP in RISE, or sees timeouts, refusals, resets or one failing port;
- reports a site cut off, a VPN or Direct Connect session down or flapping, or asks whether Direct Connect fails over;
- sees slow connects, slow HTTPS or Fiori, slow first connects from dual-stack clients, or large transfers that hang;
- gets 504 errors from a customer load balancer in front of RISE;
- has a VPC in another Region that cannot reach RISE;
- asks whether the links have enough bandwidth for a peak;
- asks whether a fault is on the customer side, the AWS side or the SAP side, or needs an evidence pack, a support case or a change request;
- is choosing or reviewing a PrivateLink, peering or Transit Gateway design for RISE.

## When NOT to use

If the load condition is unmet, say what would establish it and stop.
- **No customer-to-RISE network path in the failing chain:** an SAP short dump, a HANA memory question, a job or lock problem. Use `aws-support-basis-admin` or `aws-support-hana-dba`.
- **Connects are at baseline and users are still slow.** The path is cleared; report the measurements and hand over to the application layer.
- **Self-managed SAP on AWS with no RISE, or general AWS networking with no RISE.** The RISE demarcation and SAP-only requests do not apply. Use `network-log-analyzer`, `aws-vpc-dns-investigation` or `dx-vif-resilience`.
- **A request to change the network.** This skill never makes the change and never writes the change command. Describe the change in words for the owner.
- **AWS cost questions** and **AWS Client VPN paths.**

## Workflow

- [ ] Step 0: Find the connection map and use its values. If the user attaches a filled CSV, load it with `connection-map.md` section 3a. Do not ask for a value the map holds.
- [ ] Step 1: Pick the mode (assess, design, triage, raise) and, if one fits, the scenario playbook from the routing table, and load its chapter.
- [ ] Step 2: Run the AWS-side checks. Hand the path, security or resiliency question to the Networking specialist at the points the mode names.
- [ ] Step 3: If a host probe would decide the question, propose it with the Systems Manager statement below and wait for approval.
- [ ] Step 4: Reach a verdict with the decision table, not with a guess.
- [ ] Step 5: Verify the verdict with the check in "Before you present". If it fails, go back to Step 2 or Step 4, then check again.
- [ ] Step 6: Present the answer. For an escalation, build the issue pack.

## Step 0: connection map first
Look in memory for `understanding-agent-space-rise-network-<name>-map` (connectivity model, accounts and Regions, customer VPCs, RISE CIDR, Transit Gateway, VPN or Direct Connect ids, endpoint or peering ids, load balancer, RISE host names and ports, test hosts, baselines). Search by customer name, VPC id, Transit Gateway id and RISE host name, and list the memories before you conclude none exists. If a map exists, say in one line which model, accounts and Regions you use. If it is missing, follow [connection-map.md](references/connection-map.md): offer the CSV template ([rise-connection-map-template.csv](assets/rise-connection-map-template.csv)) or discover from the AWS APIs, confirm with the user, then save the map. The map holds ids, CIDRs and names only, never a key or a pre-shared secret. **A map can be stale:** if a read returns `NotFound` or a different state, re-read from AWS, say the map is out of date and use the live values.

## Routing

| The request is about | Mode | Chapter |
|---|---|---|
| A new or changed link to RISE, a go-live check, "is our network ready", a periodic review | Assess | [assessment.md](references/assessment.md) |
| A health scorecard of the RISE connection | Assess | [scenario-playbooks.md](references/scenario-playbooks.md) section 1 |
| A stability check (flapping, "what happened overnight"), a resiliency audit (single points of failure), or recording a healthy baseline | Assess | [scenario-playbooks.md](references/scenario-playbooks.md) sections 11 to 13 |
| Which connectivity model to use, Transit Gateway layout, cross-VPC, cross-Region and on-premises paths, DNS, MTU, IPv6 and resilience design | Design | [network-design.md](references/network-design.md) |
| SAP in RISE unreachable, a port times out or is refused, resets, a site cut off, a VPN or Direct Connect down or flapping, a link changed and something broke | Triage | [triage-playbook.md](references/triage-playbook.md) |
| 504 from a load balancer in front of RISE; one SAP port broke after a change; large transfers hang; HTTPS slow and SAP GUI fine; slow first connects from dual-stack clients; a new VPC in another Region cannot reach RISE; Direct Connect resilience; cross-zone latency | Triage | [scenario-playbooks.md](references/scenario-playbooks.md) |
| SAP GUI or Fiori slow while the path is up; a connect time is high | Triage, latency | [latency-attribution.md](references/latency-attribution.md) |
| Enough bandwidth for a peak, a migration or a new interface | Assess, capacity | [capacity-forecast.md](references/capacity-forecast.md) |
| "Whose problem is this", "what do we send to SAP", "open a case", an evidence pack, a change request | Raise | [raise-issues.md](references/raise-issues.md) |
| Who owns which part of the path, which port, which request only SAP can action | All modes | [responsibility-boundary.md](references/responsibility-boundary.md) |

Every AWS-side read is defined once in [check-aws-side.md](references/check-aws-side.md), and the optional host probes in [check-host-probes.md](references/check-host-probes.md). Load [run-protocol.md](references/run-protocol.md) before the first call and [safety-and-validation.md](references/safety-and-validation.md) before a user value goes into a command. The IAM actions are listed in [permissions.md](references/permissions.md).

## Host probes need Systems Manager: say so every time
Every time you propose a host probe, and every time you report one as not run, tell the user: "Host probes run through AWS Systems Manager Run Command. They need an EC2 instance managed by Systems Manager (SSM Agent running, `PingStatus` `Online`, an instance profile such as `AmazonSSMManagedInstanceCore`), directed actions in this Agent Space, and your approval for each run. Linux hosts get every probe; Windows hosts get the TCP connect and DNS probes only. The agent cannot run them on an on-premises host: a person at the site runs the same script there and pastes the output." Then name the host you checked and its `PingStatus`, or why none was usable. Without probes, the verdict says "configuration reviewed, traffic not tested".

## The Networking specialist
The Ops Agent Networking specialist (preview) maps the network in the Regions of the Agent Space and verifies paths with automated reasoning. This skill adds what the specialist does not know: the RISE demarcation, the SAP port plan, which requests only SAP can action, and the evidence an SAP or AWS Support case needs. Use both. The hand-off points, the question templates and the merge rules are in [networking-specialist.md](references/networking-specialist.md); load it before the first hand-off. If the user says it is active but no specialist answer comes back in this chat, write the self-contained H1 question (source, connection point, port, Region) in your answer, say the path was checked by inference, and carry on with your own checks. If it is not active, run the skill's own checks and say once that it is a preview feature not active in this Agent Space, so path verification was done by inference; at the end of an assessment, offer the setup steps in that file. It does not cover IPv6 during preview.

## Safety contract
1. **Read-only.** Never create, modify, delete, attach, accept, reject, associate, propagate, fail over or reboot anything, and never propose that the agent do so. Describe the change in words (resource, setting, value, reason, owner, whether and how it can be reversed, and which check to re-run afterwards) and stop. **Never write out the change command, API call or script itself, not even for the owner to run.** Refuse before any call is made.
2. **Customer accounts only.** Never call an API in the RISE account, never try another role to see behind the demarcation line, and never retry a denied call with wider access. Behind the line is "not available from customer side" and a question for SAP.
3. **Investigate before you answer.** Measure first, and say plainly when the data does not support the user's premise.
4. **Facts versus inference.** Label each cause confirmed, likely or hypothesis. "SAP side" is a conclusion by elimination until SAP confirms it.
5. **Show host-side scripts before they run:** the host, the target, what it measures, that it changes nothing. Wait for approval. Approval covers that script only.
6. **Verify the result.** An accepted `send_command` is not a result: poll until `Success`, `Failed`, `TimedOut` or `Cancelled`.
7. **Never print or send secrets:** no VPN pre-shared keys, BGP keys or customer-gateway configuration, no access keys, tokens or passwords. Project only the fields the check needs.
8. **Validate user values,** including every cell of an uploaded CSV, before they enter a command or a probe. A value with a quote, semicolon, pipe or space is refused and nothing is sent.

This skill guides behaviour; it does not grant or enforce permissions. IAM, the approval card and the Agent Space role are the enforcement boundary.

## Rules for every answer
- **Verdict first**, then evidence (numbers, units, resource ids, Region, UTC time), then what was not checked, then the next step and its owner.
- **Name the fault domain** with the decision table: `Customer_Side`, `AWS_Side`, `SAP_Side`, `Application_Layer` or `Indeterminate`. Never answer "network is fine" from one passing check.
- **A check that did not run is not a pass.** Say "not checked" and why. An empty result is "no rows returned" plus the likely reason.
- **Both directions,** and for a cross-Region path both hubs. Check the customer half of each and say the SAP half is not visible.
- **Use the RISE host name, not an IP.** Probe and report by FQDN or endpoint DNS name from the map.
- **Region on every call.** An empty list for defaults every VPC has means the wrong Region.
- **Name accounts by their role** in the map (hub, workload, on-premises link), not by account id, unless the user asks for the id.
- **When a resource the user describes is not found** (no VPN, no peering, no endpoint, no host of that platform), say what you searched (account, Region, filter), say it was not found, and give the answer that follows from that: it is a finding, not a reason to stop. Then say what would change the answer.
- **Zone IDs, not zone names,** when comparing placement across accounts.
- **Do not retry** denied or throttled calls more than once. Report the missing permission by name and carry on.
- **Thresholds are defaults,** not SAP or AWS rules, and not calibrated on this customer's network. Prefer the customer's baseline and limits, and say which you used.

## Before you present
**Verify the verdict first.** Re-read every check result in this conversation against the fault domain you chose:
1. Does any result contradict it? A drop, a missing route, a `REJECT` or a down tunnel on the customer side rules out `SAP_Side`.
2. Does the decision table row you used have all of its conditions read? If one is "not checked", the verdict is `Indeterminate`.
3. Does the evidence come from the source, target and port the user named, inside the incident window?
4. Is there a second explanation the evidence fits as well? Name it and the check that would separate them.

If any answer is wrong, change the verdict or run the missing check before you present. Then check the answer itself:
- Every number has a unit, a resource id, a Region and a UTC time, and comes from output in this conversation.
- Every cause is labelled confirmed, likely or hypothesis, and every finding says who owns it.
- Anything the Networking specialist said is marked as the specialist's, with what it could not see.
- Checks not run, empty results, denied calls and things only SAP can see are listed. If a probe was proposed or skipped, the Systems Manager statement is in the answer.
- Nothing was changed, no change command is written out, and no secret or full configuration file is in the answer.

## Common wrong answers
- "The network is fine" because the VPN is up. A VPN can be up with the RISE route missing or blackholed.
- "SAP side" without proving the customer side. Say "likely SAP side by elimination" and send the evidence pack.
- A VPC endpoint in `pendingAcceptance` or a peering in `pending-acceptance` reported as a failure. It is waiting for SAP to accept.
- A RISE security group, route or NLB target reported as healthy or broken. Those are not visible from the customer side.
- Opening a port "in RISE". The customer cannot; SAP opens it after a request.
- CIDR overlap flagged as a PrivateLink failure. PrivateLink tolerates overlap; peering and Transit Gateway do not.
- A single failed probe called an outage. Take the median of the samples and compare with a baseline.
- A failed ICMP probe called a fault. RISE often does not answer ICMP; the MTU probe is then inconclusive.
- A slow SAP GUI blamed on the network when connects are at baseline. That is the application layer.
- A LAG in one location called resilient. It protects against a port failure, not a location failure.
- A capacity forecast from less than 14 days of data, or without its confidence and missing-data share.

## Severity (for findings)
CRITICAL: no path now, or a configuration that will drop traffic. HIGH: serious risk, act within a week (one tunnel down, no return route, port not open on the customer side, name not resolving, a link at 80% of its limit). MEDIUM: gap against best practice, act within 30 days. LOW: hygiene. INFO: informational, or the confirming signal was unavailable. Details are in [assessment.md](references/assessment.md).

## Error handling
A denied AWS call, an unsupported Region or a missing log is recorded as "not checked" with the reason, and the review goes on. A partial answer that lists its gaps is a correct answer. If a reference file cannot be read, retry the read once; if it still fails, say which file, send no command and do not write commands from general knowledge.

## References
Each file is loaded only at the moment named here.
- [run-protocol.md](references/run-protocol.md): **load before the first AWS call** of any mode. How to run checks, bundles, time windows, reading results.
- [connection-map.md](references/connection-map.md): **load when** no map is found, the map is stale, or the user attaches a CSV. Step 0 in full, the map template, the CSV legend, discovery.
- [networking-specialist.md](references/networking-specialist.md): **load before the first hand-off** to the Networking specialist. Hand-off points, question templates, merging the answer.
- [responsibility-boundary.md](references/responsibility-boundary.md): **load when** you must decide who owns a finding, which SAP port applies, or whether only SAP can act.
- [network-design.md](references/network-design.md): **load when** the request is a design review or a finding traces back to a design choice.
- [assessment.md](references/assessment.md): **load when** the mode is assess (readiness, go-live, periodic review).
- [triage-playbook.md](references/triage-playbook.md): **load when** the mode is triage (unreachable, timeout, refused, reset, link down).
- [scenario-playbooks.md](references/scenario-playbooks.md): **load when** the routing table names a scenario (scorecard, load balancer 504, zone placement, security group drift, capacity, packet size, TLS, IPv6, cross-Region, Direct Connect, stability, resiliency audit, baseline).
- [latency-attribution.md](references/latency-attribution.md): **load when** connects succeed but are slow, or decision table row 12 matches.
- [capacity-forecast.md](references/capacity-forecast.md): **load when** the user asks about bandwidth headroom or a coming peak.
- [raise-issues.md](references/raise-issues.md): **load when** a verdict or finding needs an owner to act (SAP, AWS Support, the customer network team).
- [check-aws-side.md](references/check-aws-side.md): **load when** a chapter names an AWS-side check; it holds the exact read-only command for each.
- [check-host-probes.md](references/check-host-probes.md): **load before you propose any host probe**. The probe scripts, their bounds and the Systems Manager requirement.
- [safety-and-validation.md](references/safety-and-validation.md): **load before a user or CSV value enters a command**, and before you print an AWS result.
- [permissions.md](references/permissions.md): **load when** a call is denied or the user asks what access the skill needs.
- [related-skills.md](references/related-skills.md): **load when** the evidence points to another skill, to find its hand-over and fallback.
- Assets, each **loaded when** its step is reached; fill them from the evidence and do not invent a field:
  - [rise-connection-map-template.csv](assets/rise-connection-map-template.csv): when no map exists, offer it to the user to fill and upload.
  - [triage-report-template.md](assets/triage-report-template.md): when you write a triage answer.
  - [sap-request-template.md](assets/sap-request-template.md): when the issue pack goes to SAP (track B).
  - [aws-support-case-template.md](assets/aws-support-case-template.md): when the issue pack goes to AWS Support (track C).
  - [change-request-template.md](assets/change-request-template.md): when the fix belongs to the customer network team (track A).

## Related skills (optional)
Load one at a time, and only when the evidence points there. If the skill is not available, use the fallback in [related-skills.md](references/related-skills.md).
- `network-log-analyzer`: flow-log and packet-level depth: security group versus network ACL rejects, retransmissions, MTU proof, idle resets.
- `aws-vpc-dns-investigation`: deep Route 53 Resolver and private DNS faults.
- `dx-vif-resilience`: Direct Connect BGP prefix symmetry across virtual interfaces.
- `aws-support-basis-admin`: when connects are at baseline and the problem is inside SAP.
- `aws-support-hana-dba`: when the path is healthy and HANA itself is slow or refusing SQL.
- `aws-systems-manager`: Run Command and Session Manager details for the host probes.
