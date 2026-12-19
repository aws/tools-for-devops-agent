# Related skills: when to load, and the fallback

Load one skill at a time, and only when the evidence points there. These skills are optional. If one is not available in the Agent Space, use the fallback and say that the deeper skill was not used.

| Skill | Load when | Hand over | Fallback if not available |
|---|---|---|---|
| `network-log-analyzer` | Flow logs show `REJECT` and you must name the security group or network ACL; one-way traffic; retransmissions or resets; packet-level proof of an MTU black hole after `check_path_mtu_config` and `probe_path_mtu`; idle connections drop | Source and destination, port, the window in UTC, the flow log group and format from `check_flow_logs` | Run `check_flow_log_query` and read `ACCEPT` and `REJECT` for both directions. Name the security group and network ACL from `check_security_groups` and `check_network_acls`. Say that handshake, MTU and retransmission analysis was not done |
| `aws-vpc-dns-investigation` | A name resolves to the wrong address, resolves differently on two hosts, or `probe_dns_resolve` and `check_dns_config` disagree | The name, the VPC ids, the source instance id, the expected address range | Use `check_dns_config` and `probe_dns_resolve` from two hosts. Report the resolver path as unverified beyond that |
| `dx-vif-resilience` | Direct Connect carries the RISE traffic and the question is BGP prefix symmetry across virtual interfaces, beyond what `check_direct_connect` reads | Connection and virtual interface ids, the Region | Use `check_direct_connect` for state, LAGs, locations, BGP sessions, allowed prefixes and failover test history. Say that BGP prefix symmetry was not assessed |
| `aws-support-basis-admin` | Connects are at baseline and the problem is inside SAP: work processes, locks, updates, jobs, interfaces | The probe medians and baselines, the SAP host name and the time | Report the measurements and say the remaining problem is inside SAP. If the customer has no host access in RISE, raise it to SAP (`raise-issues.md` track B) |
| `aws-support-hana-dba` | The path is healthy and HANA is slow, refusing SQL, or short of memory | Same as above | Same as above |
| `aws-systems-manager` | The optional probes need Run Command or Session Manager detail | The instance id and the Region | Follow `check-host-probes.md` as written, or give the script for a human to run |

Rules:
- A related skill never widens this skill's scope. Everything this skill never does (changes, the RISE account, secrets) still holds when another skill is loaded.
- Say which skill produced which finding.
- Do not load a related skill to avoid reaching a verdict. Reach the verdict from the evidence you have and name what the deeper skill would add.
