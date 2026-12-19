# Triage answer: <short title>

**Verdict:** <fault domain>, <confirmed | likely | hypothesis>. <One sentence: what is wrong and who owns it.>

## Incident
- Symptom: <text, error>
- Source: <host, subnet or site>, Region <Region>
- Target: <RISE host name>, port <port>
- Window (UTC): <first seen> to <last good or now>

## Evidence
| Check-id | Resource | Region | UTC time | Result | Method (read, specialist-verified, inferred) |
|---|---|---|---|---|---|
| <check_...> | <id> | <Region> | <time> | <value> | <method> |

## Ruled out
- <side or layer ruled out, with the check-id that rules it out>

## Not checked, and not visible from the customer side
- Not checked: <check-id> because <reason>
- Host probes: <run on host id, PingStatus Online | not run>. Host probes run through AWS Systems Manager Run Command and need an EC2 instance managed by Systems Manager (`PingStatus` `Online`; Linux for all probes, Windows for TCP connect and DNS only), directed actions and an approval per run. An on-premises host needs a person to run the script.
- Not visible: <items behind the demarcation line>

## Cause finding
- Cause: <cause>
- Deciding evidence: <check-id and value>
- Severity: <CRITICAL | HIGH | MEDIUM | LOW | INFO>
- Owner: <customer network team | SAP | AWS Support | application owner>
- Remediation or next step: <the step or the change in words for the owner; no command>
- Source: <documentation link from the check's Reference line>

## Networking specialist
<What it said, marked as its own, and what it could not verify. Or: not active in this Agent Space.>
