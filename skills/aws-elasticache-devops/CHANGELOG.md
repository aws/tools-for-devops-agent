# Changelog

## 1.1.0

- Runbook for memory pressure (`references/runbook-memory-pressure.md`), in two parts.
  Node-based caches: a collect-once table and a decision flow (is memory the problem,
  one shard or all, dataset or overhead, what the application sees, fragmentation), with
  one section per cause giving its evidence, fix and what does not help: memory on one
  shard, big keys, buffer overhead, a dataset that outgrows the memory, writes rejected
  with `OOM`, evictions, fragmentation and swap. Serverless caches: their own collect
  table, decision flow and causes (data storage maximum, one slot near its 32 GB limit).
  Every fix is operator-run. `SKILL.md` routes the reported symptom and the memory alarm
  metrics to it (Step 2).
- `references/instruction-error-replies.md` points the `OOM` reply to the new runbook.
- Two fixes of the memory pressure runbook can be applied by the agent after the
  operator's approval, each with a pre-check, verification and rollback: raising a
  serverless cache's data storage maximum (`ModifyServerlessCache`) and setting
  `activedefrag` in a custom parameter group (`ModifyCacheParameterGroup`). Every other
  fix stays operator-run, and each says why.
- `README.md`: the non-production disclaimer is now the last section, as in other skills.
- `SKILL.md`, `README.md`: the product name is AWS Ops Agent (formerly AWS DevOps Agent).

## 1.0.0

- Initial version: root-cause analysis for ElastiCache incidents, with reference files
  for deployment discovery, ElastiCache for Valkey OpenTelemetry metrics (PromQL),
  classic CloudWatch metrics, events and CloudTrail changes, parameters, slow and engine
  logs, engine commands for the operator, and engine error replies.
- Runbook for latency increase and command timeouts
  (`references/runbook-latency-and-timeouts.md`), in two parts. Node-based caches: a
  collect-once table and a decision flow (inputs from the client, server side or not,
  the network and client branch, the in-server causes), with one section per cause
  giving its evidence, fix and what does not help. Serverless caches: their own collect
  table, decision flow and causes (usage limit, scaling speed, primary in another AZ,
  expensive commands, hot slot, large values or few connections, service-side events),
  because most node-based signals are not published for serverless. `SKILL.md` routes
  the reported symptom and the alarm metric to it (Step 2).
- Safety rules for every investigation: classic metrics where OpenTelemetry has no
  equivalent, no data-losing fix without the condition that the data is safe to lose,
  only engine commands that do not hurt the node, and no capacity change for a hot key,
  an unbounded collection or a client-side cause.
- Approval-gated mitigation (Step 7): when the operator asks in chat, the agent proposes
  the one directed action in the confirmed cause's runbook entry, with a pre-check,
  applies it after approval, verifies it and reports the rollback. General rules are in
  `references/instruction-propose-mitigation.md`.
