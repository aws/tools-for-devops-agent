# Recording and scope checks

## Recorder checks

| Check | Healthy | Problem |
|---|---|---|
| Recorder exists | At least one recorder | None found. Config is not recording in this region |
| Recorder status | Recording is on | Stopped or failed. Results are stale |
| Last status | Recent successful delivery | Failure or long gap. Say how long and what the status text says |
| Resource types | All supported types, or a list that covers the rules in scope | A rule's resource type is not in the list. The rule shows no data |
| Global types | Recorded in one intended region | Recorded in none, or duplicated in many regions, which can double cost |

## Why a rule may show `INSUFFICIENT_DATA`

| Cause | How to confirm |
|---|---|
| Resource type not recorded | Recorder resource type list |
| Periodic rule has not run yet | Rule's trigger type and last evaluation time |
| No resources of that type exist | Resource counts for the type |
| Rule is new | Rule creation time |
| Evaluation failed | Rule's last error information |

## Scope traps

- A rule scoped by tag or resource ID will not evaluate other resources
- Excluded accounts or regions in a conformance pack deployment never appear
- Without an aggregator, only the current account and region are visible
- An aggregator authorized for some regions only shows those regions

## Multi-account views

When an aggregator exists, use the aggregate compliance views and report accounts and regions that are not covered or are not authorized. If none exists, state that only the current account and region were reviewed.

## Wording

- Say "provisional" for any result under a stopped or incomplete recorder
- Say "not evaluated" instead of "compliant" for `INSUFFICIENT_DATA`
- Never claim an account is compliant. Say which rules and resource types were checked
