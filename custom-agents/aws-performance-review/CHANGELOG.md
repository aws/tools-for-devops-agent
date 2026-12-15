# Changelog

## 1.0.0

- Initial version
- System prompt with Goal/Approach/Constraints/Output structure
- One weekly job: the prompt asks for a week-over-week sweep of every workload in scope, a quota headroom table, a follow-up on earlier Recommendations filed by the agent, and a deep dive on the top finding with the `aws-performance-efficiency-review` skill
- The request can name two periods to compare instead of the last two full UTC weeks, in one `windows:` line, and the account, in one `account <12-digit ID>` line
- The prompt asks the agent to discover the tools, memory stores, skills, specialists and connected systems it may use, and to report them by category in a Sources table, never as a list of tool names; each is optional
- The prompt asks the agent to hand off to the Networking specialist (`subagent`) and the FinOps specialist (`ask_finops_agent`, at most 4 polls) when the run holds their tools; no hand-off to the Well-Architected optimization specialist, whose recommendations are read directly
- The prompt asks the agent to report follow-up as fixed, not fixed or worse in the artifact and in memory, and never to update a Recommendation
- With an attached custom memory store marked for this agent, the prompt asks for weekly measurements to be kept for trend and forecast, read only after the run's own reads, re-checked against a fresh read, and never used as current evidence
- The prompt asks the agent to take targets from a `performance-targets` memory, the request, an Application Signals SLO or the threshold that made the finding, and never to ask questions
- The prompt asks the agent to treat specialist and connected-system answers as hypotheses, to quote a FinOps figure as the specialist's estimate, to read AWS data only through `use_aws`, to call non-AWS tools only when they read, and not to call other custom agents or remote agents
- The prompt allows no write to customer resources; its writes are one artifact, new Recommendations, at most one notification, and the agent's own memory store
- Run in a lab (13 runs; two of the eleven cases twice); what the lab showed, where the agent slipped and what was not tested are in README Limits
