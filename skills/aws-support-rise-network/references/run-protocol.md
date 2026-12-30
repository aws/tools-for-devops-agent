# Run protocol: how to run a check and read the result

Read this before the first call. The skill has no scripts. Every check is written out in `check-aws-side.md` and `check-host-probes.md`, and you run it with the tools the agent already has.

## 1. Two kinds of check

| Kind | Examples | How it runs | Approval |
|---|---|---|---|
| AWS-side | EC2, Transit Gateway, VPN, Direct Connect, Route 53 Resolver, CloudWatch, CloudTrail, CloudWatch Logs, AWS Health | Read-only AWS API calls with the Agent Space role of the owning account | None. Works in investigations, chat and scheduled evaluations |
| Host-side | `probe_tcp_connect`, `probe_dns_resolve`, `probe_path_mtu`, `probe_tls_handshake`, `probe_host_network` | SSM Run Command: service `ssm`, operation `send_command`, document `AWS-RunShellScript` | Directed action: the operator approves each call in chat. Not available in autonomous investigations |

Say which kind a check is before you run it. For a host-side check say it needs approval and what it measures, and give the Systems Manager statement from `check-host-probes.md`. If directed actions are off, or the host is not managed by SSM, do not try: report "not run" with that statement, give the script for a human, and carry on.

AWS-side checks are written as AWS CLI text. The service is the first word after `aws`, the operation is the second word in snake_case (`describe-vpn-connections` becomes `describe_vpn_connections`), options become parameters. A `--query` is a JMESPath filter: keep it. If a call is denied, name the missing permission once and continue.

## 2. Which account and Region

- A resource is read with the role of the account that owns it. A Transit Gateway in a network hub account, a VPC in a workload account, and an on-premises link are usually different accounts. The map says which.
- Pass the Region on every call. For AWS Health, the endpoint Region is `us-east-1`, and the `regions` filter holds the Region of interest.
- The Agent Space may cover only some accounts. A resource in an account that is not in scope returns `NotFound` or empty, not always `AccessDenied`. Say "account not in scope" rather than "does not exist".
- Never use a role in the RISE account. There is none. Never try to assume a wider role to see more.

## 3. Bundles: one step, several reads

Read in parallel where the reads are independent.

| Bundle | Send |
|---|---|
| `first-pass` | `check_tgw_inventory`, `check_vpc_routes`, `check_tgw_routes`, `check_endpoint_or_peering` (the one the model uses), `check_vpn_state` or `check_direct_connect`, `check_recent_changes` |
| `filtering` | `check_security_groups` on the source and, for endpoints, the endpoint groups; `check_network_acls` for the source and endpoint subnets; `check_dns_config` |
| `data-plane` | `check_tgw_metrics`, `check_flow_logs`, then `check_tgw_flow_log_query` and `check_flow_log_query` |
| `stability` | `check_vpn_state`, `check_vpn_tunnel_logs`, `check_recent_changes` in every account, `check_alarms` |
| `resiliency` | `check_vpn_state`, `check_tgw_routes`, `check_vpc_routes`, `check_vpc_cidrs`, `check_ipv6`, `check_endpoint_or_peering`, `check_dns_config`, `check_direct_connect`, `check_alarms` |
| `readiness` | `first-pass`, `filtering`, `check_vpc_cidrs`, `check_flow_logs`, `check_alarms`, and where the map has them: `check_tgw_peering`, `check_ipv6`, `check_load_balancer`, `check_zone_placement` |
| `scorecard` | `readiness`, `check_tgw_metrics`, `check_flow_log_summary` (24 hours), `check_capacity_trend` |
| `capacity` | `check_capacity_trend` for every link in the map, `check_direct_connect`, `check_vpn_state`, `check_zone_placement` (instance bandwidth) |
| `packet-size` | `check_path_mtu_config` with its inputs: `check_vpn_state`, `check_direct_connect`, `check_network_acls` |
| `probe` | `probe_dns_resolve`, then `probe_tcp_connect`, from the host or hosts named, in one approval per host. Add `probe_tls_handshake` for HTTPS ports, and `probe_path_mtu` and `probe_host_network` for a packet-size or throughput question |

## 4. Time windows

Use UTC and ISO 8601 (`2026-12-15T14:00:00Z`) in every command and in the answer.
- Incident: from 60 minutes before the first report to now. If the first report time is unknown, use the last 60 minutes and say so.
- Intermittent fault: 24 hours, with 5-minute periods, and say it is a long window.
- Baseline: a window on a healthy day, from the map or from the user.
- Capacity: 60 days with a 3600-second period (1,440 data points).
- `get-metric-statistics` returns at most 1,440 data points. Choose `--period` so that the window fits.

## 5. Reading results

- A `NotFound`, an empty list, or no data points is a result. Say what it means and what you will check next.
- An empty list from a describe call on something every VPC has (default security group, main route table) means the wrong Region.
- Within 10 minutes of a change a flow-log query can legitimately be empty.
- Do not add up numbers that belong to different resources, attachments, tunnels or Regions. Say which each belongs to.
- Truncation: if output ends mid-line or hits the tool limit, narrow the filter and say that the first run was truncated.
- Do not retry a denied or throttled call more than once. After one retry, record "not checked: <reason>".
- Give each step about 5 minutes. A step that has not returned by then is recorded as "Timed out after <n> seconds, no result", and the work goes on with the next step.

## 5a. Long reads stay in this turn

Run every read yourself. A CloudWatch Logs Insights query is `start-query`, then `get-query-results` polled every 10 to 15 seconds until `status` is `Complete`, `Failed`, `Cancelled` or `Timeout`. Keep the window to what the question needs (the incident window, or 24 hours for a scorecard) so the query finishes. Never pass a query or a check to a sub-agent or background task, and never end a reply waiting for one. After about 5 minutes, record "Timed out after <n> seconds, no result" and answer with the rest.

## 6. Host-side calls

Follow `check-host-probes.md`. In short: fill the placeholders from the map, show the script, wait for approval, send one command per host, poll until the command reaches a final status, read the output, report the host, the UTC time and what each number is.

If the status is `Failed`, `TimedOut` or `Cancelled`, report that and the standard error. Do not re-send. Do not change the script to "make it work".

## 7. Failure signatures

| You see | It means | Next step |
|---|---|---|
| `AccessDeniedException`, `UnauthorizedOperation` | The Agent Space role lacks the permission | Name the action once, mark "not checked", continue |
| `InvalidParameterValue` on a region or id | Wrong Region or a stale id in the map | Re-read from AWS, tell the user the map is out of date |
| `SubscriptionRequiredException` on AWS Health | The support plan does not include the Health API | Mark "not checked" |
| `InvalidInstanceId` or `TargetNotConnected` on SSM | The host is not managed or offline | Do not probe; give the script for a human |
| `ThrottlingException` | Rate limit | Retry once after a pause; then "not checked" |
| Output is empty and `--query` was used | The filter matched nothing, or the wrong Region | Re-run without `--query` only for a small resource, or check the Region |
