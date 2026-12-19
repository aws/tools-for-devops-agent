# Changelog

## 1.0.0

- Initial release: read-only SAP RISE network assessment, health scorecard, design review, triage, capacity forecast and issue pack for AWS Ops Agent.
- `SKILL.md` is a router with four modes (assess, design, triage, raise), scenario playbooks, a connection-map step, a safety contract, answer rules, "before you present", common wrong answers and severity.
- 37 checks defined once: 30 AWS-side reads in `references/check-aws-side.md` and 7 optional host probes in `references/check-host-probes.md` (Linux: DNS, TCP connect, packet size, TLS handshake, host network allowances; Windows: DNS and TCP connect).
- Coverage for cross-Region paths (Transit Gateway peering, inter-Region peering, cross-Region PrivateLink), IPv6, MTU and Path MTU Discovery, TLS timing, Direct Connect LAGs, locations, BGP, allowed prefixes and failover test history, customer load balancers in front of RISE, zone placement and capacity.
- Scenario playbooks: health scorecard, load balancer 504, zone placement latency, security group drift, capacity before a peak, large transfers that hang, slow HTTPS, slow dual-stack clients, a new VPC in another Region, Direct Connect resilience.
- Capacity forecast from up to 60 days of hourly CloudWatch data, with confidence, headroom and the 80% crossing per link.
- Transit Gateway Flow Logs (no-route and blackhole loss, forward-only flows), VPN tunnel logs, stability check, resiliency audit, baseline capture, reading of existing Reachability Analyzer results, and customer gateway instance metrics.
- Connection map CSV template with a legend, for customers to upload to the chat.
- A Systems Manager statement the agent gives every time it proposes or skips a host probe.
- Decision table that assigns a fault to the customer, AWS, SAP (by elimination), the application layer or "indeterminate".
- Seven hand-off points to the Ops Agent Networking specialist, with question templates, merge rules and a fallback.
- Issue pack for SAP, AWS Support, the customer network team and the Basis and HANA skills. Fixes are described in words; the skill never writes the change command.
- `references/permissions.md` lists every IAM action and the check that uses it.
- `evals/` with trigger, negative, safety, specialist and scenario cases, and `.skilleval.yaml`.
