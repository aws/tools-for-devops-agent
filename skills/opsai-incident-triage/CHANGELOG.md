# Changelog
## 1.1.0
- New `references/lookalike-failures.md` with three decision trees for failures customers confuse: request-rate versus token-rate throttling (which applied quota is nearer its limit, why retries and the other quota do not help), a guardrail set too tight (a clean error ledger with a block share above baseline, and how to confirm the configuration is the cause), and service capacity errors versus account quota limits (a 503 or 529 is not a quota, so an increase does not fix it).
- Router rows, incident-signature rows, the Step 5b error-code table, common wrong answers, API quirk §11 and the guardrail metric dimensions point to the new file. `SKILL.md` gains one reference link.
- README: the signature list and usage examples cover the three cases.
- Evals: three new cases in `evals/evals.json` (`inv-request-vs-token-throttle`, `inv-guardrail-too-tight`, `inv-capacity-vs-quota`). Results for them are not yet generated.
- Review fixes: the `ThrottlingException` row says a 429 is an account quota and capacity is 503 or 529; an RPM quota exists for some models only, so read the model's Service Quotas entry; `ANONYMIZE` returns the same `stopReason` as a block, so read the guardrail trace; the "fallback model" 503 remedy is removed because the AWS error page does not list it.
- Review fixes, guardrail metrics: a guardrail attached to a Converse or InvokeModel call is reported in `AWS/Bedrock/Guardrails` `Invocations` under the `ApplyGuardrail` dimensions, once per evaluated side; the block share falls back to `stopReason` counts and the trace when `InvocationsIntervened` has no datapoints. The error-code note no longer says which metric counts a 529 and no longer lists `ModelNotReadyException` (HTTP 429) as a capacity error.
## 1.0.3
- `metadata.summary` says the skill finds the likely cause and the next step, not the root cause and the fix.
- "Answer in this chat" says to make every read in chat, CloudTrail included, without a sub-agent. The old wording led an agent to skip CloudTrail.
- README: wording matches `SKILL.md`, a "What the output contains" section with an illustrative example, and the AWS Ops Agent (formerly AWS DevOps Agent) name in the README and `references/collection-reference.md`.
## 1.0.2
- Added the `title` "Incident Triage for AI Workloads"; the README heading matches.
- New `description` and `metadata.summary`.
- Throttling and quota findings read the quota by its code instead of listing every quota.


## 1.0.1

- Author is now the aws/aws-support team.
- New summary, README heading and README introduction. No change to what the skill tells the agent.

## 1.0.0

- Evals: `inv-cross-region-latency` dropped (it scored lower with the skill than without). `incident-signature-match` asks for one reply with no status message first, and the "Answer in this chat" rule now forbids a sub-agent in a chat answer up front, where the agent reads it before delegating.
- Round-1 functional eval fixes: a chat triage runs its reads itself instead of delegating to a sub-agent, because a sub-agent can return after the turn ends and leave an interim line as the answer. Throttles are read per `ModelId` and with no dimension. Operator-reported symptoms count as evidence, so R4 no longer fires when the account is not connected; a self-hosted serving-layer 5xx across callers rules at R2 as `INFRASTRUCTURE`. Bindings are chosen per stage, so a loop in Lambda calling Bedrock is `bedrock+self-hosted-lambda`. New router and signature row for a feature failing behind a broken dependency while Bedrock metrics look normal. The description names slower calls after a Region move.
- PR #268 review items 2 and 3: corrected API action names, metric dimensions and citations in the references; eval hardening.

- When the fault sits in a dependency, the answer also says whether the feature should degrade gracefully (timeout, circuit breaker, defined fallback). Evals: `transient-vs-config-verdict` gives the provider-side evidence in the prompt; `model-available-but-unreachable` is removed (scored the same with and without the skill in two runs).
- When the loop and the model call run on different hosting, the TRIAGE line names both bindings and says that `AWS/Lambda` `Errors` cannot split client from server errors.
- Evals: the 12-digit account-ID regex ignores the documentation example IDs `123456789012` and `111122223333`.
- Evals: `self-hosted-model-locus-not-provider` and `agent-loop-on-lambda-binding` say the workload is in an account that isn't connected, so the agent triages instead of searching for it. `fa-healthy-agent-status` accepts saying no model traffic can be tied to the search runtime.
- Evals: check-id assertions are dropped from the three questions that name no account resource.

- PR #268 review item 4: `SKILL.md` body cut from 877 to 473 lines. The classifier walkthrough, the Step 5b error-code table, the common wrong answers, the severity definitions and the routing table move to `references/`; the output templates and the R3 gate move to `assets/triage-report-template.md`. `SKILL.md` keeps the checklist and the rules a correct locus needs if a reference fails to load.
- PR #268 review item 1 (IAM reads and action names):
  - IAM: new `EnableOpsaiIncidentTriage` template parameter (`bedrock:GetFoundationModelAvailability`, `bedrock:GetIngestionJob`, AgentCore status reads); `bedrock-agent:` names corrected to `bedrock:`; `iam:SimulatePrincipalPolicy` replaced by a static policy read.
- Initial release in this repository.
- Triages live model-call failures (errors, throttling, latency) and rules whether the fault is the provider, infrastructure or app.
- Renamed from the earlier incident triage skill. `Remediation owner` now names an owner track from `references/related-skills.md` instead of a skill.
- Works on its own: sibling skills are optional, with a fallback check per area in `references/related-skills.md`.
