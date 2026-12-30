# Mitigations the agent can apply after approval

Read this file in Step 7, only when the operator asks you to apply a fix. The mitigation
for a confirmed cause is in its runbook, in the cause's "Agent can apply" entry: a single
ElastiCache API operation with its pre-check, verification and rollback. Everything else
is an operator-run action: data commands (`LTRIM`, `DEL`, `EXPIRE`), client changes,
application code, and deletions.

Applying a change needs AWS DevOps Agent directed actions: agent actions enabled on the
Agent Space, an actions role registered on the AWS account, and the operator's approval
of each action in chat. Without them, give the operator the manual steps.

## Rules

- Confirm the cause first. A mitigation for the wrong cause is worse than none.
- Apply only an operation named in the cause's "Agent can apply" entry. If the entry
  says operator-only, or the cause has none, give the manual steps.
- Change a **custom** parameter group only. Default parameter groups (`default.*`)
  cannot be modified: say so, and recommend that the operator creates a custom group
  and attaches it to the cluster.
- A parameter group can be shared by several clusters, and a change applies to all of
  them. Before changing it, list the clusters that use it
  (`describe_cache_clusters`, field `CacheParameterGroup.CacheParameterGroupName`) and
  name them in the proposal.
- Record the current value from `describe_cache_parameters` before the change; it is
  the rollback value.
- **The agent never removes capacity.** Scale-in, removing a shard, removing a replica
  and removing any node are operator-run, and so is every rollback that removes
  capacity. Give the operator the rollback command as a manual step.
