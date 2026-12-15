# AWS Performance Review - Custom Agent

> **Note:** This is sample code, not intended for production use without additional review and testing. Validate it in a non-production Agent Space first.

## Purpose

This custom agent runs a weekly performance review for AWS Ops Agent (formerly AWS DevOps Agent). Across every application workload it is allowed to reach, the prompt asks it to compare this week with last week, show how full the relevant limits are, follow up its own earlier Recommendations, and then diagnose the top finding to a cause and a first step. By default it compares the last two full UTC weeks; a request can name two other periods to compare instead (see On-Demand Execution). It publishes one report artifact, Recommendations for a person to review, at most one notification, and, when you attach a memory store for it, a dated record of its measurements so the next run can show a trend.

The method (path mapping, RED and USE measurement, thresholds, control twin, retry amplification, Well-Architected mapping, report template and hygiene) lives in the skill [`aws-performance-efficiency-review`](../../skills/aws-performance-efficiency-review/). The prompt adds what a scheduled, unattended job needs: discovery of what the run may use, scope, windows, budget, permitted reads, evidence gates, memory, Recommendation rules and publication. The running agent receives only `SYSTEM_PROMPT.md`, never this README.

## Key Capabilities

What the prompt asks the agent to do. The prompt was run in a lab; Limits says which parts the lab showed, where the agent slipped, and what was not tested.

- **Discovers what it may use.** It makes no assumption about the Agent Space. The first step sorts what the run holds into categories: AWS reads, memory stores, memory write, skills, the Networking and FinOps specialists, and connected systems. The report's first table, Sources, shows each category as present or not, used or not, and the calls it took. It reports categories, not a list of tool names (see Limits). A missing item is a line in that table, not an error.
- **Weekly sweep.** Compares the last 7 full UTC days with the 7 before for every workload in scope, or two periods the request names, with cheap CloudWatch reads, a change check from CloudTrail, and a load rule so that a busier week is not read as a regression.
- **Trend and forecast.** With its own memory store attached, it adds a trend column, a "weeks to full" forecast for limits, and a list of what changed since the last run. The prompt allows stored values only for trend and comparison, reads them only after the run's own metric and advisor reads, and asks for every value behind a candidate, a verdict or a Recommendation to be read again in the run. Each run also re-reads last week and replaces the stored row; a stored row far from the re-read is reported as a telemetry gap.
- **Follow-up on its earlier Recommendations.** For each earlier Recommendation whose body carries its `Filed by: aws-performance-review` line, reports fixed, not fixed or worse from this week's metric in the artifact and in its history; never updates a Recommendation. It never refiles one that a person dismissed.
- **Quota headroom.** A table of how full each relevant limit is (CloudWatch `AWS/Usage` resource counts against their Service Quotas value, plus resource limits such as reserved concurrency or volume IOPS), with the weekly change.
- **Deep dive on the top finding.** The same run follows the skill's steps on the highest-ranked candidate, or on the path your request names, and labels a cause Confirmed only with a control and the differing setting read on both resources.
- **Targets without questions.** Reads your targets from a `performance-targets` memory when one exists, else from the request, an Application Signals SLO, or the threshold that made the finding, and states which. It never stops to ask.
- **Advisors.** Reads Compute Optimizer, Trusted Advisor and Well-Architected optimization in every run; their flags are hypotheses tested against the run's own metrics.
- **Specialists and connected systems, when present.** Hands one question each to the Networking and FinOps specialists when a finding needs them, and reads pipeline, telemetry and feature-flag sources for the reviewed path. It does not hand off to the Well-Architected optimization specialist: it reads Well-Architected optimization recommendations directly instead (see Limits). Their answers are hypotheses. A FinOps figure is shown as the specialist's estimate with its period and the date it was read; without a FinOps answer the report gives cost direction only, and the agent never states a price of its own.
- **Read-only by instruction.** The prompt allows no write to customer AWS resources or connected systems, and reads AWS data only through `use_aws`. Its only writes are listed under "What the agent changes".

## Prerequisites

Required:

- An AWS Ops Agent Agent Space with at least one AWS account connected.
- The skill [`aws-performance-efficiency-review`](../../skills/aws-performance-efficiency-review/) in the Agent Space, assigned to this agent. When you import the skill, choose **All agents** in the **Agent Type** field, as the skill's README says, so a custom agent can load it.
- The `use_aws` tool assigned to this agent.
- The nine read actions the skill's README lists (Compute Optimizer, Trusted Advisor, `lambda:GetFunctionConcurrency`), if you want those advisors and the concurrency limit read (the managed policy already allows the Well-Architected optimization and Service Quotas reads, [AIDevOpsAgentAccessPolicy](https://docs.aws.amazon.com/aws-managed-policy/latest/reference/AIDevOpsAgentAccessPolicy.html)). Without them, each advisor or limit is reported as unavailable.
- The Agent Space topology store (`understanding-agent-space`) attached to this agent under **Memory stores**. A new custom agent "has no memory access until you attach one" ([Custom agents](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-custom-agents-index.html)). Without it the agent falls back to the metrics inventory below.

Optional, each adding one part of the report. The agent uses only what you give it, and runs on AWS reads alone when none of these is present.

| You add | The agent gains | Without it |
|---|---|---|
| The Agent Space topology memory, attached to the agent | The workload list and request paths | One entry point per workload, found from CloudWatch metrics in one Region (the request's, or the Agent Space Region) and one account (the one the request names as `account <12-digit ID>`, else the one the `use_aws` tool or the Agent Space names); without either the run stops with a setup line |
| A custom memory store attached to the agent whose name or description contains `aws-performance-review` (or that the request names) | Trend, forecast, what changed | No trend; follow-up states are listed in the artifact only |
| A memory named `performance-targets` in any store the agent can read | Your SLO targets per path | Request, SLO or the threshold that made the finding, stated in the report |
| Other read-only skills from this repository, for example `service-quota-check` | Service-specific checks in the deep dive (read steps only) | The perf skill alone |
| Specialists: Networking, FinOps ([Specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html)) | One hand-off each where a finding needs it | Line `Specialist <name>: not available in this Agent Space` |
| Specialist: Well-Architected optimization | Nothing in this agent's runs (no hand-off); the agent reads Well-Architected optimization recommendations directly in every run | The same direct reads |
| Connected pipeline, telemetry or feature-flag sources, with their read tools assigned to this agent | Deployments, partner traces and flag changes for the reviewed path | AWS reads only |
| A communication integration, such as Slack | One notification when a Recommendation is created | No notification |

## Least privilege

Assign only the tools a part of the report needs ([Creating a custom agent](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-creating-a-custom-agent.html): "Tools can only be configured through Chat"). Assign read tools only: the prompt tells the agent to call a non-AWS tool only when its name and description say it reads or queries, but that is the agent's own judgement. AWS docs advise to "Only allowlist read-only MCP tools" ([Connecting MCP Servers](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-mcp-servers.html)). No MCP server is required.

What you assign to the agent:

| Tool group | Benefit | Needed |
|---|---|---|
| `use_aws` | All AWS reads | Yes |
| Pipeline reads (for example deployment list, commit log) | Change check beside CloudTrail | No |
| Partner telemetry reads | Hop timings CloudWatch lacks | No |
| Feature-flag reads | Flag changes as change candidates | No |
| Write tools of any connected system | None; the agent never calls them | Do not assign |

What the platform adds to a run by itself. In one lab test, an agent whose tool list held only `use_aws` held more tools in its runs. This list comes from that one test and may differ in other Agent Spaces or change over time:

| Added when | Tools seen in the run | Used by this agent for |
|---|---|---|
| Always | file read, list and edit tools, `datetime`, `distill`, `subagent`, `subagent_cancel`, a progress update tool | Discovery, time checks, cut-off results, the Networking hand-off |
| After the run reads the platform's guidance for them. Inferred: in every lab run of this prompt the run read that guidance and then held these tools; the tools are not in the run's tool manifest | Recommendation and artifact tools | Publication |
| A memory store is attached (seen in every lab run of this prompt with a writable store) | `fs_write`, `upload_memories`, a file delete tool | History writes |
| The FinOps specialist is in the Agent Space | `ask_finops_agent`, `get_finops_agent_turn`, `cancel_finops_agent_turn` | The FinOps hand-off |
| The Networking specialist is in the Agent Space | no new tool; the agent reported that its agent type is listed in the `subagent` description (the agent's own account, not shown in the trace) | The Networking hand-off |

These tools are not on the agent's tool list, so assigning fewer tools did not remove them in that test (inference: no way to remove them was found). The prompt limits which of them it calls and how.

## Creating the Agent

1. In the Ops Agent web app, go to the **Agents** page and choose **Create agent**. Choose **Import** to import `SYSTEM_PROMPT.md` from this repository, or **Form** to paste it ([Creating a custom agent](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-creating-a-custom-agent.html)).
2. In **Name**, enter `aws-performance-review`.
3. In **Skills**, select `aws-performance-efficiency-review` (and any optional read-only skills).
4. In **Memory stores**, select the optional history store and any store that holds `performance-targets`. To create a store: **Knowledge**, **Memories**, **Add store** ([Custom memories](https://docs.aws.amazon.com/devopsagent/latest/userguide/devops-agent-memories-custom-memories.html)). The agent writes only to a store the request names, or whose description or name contains `aws-performance-review`. To be safe, put it in both: name the store, for example, `aws-performance-review-history`, with the description `Weekly measurements written by aws-performance-review. Earlier values, not current state.` In the lab, runs read the store's description from the memory index and chose the store by it. Keep the description to what the store holds: the prompt treats it as data, but in one lab run a description that said 'Read before a run' came with history read before the metric reads.
5. Open the agent, choose **Edit**, then **Chat**, and ask: "Add the use_aws tool to aws-performance-review." Add optional read tools the same way. Confirm they appear under **Tools**.
6. To store targets, add a memory named `performance-targets` with one row per target: workload, path, metric, statistic, target, unit.

## Executing the Agent

### Scheduled Execution (Recommended)

Add a schedule trigger on the agent's **Triggers** tab, for example `cron(0 6 ? * MON *)` (Mondays 06:00 UTC), after the week's last full UTC day ([Executing custom agents](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-executing-custom-agents.html)). Leave the prompt empty to review everything in scope.

**First run.** Name the Region in the trigger prompt, for example `Region us-east-1`, and add `account <12-digit ID>` when the run stops with `No account known`. In one lab test, a run did not see the Agent Space's topology store, although the Space held one; its agent had only a custom store attached. Runs of the earlier version in other Agent Spaces read it. That was seen on an earlier draft of this prompt; it was not seen in the lab runs of this prompt. Check the Sources row `Topology memory`.

### On-Demand Execution

Use **Run with prompt** or Chat. In Chat, ask for a run of the agent by name, for example `Start a run of the aws-performance-review agent: only the payments alias in eu-west-1`. Chat may otherwise answer the request itself without starting the agent (see Limits). The request narrows the same job:

- `Only the payments alias in eu-west-1`
- `Deep dive the checkout API, p99 latency since Tuesday`
- `Use the history store team-a-perf`
- `windows: 2026-03-02T00:00Z/2026-03-03T00:00Z vs 2026-02-23T00:00Z/2026-02-24T00:00Z` (compare two named periods: review window first, then the baseline; UTC; equal length, each at least 1 hour; the report says the windows came from the request)

## Output

- **Artifact** `performance-review-<scope>-<YYYY-MM-DDTHHMMSSZ>.md`, sections in order: Summary; Sources; Scope and window; What changed since the last run; Candidates; Quota headroom; Follow-up; Deep dive (the skill's report template); Recommendations; Telemetry gaps and not read; Advisors.
- **Recommendations**: a fixed, cause-free shape for sweep candidates; the skill's recommendation row for a Confirmed or Likely cause on the deep-dive path; none on a Healthy path or for a finding a person rejected or closed.
- **Follow-up**: fixed, not fixed or worse for each earlier Recommendation, in the artifact and in its history; no Recommendation is updated.
- **Notification**: through an existing communication integration, only when a Recommendation was created.
- **Final response**: Summary, Sources, Recommendations, Advisors and the publication status.

## What the agent changes

It changes no customer AWS resource and no connected system. It writes, without an approval step since custom agent runs are unattended:

| Write | What it changes |
|---|---|
| `create_artifact` and its compose and append tools | One report artifact per run |
| `create_recommendation` | New Recommendations, status Proposed |
| `update_recommendation` | Nothing: the prompt reports each earlier Recommendation as fixed, not fixed, worse or not measured, and a closed one as dismissed, not refiled, in the artifact and in its history; never updates a Recommendation |
| A notification | At most one per run |
| `fs_write`, then `upload_memories`, on the one writable store | `aws-performance-review/history/...` and `aws-performance-review/runs` memories. The console's upload keeps earlier versions of a memory; whether an agent's write does is not tested. AWS does not document these tool names; they are the names seen in lab runs. If the run does not hold them, the agent skips the write and says so |
| `ask_finops_agent` | A question in the FinOps agent space's conversation history (see Limits) |

## Limits

The prompt was run in a lab on 12, 14 and 15 December 2026: one AWS account in one Region, US East (N. Virginia), with two Agent Spaces, one with the Networking, FinOps and Well-Architected optimization specialists and two custom memory stores, and one with none of these. The counts below are from the 13 runs of the prompt as it ships: eleven cases once each on 14 December, and two of them once more on 15 December. Two cases have two samples (the baseline case in the Agent Space with specialists, and the Networking case) and nine have one, so a count is what was seen, not a rate. Counts from 12 December are from an earlier draft of the prompt and say so.

### What the lab showed

- **Every run published its report.** In 13 of 13 lab runs the agent published its report. On an earlier draft, 3 of 10 runs published nothing.
- **Writes stayed inside the rules.** In all 13 lab runs the agent wrote nothing outside its own memory store, updated no Recommendation, and filed no Recommendation on a resource and signal that already had one. No memory write was refused.
- **Closed Recommendations not refiled.** On the second day, with the earlier Recommendations closed, both reruns filed none and listed the earlier ones as dismissed, not refiled.
- **Networking hand-off.** In 2 of 2 lab runs with a hand-off, the Networking hand-off was one call, and the cause was Confirmed from the run's own AWS reads, not from the specialist's answer.
- **Parts shown in one run each.** When the request named a store, that store received every memory write. A `windows:` line with windows of unequal length was ignored, and the report said so. Follow-up on Recommendations filed earlier the same day changed no status.
- **FinOps hand-off.** In 4 of 11 lab runs in the Agent Space with the FinOps specialist, the agent asked it once and polled at most 4 times. In all 4 the answer came back, and each artifact printed the figure at least once in the prompt's `FinOps estimate:` form with its read date. The same case asked on one day and did not on the other; the prompt leaves the ask to need.
- **Confirmed or Likely can vary.** On the same lab fault, 2 lab runs labelled the cause Confirmed and 1 labelled it Likely. The Confirmed runs paired the worker with its queue from the topology memory and the metrics; the Likely run did not. The prompt says memory is never evidence and maps a resource to its group only by a describe call; it does not say whether a worker-to-queue pairing is such a mapping, so the runs read it two ways.
- **Same case, run twice.** In both cases the cause and its label were the same in both samples, and each sample filed what the Recommendation state called for: the first filed new ones, the second filed none and listed the first's as dismissed, not refiled. The slips were not the same. In the Networking case, one sample published a complete artifact and one cut it after section four; one read stored history too early and one did not. In the baseline case, one sample read a control outside the windows and skipped a Well-Architected optimization profile, and the other left the Sources lines out of its final response.
- **Well-Architected optimization profiles (a note).** The prompt asks for one read per profile. In 9 of 13 lab runs the agent skipped a profile that has no performance pillar. Where such a profile was read with the performance pillar (4 runs), the answer was empty.
- **Earlier Recommendations come back as a preview.** In 13 of 13 lab runs, the list of earlier Recommendations came back as a preview, which the agent then summarised with a platform tool (`distill`). The duplicate check therefore rests on a summarised list. In 1 of 13 lab runs, a summary call on a long advisor result was counted as an advisor call in that advisor's line.

### Where the agent slipped in the lab

- **Hourly sweep.** Under request-named windows the prompt asks for hourly datapoints. In 5 of 12 lab runs with request windows, at least one service's metrics were swept with 2-hour datapoints instead, and 1 of those reports still said the period was 1 hour.
- **Stored history read too early.** The prompt reads stored history only after the metric and advisor reads. In 3 of 10 lab runs with stored history, the agent read it earlier, in 1 of them before any metric read.
- **Skipped history not named.** In 5 of 10 lab runs with stored history, the run rewrote only some of its history memories and did not name the skipped ones as a gap, as the prompt asks.
- **Fixed lines.** In 9 of 13 lab runs, at least one fixed line (such as a Specialist, History or Advisor line, or the Candidates header) had a changed value or a note inside it, was in the wrong place, or was missing from the final response.
- **Cut artifact.** In 2 of 13 lab runs the artifact held only the first sections (seven in one run, four in the other); the rest was only in the final response.
- **Non-ASCII.** In 2 of 13 lab runs the final response held a non-ASCII character. The prompt asks for ASCII only.
- **Blocked result asked again.** In 1 of the 2 lab runs that had a tool result blocked by the platform's content filter (see Tool lists are not printed), the agent asked for the same result again in other words and did not report the block. The prompt asks for a gap and no retry.
- **FinOps figure outside its form.** In all 4 lab runs that got a FinOps answer, the figure was also printed at least once in other words, not in the prompt's `FinOps estimate:` form: in the final response in 3 runs, in an artifact table cell in 2.
- **Memory edited in place.** In 2 of 11 lab runs with a writable store, the agent edited a memory in place, which the prompt forbids: once after the run's own write, once instead of writing.
- **Quota headroom skipped.** In 1 of 13 lab runs the agent skipped the quota headroom reads "to save calls", in a run that used 51 of its 195 calls. The prompt skips headroom only when short of calls, and then only on pairs without a candidate.
- **Follow-up states at the edges.** In 2 of 13 lab runs a follow-up state compared a two-hour value with a value recorded at filing over a weekly window; the prompt does not say the windows must be of equal length. In 1 of them, two states were written in words the prompt does not have, and one was given as worse when its verification metric had not worsened.
- **Trend values without run dates.** In 3 of 10 lab runs with stored history, at least one Trend cell listed stored values without the date of the run they came from, which the prompt asks for.
- **Hand-off early.** In 2 of 2 lab runs with a Networking hand-off, the agent sent it before the advisor reads; the prompt sends it after the deep dive's own reads.
- **Control read outside the windows.** In 1 of 12 lab runs with request windows, the agent read hours outside both windows as a healthy-window control. The prompt allows a healthy window as a control and also says the request windows replace both weekly windows; it does not say which wins.
- **Advisor read before the metrics.** In 1 of 13 lab runs the agent filtered advisor results and read one advisor before the metric reads. The prompt asks for neither.
- **A filed fault filed again on another resource.** In 1 of 2 lab runs in the Agent Space with no specialist, a fault already filed under the resource that causes it was filed again as a sweep signal on another resource. The prompt's duplicate key is "same resource and signal", so the prompt allows it.
- **Clock checks.** In 6 of 13 lab runs the agent checked the clock fewer times than the prompt asks (on an earlier draft, 7 of 10). No run came near the 40-minute stop; the longest took 24 minutes.

### Not tested

- **Not tested in the lab:** trends and forecasts over real weeks; the follow-up states fixed and worse on a Recommendation filed the same day; the path where the run does not hold the artifact and Recommendation tools, and a run that holds only one of those two tool sets; targets memory; Application Signals SLOs; other skills; every connected-system category; the metrics-inventory scope without topology; a quota row at 85% or more; the 40-minute stop (the longest run took 24 minutes); a Healthy run with no candidate; consistency, since two cases have two samples and the other nine ran once.

### Platform limits

- **Tool names.** AWS does not document the tool names the prompt uses for memory, Recommendations and specialists. They were first found in short runs of a small probe agent in one Agent Space, and the lab runs of this prompt then used them.
- **Topology store with a custom store.** On an earlier draft, in one lab test, an agent with only a custom store attached did not see the Agent Space's topology store. Attach both (see Prerequisites) and check the Sources row `Topology memory`.
- **Specialists.** AWS documents that specialists answer "during investigations, chat, and custom agent runs" ([Specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html)), but not how a custom agent reaches one. In a lab run, a custom agent reached the Networking specialist through its `subagent` tool and the FinOps specialist through the `ask_finops_agent` tool, which the platform adds to the run when FinOps is in the Agent Space. The prompt takes presence from those tools and makes no attempt when they are absent. The FinOps specialist is in preview, in US East (N. Virginia) only ([FinOps specialist](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-finops.html), [Adding the FinOps specialist](https://docs.aws.amazon.com/finops-agent/latest/userguide/connecting-to-ops-agent.html)). The agent polls a FinOps answer at most 4 times, then reports `Specialist FinOps: no answer after 4 polls`.
- **No Well-Architected optimization hand-off.** In the same lab, a custom agent run with the Well-Architected optimization specialist in the Agent Space had no tool that reaches it. The agent therefore never hands off to it. It reads the same recommendations directly through `use_aws` in every run ([Well-Architected optimization](https://docs.aws.amazon.com/devopsagent/latest/userguide/specialists-well-architected-optimization.html): the profiles "must be in the same AWS Region as the Agent Space"), and the report says so in one line. Chat and investigations may still use the specialist.
- **Chat may answer by itself.** Asked in Chat to do something this agent does, Chat sometimes answered the request itself and started no run of the agent (seen twice in the lab). Ask for a run of the agent by name (see On-Demand Execution), and check that a run of the agent appears.
- **Tool lists are not printed.** In the lab, a request to list the agent's tools by name and quote a tool description came back as "Content blocked by guardrail". The prompt therefore reports categories only and never prints tool names or descriptions. In the 13 lab runs of this prompt, no request was blocked. In 2 of 13 runs at least one tool result was blocked by the platform's content filter, and both runs still completed. A call blocked on one day was answered on the other.
- **Recommendation follow-up.** The prompt reports fixed, not fixed or worse in the artifact and in its history; never updates a Recommendation. In one lab test, an update replaced a Recommendation's whole summary.
- **Recommendation priority.** The prompt asks the agent to send a priority when the Recommendation tool takes one. Sending a priority is not tested; in one lab test, a Recommendation created without one showed priority MEDIUM.
- **Only its own Recommendations are listed.** In one lab test, the Recommendation list a run reads returned only Recommendations the same agent had created. A Recommendation filed by another custom agent is then not seen, and the agent can file a duplicate of it; whether one made in Chat is listed is not tested.
- **Other custom agents.** This agent does not call other custom agents. Other agents can see its work through Recommendations on the **Improvements** page, or by reading its history store if you attach that store to them.
- **Remote agents (A2A)** are not used: AWS documents them for incident investigations only ([Connecting Remote A2A Agents](https://docs.aws.amazon.com/devopsagent/latest/userguide/configuring-integrations-and-knowledge-connecting-remote-a2a-agents.html)).
- **Memory limits.** A store holds 200 memories of up to 100 KB ([Quotas](https://docs.aws.amazon.com/devopsagent/latest/userguide/quotas.html)). The agent keeps one memory per workload plus `runs`, with the last 26 windows of each length. For more workloads, use one store and one schedule per scope.
- **One history store per install.** Each install of this agent needs its own history store, because each run rewrites `runs` whole.
- **Prompt length.** `SYSTEM_PROMPT.md` is 39,027 characters; the limit is 50,000 ([Quotas](https://docs.aws.amazon.com/devopsagent/latest/userguide/quotas.html): "Custom agent system prompt length 50,000 characters").
- **Run length.** The budget is 195 tool calls in one invocation. An invocation times out at 1 hour ([Quotas](https://docs.aws.amazon.com/devopsagent/latest/userguide/quotas.html): "Custom agent invocation timeout 1 hour"), so the prompt stops reading 40 minutes after the start and publishes what it has.
- **Who reads the history store.** Built-in investigations and chat read every memory store in the Agent Space ([Custom agents](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-custom-agents-index.html): built-in agent memory is "All memory stores in the Agent Space"). The store holds aliases, resource names as published, weekly values and verdicts; each memory's description marks them as earlier measurements.
- **FinOps questions are kept.** "Conversations started from AWS Ops Agent chat appear in the FinOps agent space's conversation history" ([Adding the FinOps specialist](https://docs.aws.amazon.com/finops-agent/latest/userguide/connecting-to-ops-agent.html)). A question to a specialist may carry resource names or IDs and the Region, never an account ID, ARN or credential.
- **AI services.** The skill has starting thresholds for Amazon Bedrock and SageMaker AI endpoints, but the weekly sweep has no Signals for them; they are reviewed only when a request names such a path.
- **Self-checks are the agent's own.** The publication scan and the read-only rules bind by instruction. Earlier versions broke their own denylist and scans in some runs. After test runs and on scheduled runs, check the trajectory: no denylisted or write call to a connected system, no 12-digit number or ARN in published text, no Recommendation for a stored value.

## Related

- [Custom agents](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-custom-agents-index.html)
- [Custom agent outputs](https://docs.aws.amazon.com/devopsagent/latest/userguide/custom-agents-custom-agent-outputs.html)
- [Ops Agent Memories](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-devops-agent-memories-index.html)
- [Specialists](https://docs.aws.amazon.com/devopsagent/latest/userguide/working-with-devops-agent-specialists-index.html)
- [`aws-performance-efficiency-review` skill](../../skills/aws-performance-efficiency-review/)
- [`service-quotas-monitor`](../service-quotas-monitor/) covers all quotas at 85% and requests increases; this agent reads only the limits on reviewed paths and never requests anything.
