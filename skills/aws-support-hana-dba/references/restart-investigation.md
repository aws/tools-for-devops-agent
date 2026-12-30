# Investigating a stop or restart

Use this when HANA or its host stopped. It links the database evidence to AWS and to the host logs. Everything here is read-only. Cluster behaviour (fencing, quorum) belongs to the failover and cluster owner: report what the logs show and hand the rest over.

## 1. Database evidence
- `check_hana_state_preamble`: start time, uptime, largest gaps in the statistics history.
- Samples per day over the whole history. A gap that starts at the same weekday and time every week is a schedule or a recurring trigger:

```sql
SELECT TO_VARCHAR(SERVER_TIMESTAMP, 'YYYY-MM-DD') AS DAY, COUNT(*) AS SAMPLES FROM _SYS_STATISTICS.HOST_RESOURCE_UTILIZATION_STATISTICS GROUP BY TO_VARCHAR(SERVER_TIMESTAMP, 'YYYY-MM-DD') ORDER BY DAY
```

A full day has about 1,440 samples. A day that stops early (for example 1,267 samples) means the statistics stopped that evening. This is evidence, not proof of a schedule: say "consistent with a scheduled stop (hypothesis)".

## 2. AWS evidence
- `ec2 describe_instances`: `LaunchTime` changes on every stop and start. `uptime -s` and `uptime -p` are not supported on every host: use `last -x reboot shutdown | head -6`.
- CloudTrail, through a helper that has the change-investigation skill (CloudTrail calls through `use_aws` are blocked): `StopInstances`, `StartInstances`, `RebootInstances` for the instance ids in the window, with event time, principal, source IP and user agent. Event history keeps 90 days. Read the principal:

| Principal | Meaning |
|---|---|
| A person (`assumed-role/<role>/<user>`, console user agent) | Manual action. Name the user |
| A service (`events.amazonaws.com`, `scheduler.amazonaws.com`, `ssm.amazonaws.com`) | A schedule or automation |
| The instance's own role, `aws-cli` user agent, `force: true` | The cluster's AWS fencing agent on a host: Pacemaker stopped a node, not a human or a scheduler |

Caveats: an OS-initiated shutdown or reboot writes no `StopInstances` or `RebootInstances` event. A helper's reading of the pattern (for example "cluster fencing") is a first guess: check it against the host logs before you repeat it. Fencing can be the consequence of a reboot rather than its cause.

## 3. Schedules (read-only AWS calls)
- `events list_rules` and `list_targets_by_rule`; `scheduler list_schedules`; `ssm describe_maintenance_windows`.
- `ssm describe_association` for associations named like `PatchInstall`: schedule expression, targets (a tag), operation. `ssm describe_association_executions` and `describe_association_execution_targets` show when they ran.
- `ssm list_commands` with `InvokedAfter` and `InvokedBefore` around the stop: a patch run (`AWS-RunPatchBaselineAssociation`) shows up even when no output is stored.
- `ec2 describe_tags` on the instances: tags such as `auto-stop`, `auto-start` or a patch-group tag explain which automation targets them. An account-level scheduler (for example a Lambda with start and stop rules) may target only tagged instances: rule it in or out on the tags and on CloudTrail.
- `ssm describe_instance_patch_states` can be empty even after patching; do not read that as "never patched".

## 4. Host logs that survive a reboot (root shell, read-only)
The systemd journal can be volatile (no entries from before the reboot). Logs are rotated at shutdown and compressed: lines up to the reboot can be in `/var/log/messages-<date>.xz`, not in the current `/var/log/messages`. A plain `grep` on `messages*` skips the `.xz` files, so a first search finds nothing. Use `xzcat`, change the dates, filter, cut to 230 characters and limit the lines. Do not print whole log files and do not run any cluster command here:

```bash
last -x reboot shutdown | head -6
F=$(ls -t /var/log/messages-<YYYYMM>*.xz | head -1); ls -la /var/log/messages-<YYYYMM>*
xzcat $F | grep -E '^<YYYY-MM-DD>T<HH>:' | grep -i 'reboot\|poweroff\|shutdown' | head -20 | cut -c1-230
xzcat $F | grep -E '^<YYYY-MM-DD>T<HH>:<MM>:' | grep -v 'pacemaker-based\|pacemaker-attrd\|pacemaker-schedulerd' | head -40 | cut -c1-230
grep -h -E '^<YYYY-MM-DD> <HH>:' /var/log/zypp/history | cut -c1-170 | head -25
grep -h -E '^<Mon> <DD> <HH>:' /var/log/pacemaker/pacemaker.log* | grep -v 'cib_perform_op\|Rolling back\|pcmk__\|colocated' | tail -30 | cut -c1-230
```

`/var/log/zypp/history` lists every package install with a timestamp. The pacemaker log uses `Mon DD HH:MM:SS.mmm`; `messages` uses `YYYY-MM-DDTHH:MM:SS.m+00:00`. Then run `check_hana_trace_files` for crash dumps and out-of-memory text.

## 5. Patterns in the logs
- `systemd-logind: The system will reboot at <time>!` then `System is rebooting.`: an OS reboot was requested.
- Pacemaker: `Initiating controller shutdown sequence` (a node's cluster stack was asked to stop), `Stop operation ... error` and `Updating failcount ... INFINITY` (a resource stop failed), `will be fenced` and `Requesting fencing (off)` (the cluster decided to fence), `Delaying 'off' action` (the AWS agent will stop the instance), `Peer ... was not terminated ... Timed Out` and `Stonith failed` (the fence did not finish in time).
- SAPHana resource agent: `systemd service SAP<SID>_<nr>.service is not active, it will be started using systemd` then `Transaction for ... is destructive (dbus.service has 'stop' job queued)` and `SAP Instance <SID>-HDB<nr> stop failed`: the stop of HANA failed because the system was already shutting down.

## 6. Worked example (anonymised)
This shows how the evidence fits together. It is not a finding about the system you are investigating: reach your own conclusion from your own evidence and label each link confirmed, likely or hypothesis.

Setting: a two-node HANA system under Pacemaker whose hosts stopped at the same weekday and time every week, with a statistics gap at about `<HH:MM>` UTC on those days.

Confirmed by evidence:
1. An SSM association (document `AWS-RunPatchBaselineAssociation`, operation Install, a weekly cron schedule, target tag `<tag>=<value>`) ran at `<HH:MM:SS>` UTC. Both HANA hosts carried the tag.
2. `/var/log/zypp/history` on both hosts showed package installs a few minutes after the association started.
3. `systemd-logind` logged a reboot request on each node ("The system will reboot at `<time>`"), seconds apart, a few minutes after the installs ended.
4. On the standby, Pacemaker began its shutdown, tried to stop the HANA resource, found the SAP systemd unit inactive and tried to start it. Systemd refused because the shutdown was in progress. The stop returned an error and the failcount went to INFINITY. The primary's Pacemaker then scheduled fencing of the standby through the AWS fencing agent.
5. CloudTrail showed `StopInstances` calls on the standby and then on the primary itself, minutes apart, with the primary's own instance role, an `aws-cli` user agent and `force: true`. The same pattern appeared the week before.
6. The statistics stopped at about the same time each week. A person started the hosts in the console hours later.

Conclusion (a confirmed chain with one inferred link): the weekly patch install is followed by a reboot request on both nodes at the same time, the cluster cannot stop HANA cleanly during that shutdown, and the AWS fencing agent then stops the instances (`off`, not a reboot), which stay stopped until a person starts them. The inferred link, not read from a log, is that the patch run issued the reboot requests. The next evidence to collect is the association execution history and the reboot option in the patch baseline.

What to tell the owners in such a case (describe, do not change): the association targets both cluster nodes at once and reboots them without a cluster maintenance step; patch and reboot one node at a time, with the cluster in maintenance mode and a controlled switch, or exclude the nodes and patch them in a planned window; find out why the HANA resource stop fails during shutdown; because the fence action is `off`, fenced hosts do not return on their own. Owners: SAP Basis, the AWS account administrator (the association) and the failover and cluster owner (the cluster).

## 7. How to report
Answer first, in one line, using only what your evidence supports: "The hosts stopped at `<time>` UTC because `<cause>` (`<confirmed | likely | hypothesis>`)." Then the evidence table (time, source, fact), then what is confirmed, likely and unknown, then the owners. Do not reuse the conclusion of section 6 unless your own evidence shows the same chain.
