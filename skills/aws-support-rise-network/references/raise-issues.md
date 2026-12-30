# Raise issues: the issue pack

Use after an assessment finding or a triage verdict, when someone must act. The skill prepares the issue; a person submits it. The skill never opens a case, sends a ticket or changes anything by itself.

## 1. Pick the track

| Verdict or finding | Track | Goes to |
|---|---|---|
| `Customer_Side` | A. Change request | The customer's own network team or the owner named in the finding |
| `SAP_Side` by elimination, a request only SAP can action, or `pendingAcceptance` | B. SAP request | SAP ECS, through the customer's ticket route in the map |
| `AWS_Side` candidate (AWS-owned VPN endpoint, an AWS Health event, a service fault) | C. AWS Support case | AWS Support, from the customer's account and support plan |
| `Application_Layer` | D. Hand-off | The SAP Basis or HANA owner, with the skills `aws-support-basis-admin` or `aws-support-hana-dba` |
| `Indeterminate` | None yet | Name the checks to run. If the user needs to escalate anyway, use B with "customer side not fully verified" in section 2 |

An issue can go to more than one track (for example a customer route fix and a SAP port opening). Write one pack per owner.

## 2. Rules for every pack

1. **Verified facts only.** Every line comes from output in this conversation, with resource id, Region and UTC time. Say what is inferred.
2. **Formal wording**, short sentences, no blame, no speculation about SAP internals.
3. **Redact** secrets and keys. Remove any value that matches `AKIA` or `ASIA` followed by 16 characters, anything after `SecretKey=`, `SecretAccessKey=` or `SessionToken=`, any pre-shared key, and any customer gateway configuration. Use `[REDACTED]`. Do not show a masked or partial value.
4. **Customer identifiers are fine** in the customer's own pack (account ids, resource ids). Do not paste them into a public place.
5. **Use markers** exactly: `Not available from customer side` for things behind the line, `Not checked: <reason>` for a check that did not run, `Timed out after <n> seconds, no result` for a timeout.
6. **No action by the agent.** The pack ends with "Prepared by the agent; to be submitted by the customer". If the Agent Space has a ticketing or chat integration connected, offer to post the draft there and wait for approval. Otherwise give the text to copy.
7. **Business impact in the customer's words**, not a severity the agent chooses. Suggest what the evidence supports (for example "all SAP GUI users at the site cannot log on") and let the person set the support severity.
8. **One pack, one issue.** Do not combine unrelated findings.

## 3. Track B: SAP request (evidence pack)

Use [sap-request-template.md](../assets/sap-request-template.md). Fill every section from the evidence. Use only the questions that apply, and never ask SAP to do something the customer can do.

## 4. Track C: AWS Support case (draft)

Use [aws-support-case-template.md](../assets/aws-support-case-template.md).

Include only AWS-owned items: tunnel endpoints, the service, a Health event. Do not send the customer device configuration.

## 5. Track A: change request for the customer network team

Use [change-request-template.md](../assets/change-request-template.md).

## 6. Track D: hand-off to the application skills

Say: "The network path is clear: connects to <RISE host>:<port> take <median> ms against a baseline of <baseline> ms from <source>. The remaining problem is inside SAP." Give the measurements, and name `aws-support-basis-admin` for work processes, locks, jobs and interfaces, or `aws-support-hana-dba` for HANA. Note that when SAP is in RISE, host access to the SAP servers may not exist for the customer: in that case the next step is a SAP request with the measurements.

## 7. Before you hand over the pack
- Each line is traceable to output in this conversation.
- The track matches the owner, and nothing is asked of SAP that the customer can do.
- Secrets and configuration files are absent.
- Checks not run are listed.
- The person who submits it is told which fields need their own values (support severity, ticket route, contact).
