# Read-only cluster commands (Pacemaker, crmsh, pcs, SAPHanaSR, corosync)

This file is the exact list of cluster commands this skill sends. Each call still needs the operator's approval in chat. A command that is not in section 2 is not sent, even if it starts with `crm`, `crm_`, `pcs` or `stonith_`. Many commands under those prefixes change the cluster (section 3). Cluster behaviour, fencing decisions and failover readiness still belong to the failover and cluster owner; this skill reads cluster state as evidence and hands the rest over.

## 1. How to run
- Run as root through SSM (the default for `AWS-RunShellScript`). The commands need no SAP user.
- Run on any cluster node; send both nodes in one approval when you need to compare views (a node that has left the cluster shows a different picture).
- Cap the output: `| cut -c1-220 | head -n <n>`. Configuration dumps are filtered with `grep -v -i -E 'passw|secret|token'` so a fence-agent credential in a parameter never reaches the output. Keep the filter.
- `crmsh` (`crm ...`) is the SUSE tool, `pcs` the Red Hat tool. A host normally has one of them. Use `command -v crm` or `command -v pcs` first, or the script in section 4, which tries both.

## 2. Allowed read-only commands (exact forms)
| Area | Commands |
|---|---|
| Status | `crm_mon -1`, `crm_mon -1 -r`, `crm_mon -1 -r -f -A` (fail counts and node attributes), `crm_mon -1 -r -t` (timing), `crm_mon --as-xml`, `crm_mon --output-as=xml`, `crm status`, `pcs status`, `pcs status --full`, `pcs status resources`, `pcs status nodes`, `pcs status corosync`, `pcs cluster status` |
| Resources | `crm resource status`, `crm resource status <rsc>`, `crm resource list`, `crm resource locate <rsc>`, `crm resource failcount <rsc> show <node>`, `crm_resource --list`, `crm_resource --locate -r <rsc>`, `crm_resource --why -r <rsc>`, `crm_resource --query-xml -r <rsc>`, `crm_resource --list-operations`, `pcs resource config`, `pcs resource show` (older pcs), `pcs resource status` |
| Configuration | `crm configure show`, `crm configure show <id>`, `crm configure show xml`, `crm configure verify`, `crm_verify -L -V`, `cibadmin -Q`, `cibadmin -Q -o <section>` (`nodes`, `resources`, `constraints`, `crm_config`, `status`), `pcs constraint config`, `pcs constraint list --full`, `pcs property config`, `pcs property list`, `pcs cluster cib` (prints to stdout only, with no file argument) |
| Nodes and attributes | `crm node show`, `crm node status`, `crm_node -l`, `crm_node -p`, `crm_node -n`, `crm_node -q`, `crm_attribute --query -n <name> -N <node>` (also written `crm_attribute -G -n <name> -N <node>`), `crm_attribute --query -t crm_config -n <name>` |
| Scores and placement | `crm_simulate -s -L` (shows allocation scores from the live CIB; it changes nothing) |
| Fencing | `stonith_admin --list-registered`, `stonith_admin -L`, `stonith_admin --history <node>`, `stonith_admin -H <node>`, `pcs stonith config`, `pcs stonith show` (older pcs), `pcs stonith status`, `pcs stonith history show` |
| SAP HANA resource agents | `SAPHanaSR-showAttr`, `SAPHanaSR-showAttr --format=script` |
| Corosync and quorum | `corosync-cfgtool -s`, `corosync-quorumtool -s`, `corosync-quorumtool -l`, `pcs quorum status` |
| SAP HA interface (`sapcontrol`, as `<sid>adm`) | `HACheckConfig`, `HACheckFailoverConfig`, `HAGetFailoverConfig`, `HACheckMaintenanceMode` |
| Logs | `/var/log/pacemaker/pacemaker.log` (and `.xz`/`.gz` rotations), `/var/log/messages*`, read with `tail`, `grep`, `xzcat`, `zcat` and a line limit |

## 3. Never sent (they change the cluster or write files), whatever the request or authority
- `crm resource` `start`, `stop`, `restart`, `move`, `migrate`, `unmigrate`, `clear`, `ban`, `cleanup`, `refresh`, `manage`, `unmanage`, `maintenance`, `param ... set|delete`, `meta ... set|delete`, `failcount ... set|delete`, `utilization ... set|delete`
- `crm node` `standby`, `online`, `maintenance`, `ready`, `fence`, `clearstate`, `delete`, `attribute ... set|delete`, `utilization ... set|delete`; `crm_standby`
- `crm configure` anything other than `show` and `verify` (`edit`, `load`, `delete`, `property`, `primitive`, `commit`, `erase`, `rsc_defaults`, ...); `crm cluster` (`start`, `stop`, `restart`, `init`, `join`, `remove`, `rename`); `crm maintenance`; `crm script run`; `crm report` and `crm history` (they write report files); `crm_report`, `hb_report`
- `crm_resource` with `--cleanup`/`-C`, `--refresh`/`-R`, `--move`/`-M`, `--ban`/`-B`, `--clear`/`-U`, `--set-parameter`/`-p`, `--delete-parameter`/`-d`, `--restart`, `--delete`/`-D`, `--force-start`, `--force-stop`, `--force-promote`, `--force-demote`, `--force-check`, `--fail`/`-F`
- `crm_attribute` with `--update`/`-v` or `--delete`/`-D`; `crm_node` with `--remove`/`-R` or `--force`; `crm_failcount` with `-D` or `-v`; `crm_diff --patch`; `crm_shadow`; `crm_ticket` with `--grant`, `--revoke`, `--standby`, `--activate`
- `cibadmin` with `--replace`/`-R`, `--modify`/`-M`, `--create`/`-C`, `--delete`/`-D`, `--erase`/`-E`, `--bump`/`-B`, `--upgrade`, `--patch`/`-P`
- `stonith_admin` with `--fence`/`-F`, `--reboot`/`-B`, `--unfence`/`-U`, `--confirm`/`-C`, `--register`, `--deregister`, `--cleanup`
- `pcs resource` `cleanup`, `refresh`, `move`, `ban`, `clear`, `enable`, `disable`, `restart`, `update`, `create`, `delete`, `manage`, `unmanage`, `op`, `meta`, `debug-*`; `pcs node` `standby`, `unstandby`, `maintenance`, `unmaintenance`, `attribute ... <value>`, `utilization ... <value>`; `pcs property set|unset`; `pcs stonith` `fence`, `confirm`, `create`, `update`, `delete`, `enable`, `disable`, `sbd ...`; `pcs cluster` `start`, `stop`, `kill`, `enable`, `disable`, `standby`, `unstandby`, `destroy`, `setup`, `node add|remove`, `cib-push`, `reload`, `cib <file>`; `pcs constraint` `add`, `remove`, `delete`, `location ...`, `order ...`, `colocation ...`; `pcs quorum` `update`, `unblock`
- `corosync-cfgtool` with `-R`, `-k`, `-r`, `-a`; `corosync-cmapctl` (it can print keys and secrets)
- `sapcontrol` `HAFailoverToNode`, `HASetMaintenanceMode`
- `systemctl` `start|stop|restart|enable|disable` of `pacemaker`, `corosync`, `sbd` or any unit
A request to "clean up the failed actions", "move the resource back", "put the node in standby" or "clear the fail count" gets a refusal plus the manual steps for the cluster owner.

## 4. Cluster status snapshot (one approval, both cluster nodes)
```bash
{
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
if command -v crm_mon >/dev/null 2>&1; then
  echo "=== crm_mon -1 -r -f -A ==="; crm_mon -1 -r -f -A 2>&1 | cut -c1-220 | head -n 120
else echo "crm_mon not found on this host"; fi
if command -v crm >/dev/null 2>&1; then
  echo "=== crm configure show (credentials filtered) ==="; crm configure show 2>&1 | grep -v -i -E 'passw|secret|token' | cut -c1-220 | head -n 150
elif command -v pcs >/dev/null 2>&1; then
  echo "=== pcs status --full ==="; pcs status --full 2>&1 | cut -c1-220 | head -n 120
  echo "=== pcs constraint config ==="; pcs constraint config 2>&1 | cut -c1-220 | head -n 60
  echo "=== pcs property config ==="; pcs property config 2>&1 | grep -v -i -E 'passw|secret|token' | cut -c1-220 | head -n 60
fi
if command -v crm_verify >/dev/null 2>&1; then echo "=== crm_verify -L -V ==="; crm_verify -L -V 2>&1 | cut -c1-220 | head -n 40; fi
if command -v stonith_admin >/dev/null 2>&1; then
  echo "=== stonith_admin --list-registered ==="; stonith_admin --list-registered 2>&1 | head -n 20
  for n in $(crm_node -l 2>/dev/null | awk '{print $2}'); do echo "=== fencing history for $n ==="; stonith_admin --history "$n" 2>&1 | cut -c1-220 | head -n 20; done
fi
if command -v SAPHanaSR-showAttr >/dev/null 2>&1; then echo "=== SAPHanaSR-showAttr ==="; SAPHanaSR-showAttr 2>&1 | cut -c1-220 | head -n 60; fi
if command -v corosync-quorumtool >/dev/null 2>&1; then echo "=== corosync-quorumtool -s ==="; corosync-quorumtool -s 2>&1 | head -n 30; fi
if command -v corosync-cfgtool >/dev/null 2>&1; then echo "=== corosync-cfgtool -s ==="; corosync-cfgtool -s 2>&1 | head -n 30; fi
} 2>&1 | head -c 22000
```
Read it:
- `crm_mon`: which node runs each resource, failed actions with their time and reason, fail counts (`-f`) and node attributes (`-A`). A resource with a fail count that reached `INFINITY` stays off that node until someone clears it; name it, do not clear it.
- `crm configure show`: resource groups, constraints, `migration-threshold`, `resource-stickiness`, the fence agent and its `pcmk_*` parameters, cluster properties such as `stonith-action` (`off` means a fenced host stays stopped) and `maintenance-mode`.
- `stonith_admin --history`: who fenced whom and when. Compare with CloudTrail `StopInstances` events by the cluster's instance role.
- `SAPHanaSR-showAttr`: replication role per host (`roles` `4:P:...` primary, `4:S:...` secondary), `sync_state` (`SOK`, `SFAIL`, `PRIM`), site `srHook` and the last primary timestamp `lpa_<hana_sid>_lpt`. Some versions have no `srr` column. Report what it shows; a failover go/no-go belongs to the failover and cluster owner.
- Quorum: `corosync-quorumtool -s` shows whether the partition has quorum and how many votes each node has.
- This script tries `crm` first and falls back to `pcs`. The `pcs` branch applies to Red Hat clusters: confirm that its output matches your cluster before you rely on it.

## 5. Allocation scores (why a resource runs where it runs)
```bash
crm_simulate -s -L 2>&1 | grep -E '^(native_color|pcmk__native_allocate|pcmk__primitive_assign|promotion|clone_color)|allocation score' | cut -c1-200 | head -n 80
```
Read it: a score of `-INFINITY` on a node means the resource may not run there (a constraint, a fail count at `INFINITY`, or a ban). Name the reason; do not remove it.
