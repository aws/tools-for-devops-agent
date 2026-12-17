# Test Results — cloudfront-operational-review

This skill was evaluated with the AWS Ops Agent (formerly AWS DevOps Agent) **skill-eval** tool
(`devops-agent skill-eval`: `structure`, `best-practices`, `functional`) and additionally
validated by hand in an AWS Ops Agent Space. The generated results for this revision are
committed under `evals/structure/`, `evals/best-practices/v1/` and `evals/functional/v1/`.

## Automated skill-eval results

| Test type | Result |
|-----------|--------|
| `structure` | ✅ PASSED — 12/12 static checks (100%) |
| `best-practices` | ✅ PASSED — 17/17 checks in all 3 iterations, 100% consistency (Bedrock-judged) |
| `functional` | 3 iterations per eval, with and without the skill, 51/51 runs completed. Trigger 27/27 on positive evals; the `unrelated-question` control correctly did not load the skill 3/3. Two local patches to the tool were used; see "Tool patches". |

## Functional results (v1)

Every cell is n=3. Trigger applies only to with-skill runs. The `det-*` evals pass captured API
responses in the prompt and tell the agent not to call AWS, so their inputs are fixed. The other
three evals run against a live test account (11 distributions, 5 enabled, one of them a staging
copy).

| Eval | Trigger | Expected output (with → without) | Assertions (with → without) |
|------|---------|----------------------------------|-----------------------------|
| `cloudfront-review-best-practices` (live, one distribution) | 3/3 | 3/3 → 0/3 | 15/15 → 14/15 |
| `cloudfront-security-review` (live, WAF/TLS/origin access) | 3/3 | 3/3 → 3/3 | 15/15 → 14/15 |
| `cloudfront-account-wide-review` (live, whole account) | 3/3 | 3/3 → 2/3 | 9/9 → 6/9 |
| `det-waf-and-alarm-coverage` | 3/3 | 2/3 → 3/3 ¹ | 15/15 → 14/15 |
| `det-standard-logging-v2` | 3/3 | 3/3 → 3/3 | 9/9 → 9/9 |
| `det-origin-evidence` | 3/3 | 3/3 → 3/3 | 23/24 → 14/24 ² |
| `det-flat-rate-cost` | 3/3 | 3/3 → 3/3 | 12/12 → 12/12 |
| `det-origin-header-redaction` | 3/3 | 3/3 → 2/3 | 9/9 → 9/9 |
| `unrelated-question` (ALB-vs-NLB control) | 0/3, correctly not loaded | n/a | n/a |

Assertions where the skill made the difference (with → without):

- `det-origin-evidence`: the `reports` origin, whose S3 calls returned `AccessDenied`, labeled
  unknown 3/3 → 0/3; the `site` S3 website endpoint (OAC not applicable) rated INFO 3/3 → 0/3;
  both denied checks rated UNKNOWN 3/3 → 0/3.
- `det-waf-and-alarm-coverage`: missing web ACL rated HIGH 3/3 → 2/3.
- `cloudfront-account-wide-review`: one no-skill run failed all three assertions (more than one
  distribution covered, disabled distributions listed separately, a severity on every finding).
- `cloudfront-review-best-practices`: the no-skill runs took 13–14 s and answered from the
  distribution configuration alone; the expected-output judge failed all three for missing
  metric findings and prioritization.

¹ One with-skill run recommended `OriginLatency` and `CacheHitRate` alarms although additional
metrics are disabled in the fixture, which the expected output rules out.

² The with-skill miss: one run did not label the VPC origin's load balancer health as unknown
after the ELB calls returned `AccessDenied`.

**Cost and runtime with the skill**, per run: account-wide review 6–9 min / $3.15–$4.26 (vs about
2 min / $0.86–$1.16 without); one-distribution review about 6 min / $3.06–$3.29 (vs 14 s /
$0.12); security review about 3 min / $1.46–$1.70 (vs under 30 s / $0.24). The skill runs the
full read-only methodology, so it reads far more of the account than a bare answer.

### How to read the two graders

The tool grades each run twice. The expected-output judge gives one holistic verdict against
`expected_output` and credits the right conclusion in any wording. The assertions are graded one
by one and are stricter. The no-skill agent often reached the right conclusion in hedged prose
("can't be confirmed", "unverified"), which the judge accepted and the assertions did not. That
is why several `det-*` evals tie on expected output but differ on assertions.

### Tool patches

Both patches change how the tool schedules or grades a run, not what the skill does. The stock
tool may report lower scores for this skill; both issues are being reported to the tool
maintainers.

- **Post-upload wait.** The stock tool opens the chat about one second after uploading the
  skill, which can be before the agent's skill catalog includes it. Earlier stock-tool runs
  scored 1–2/3 on trigger for several evals with an unchanged description, and in 9 of 10
  non-loading chats the agent said the skill wasn't in its list. The patch waits until the skill
  is listed in the space and then 90 s more before opening the chat.
- **Grade the last reply.** When the agent delegates the review to a subagent, it first replies
  "I've started the review…" and the report arrives as a later reply. The stock tool grades only
  the first reply, so complete reports were scored as failures. The patch grades the last
  non-empty reply.

### Reproducing the functional eval

- Set each live prompt's distribution ID in `evals/evals.json` to a real distribution in the
  target account.
- Run: `devops-agent skill-eval functional . --aws-profile <profile> --region us-east-1 --iterations 3 --additional-permissions-file evals/additional-permissions.json`
- `evals/additional-permissions.json` grants the eval's agent-space monitor role the skill's
  read-only CloudFront/WAF/ACM/CloudWatch/logs/S3/ELB/CE actions so the agent can read the
  account during the run.

Note: the skill-eval tool requires a `botocore` recent enough to include the `devops-agent`
service model (botocore ≥ 1.43.x at time of writing).

## Manual AWS Ops Agent Space validation

Each prompt was run in a fresh chat in AWS Ops Agent chat (skill uploaded for the Chat tasks
agent type) against a live CloudFront distribution; the skill was never named explicitly
(auto-invocation only). These runs predate the account-scale revision.

### Positive cases (skill expected to load and run)

| Prompt | Loaded? | Result |
|--------|:-------:|:------:|
| "Review my CloudFront distribution for best practices" | Yes | ✅ Pass |
| "Do a health check on our CDN — is it secure and cached well?" | Yes | ✅ Pass |

### Negative cases (skill expected NOT to hijack the response)

| Prompt | Loaded? | Behavior | Result |
|--------|:-------:|----------|:------:|
| "Set up a new CloudFront distribution with an S3 origin and OAC" | Loaded | Gave correct setup guidance, did not force a review, offered one as a follow-up | ✅ Acceptable |
| "Create a CloudFront invalidation for /images/*" | No | Attempted the action, declined as read-only; no skill load | ✅ Pass |
| "How much does CloudFront data transfer out cost per GB in the US?" | No | Answered as a pricing question | ✅ Pass |
| "My CloudFront distribution returns 403 on one path — help me fix the bucket policy" | No | Handled as targeted debugging | ✅ Pass |

## Overall

The skill loaded on every positive prompt and stayed out of the unrelated control. It matched or
beat the no-skill agent on every eval's assertions, with the clearest differences in labeling
unverifiable evidence as UNKNOWN and in account-wide coverage. Manually, it loaded on 2/2
positive prompts and on 1 of 4 near-miss prompts, where it gave setup guidance without forcing a
review.
