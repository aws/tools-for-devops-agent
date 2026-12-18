# DB connectivity trace: <endpoint host label>, <YYYY-MM-DD>

## 1. Header

**Read-only and recommend-only: this report diagnoses and recommends. Nothing was changed.**

- Database: <identifier>, endpoint `<endpoint>` (<writer | reader | instance | cluster | proxy>), engine <engine and version>, port <port>
- Client: <ENI or instance id>, subnet <subnet id>, <private address>, security groups <ids>, path <in-VPC | peered | transit gateway | VPN/Direct Connect | internet>
- Account(s), Region and partition: <...>
- Generated: <timestamp, UTC>
- Mode: <incident | review>

## 2. Hop-by-hop trace

| Hop | What was checked | Resource ids read | Verdict (PASS / FAIL / UNKNOWN / NOT EVALUATED) | Severity |
|---|---|---|---|---|
| <hop> | <condition checked> | <ids> | <verdict> | <severity or blank> |

## 3. Break point

<first FAIL hop>, <severity>: <what the read showed>.
Fix: <the specific recommend-only remedy; for UNKNOWN, the check that would resolve it>

Repeat a Fix: line under every other FAIL or UNKNOWN hop.

## 4. Recommended verification

- VPC Reachability Analyzer between the client ENI and the DB ENI: opt-in, a human creates and runs it; this skill reads the result with `DescribeNetworkInsightsPaths` and `DescribeNetworkInsightsAnalyses`.
- When TLS is implicated, the customer-run chain check: `openssl s_client -connect <endpoint>:<port> -showcerts` (add `-starttls postgres` for PostgreSQL); return code 0 valid chain, 20 issuer not in the trust store, 21 server sent only the leaf certificate, 62 hostname mismatch (needs -verify_hostname).
- For automated probing, the live TLS test of the separate data-plane MCP extension.

## 5. Escalation-readiness packet (what AWS Support will ask for if you open a case)

Fill every field listed in SKILL.md Step 5, or write "not available" with the reason.

## 6. Footer

Recommendations only. The AWS Ops Agent (formerly AWS DevOps Agent) does not create Reachability Analyzer analyses or execute any fix.

## Review mode (replaces sections 2 to 4 in `review` mode)

- One finding per item of the Review mode checklist in references/REFERENCE.md, with the resource ids read.
- The recommended alarms block.
