# Application server state, work processes and queues

Start here for "is SAP up", slow dialog response and work-process exhaustion. `sapcontrol` runs as the SAP admin user of each instance; the answers are about the instance you address. Every check is defined once, here. Fill every `<placeholder>` from the connection map first, validate user values with `safety-and-validation.md`, and send the script as described in `run-protocol.md`.

One definition per check. Run each block as one SSM script as described in `run-protocol.md` (Pattern C). The script runs as root; `su - <sap_sid>adm -c` switches to the SAP admin user, because the protected `sapcontrol` functions answer only a local call from that user. Replace every `<placeholder>` first (`routing.md`). Use a short `Comment` such as `basis 3`.

Every block starts with the same one-line function. It is repeated so each block can be sent on its own:
```
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
```
Read these first:
- A line that starts with `FAIL:` is a result. `interpretation.md` explains each signature.
- A table that prints `OK` and only a header row can mean "nothing running", not "nothing to report". Check the instance state (`check_sap_state_preamble`) before you call it empty.
- The long-running list, the high-water flag and the lock summary have not yet seen real rows on a busy system. The first time you use them on a customer system, compare the summary line with the raw table.

### `check_sap_state_preamble` (new, run first)
Run on each application and central-services host. It finds every instance directory on the host, so one script covers the host. Several hosts can be named in one approval.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
echo "=== boot history ==="; last -x reboot shutdown 2>/dev/null | head -4
NRS=""
for d in /usr/sap/<SAP_SID>/[A-Z]*[0-9][0-9]; do [ -d "$d" ] && NRS="$NRS $(printf '%s' "$d" | tail -c 2)"; done
echo "=== instance numbers found on this host:${NRS:- none} ==="
set -- $NRS
[ -n "$1" ] && { echo "=== system instance list (via instance $1) ==="; sc $1 GetSystemInstanceList | cut -c1-200 | head -n 30; }
for nr in $NRS; do
  echo "=== process list, instance $nr ==="
  OUT=$(sc $nr GetProcessList); RC=$?
  printf '%s\n' "$OUT" | cut -c1-200 | head -n 40
  echo "___RC=${RC}___"
  printf '%s\n' "$OUT" | awk -F', *' '/^name, description/ {h=1; next} h && NF>=3 {n[$3]++} END {printf "SUMMARY instance '$nr' "; for (k in n) printf "%s=%d ", k, n[k]; print ""}'
done
```
Read it:
- Exit code 3 means all processes of that instance run (GREEN). Exit code 4 means all are stopped (GRAY). Do not read 4 as "error". For a mix, read the `dispstatus` column of each row. `interpretation.md` has the table.
- `starttime` and `elapsedtime` give the start time and uptime of each process. Under a few hours means a recent start: counters, buffers and caches are not steady state.
- A host with no instance directory prints `none`; check the SID in the map.
- `last -x reboot shutdown` shows when the host rebooted. It prints nothing if the file is rotated; say so.
- In a cluster, the central-services instance number exists on both nodes, but the message server and enqueue server run on only one. The other node shows them GRAY and the replicator GREEN. Read both nodes before you say which one is active.

### `check_sap_first_look_all_hosts` (new, one approval for every SAP host)
One script for all SAP hosts. It finds the instances on the host and decides from each instance's process list what it is: an ABAP instance (dispatcher) gets the work-process, queue, log and alert checks; a central-services instance whose enqueue server is GREEN gets the lock table; any other instance is skipped with a one-line reason. Name every ABAP, ASCS and ERS host in `InstanceIds`; there is nothing to fill in per host. Run `check_sap_state_preamble` first.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
{
echo "=== host and time ==="; hostname; date -u '+%Y-%m-%d %H:%M:%S UTC'
NRS=""
for d in /usr/sap/<SAP_SID>/[A-Z]*[0-9][0-9]; do [ -d "$d" ] && NRS="$NRS $(printf '%s' "$d" | tail -c 2)"; done
echo "=== instance numbers found on this host:${NRS:- none} ==="
for nr in $NRS; do
  PL=$(sc $nr GetProcessList)
  if printf '%s\n' "$PL" | grep -q 'disp+work'; then
    if ! printf '%s\n' "$PL" | grep 'disp+work' | grep -q GREEN; then
      echo "=== ABAP instance $nr: dispatcher not running ==="; printf '%s\n' "$PL" | cut -c1-200 | head -n 12; continue
    fi
    echo "=== ABAP instance $nr: work processes of this instance by type and status ==="
    WP=$(sc $nr ABAPGetWPTable)
    printf '%s\n' "$WP" | awk -F', *' '/^FAIL/ {print; next} /^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i}; h=1; next} h && t && s && NF>=s {c[$t" "$s]++} END {for (k in c) print c[k], k}' | sort -k2
    echo "=== instance $nr: running longer than 300 s ==="
    printf '%s\n' "$WP" | awk -F', *' -v lim=300 '/^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i; if ($i=="Time") tm=i; if ($i=="User") u=i; if ($i=="Program") p=i}; h=1; next} h && s && $s=="Running" && $tm+0>=lim {print $t, "time_s=" $tm, "user=" $u, "program=" $p}' | head -n 20
    echo "=== instance $nr: queue statistics ==="
    sc $nr GetQueueStatistic | awk -F', *' '/^Typ, / {for (i=1;i<=NF;i++) {x=tolower($i); if (x=="high") hi=i; if (x=="max") mx=i}; h=1; print; next} h && hi && mx && NF>=mx {print $0 (($hi+0>=$mx+0 && $mx+0>0) ? "   <== high-water mark reached the maximum" : ""); next} {print}' | cut -c1-160 | head -n 20
    echo "=== instance $nr: system log RED/YELLOW newest 25 ==="
    sc $nr ABAPReadSyslog | sed -E 's/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^Time, Typ/ || /, (RED|YELLOW)[ \t]*$/' | cut -c1-200 | head -n 25
    echo "=== instance $nr: alert tree RED/YELLOW first 20 ==="
    sc $nr GetAlertTree | sed -E 's/TCODE=[^,]*//g; s/, MTSYSID=[^,]*$//; s/[[:space:]]+/ /g' | awk '/^(OK|FAIL)/ || /^name, parent/ || /, (RED|YELLOW), /' | cut -c1-200 | head -n 20
  elif printf '%s\n' "$PL" | grep -q 'enq_server'; then
    if printf '%s\n' "$PL" | grep 'enq_server' | grep -q GREEN; then
      echo "=== enqueue instance $nr: lock table ==="
      OUT=$(sc $nr EnqGetLockTable); RC=$?
      printf '%s\n' "$OUT" | cut -c1-220 | head -n 40
      echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
      printf '%s\n' "$OUT" | awk -F', *' '/^lock_name,/ {for (i=1;i<=NF;i++) {if ($i=="user") u=i}; h=1; next} h && u && NF>=u {n++; c[$u]++} END {print "SUMMARY locks=" n+0; for (k in c) print "  by user", k, c[k]}' | sort | head -n 25
    else
      echo "=== enqueue instance $nr: enqueue server is not running on this host; the active one runs on the other central-services node ==="
    fi
  fi
done
} 2>&1 | head -c 22000
```
Read it:
- Per-instance counts matched the per-instance table, and the node without a running enqueue server printed the skip line. The host tagged ERS in EC2 held the running enqueue server, which shows why the script decides from the process list.
- The work-process counts are for that instance only. Do not add the counts of two application servers and call the sum "the system"; say which instance each count belongs to.
- Everything else (log, alert tree, queue flag) reads as in the single checks below. A `FAIL:` in a section together with a stopped dispatcher is one finding: the instance is not running.
- An empty list is "nothing over the threshold now".

### `check_sap_processes`
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetProcessList); RC=$?
printf '%s\n' "$OUT" | cut -c1-200 | head -n 60
echo "___RC=${RC}___"
printf '%s\n' "$OUT" | awk -F', *' '/^name, description/ {h=1; next} h && NF>=3 {n[$3]++} END {printf "SUMMARY "; for (k in n) printf "%s=%d ", k, n[k]; print ""}'
```
Read it: `dispatcher` and the work-process services must be GREEN for users to log on. GRAY with no start time is stopped. YELLOW is starting or degraded; check again after a minute before you report it.

### get_sap_system_instances
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GetSystemInstanceList); RC=$?
printf '%s\n' "$OUT" | cut -c1-200 | head -n 40
echo "___RC=${RC}___"
printf '%s\n' "$OUT" | awk -F', *' '/^hostname,/ {h=1; next} h && NF>=7 {k=$1" nr="$2" "$6; s[k]=s[k] $7 " "} END {for (k in s) print "INSTANCE " k " status-rows: " s[k]}' | sort
```
Read it: the `features` column tells the role: `MESSAGESERVER|ENQUE` is the ASCS, `ENQREP` the ERS, `ABAP|GATEWAY|ICMAN|IGS` an application server. The ASCS and ERS rows can each appear twice with different `dispstatus` (GREEN and GRAY): the process list of the same instance is the authority. Confirm each instance with its own `GetProcessList` before you call it down, and say that the list showed repeated rows. The list can be read from any instance that answers, including a stopped ABAP instance whose `sapstartsrv` is up. The host names in the list can be cluster virtual names (for example `<ascs_virtual_host>` or `<pas_virtual_host>`); resolve them before you target SSM (`routing.md`).

### `check_sap_work_processes`, `check_sap_work_process_snapshot`, `check_sap_response_times` (alias)
These three names run the same call, for **one instance**. `check_sap_response_times` never returned ST03N data.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPGetWPTable); RC=$?
printf '%s\n' "$OUT" | cut -c1-220 | head -n 80
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
echo "=== count by type and status ==="
printf '%s\n' "$OUT" | awk -F', *' '/^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i}; h=1; next} h && t && s && NF>=s {c[$t" "$s]++} END {for (k in c) print c[k], k}' | sort -k2
echo "=== running longer than <threshold_seconds> s ==="
printf '%s\n' "$OUT" | awk -F', *' -v lim=<threshold_seconds> '/^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i; if ($i=="Time") tm=i; if ($i=="User") u=i; if ($i=="Program") p=i}; h=1; next} h && s && $s=="Running" && $tm+0>=lim {print $t, "time_s=" $tm, "user=" $u, "program=" $p}' | head -n 20
```
`<threshold_seconds>` defaults to 300 (allowed range 1 to 86400). Read it:
- `FAIL: DpAttachStartService failed` (exit 1) means the ABAP instance is not running. That is the answer; do not retry.
- The columns of `ABAPGetWPTable` are `No, Typ, Pid, Status, Reason, Start, Err, Sem, Cpu, Time, Program, Client, User, Action, Table` (no `Instance` column). On an idle instance every row has `Status` `Wait`, `Start` `yes`, `Cpu` as `h:mm:ss`, and `Time`, `Program`, `Client`, `User`, `Action`, `Table` empty. An idle instance lists one row per configured work process (the counts follow `rdisp/wp_no_*` of that instance).
- Count by type: for each of `DIA`, `BTC`, `UPD`, `UP2`, `SPO` compare "Running" with the total. All dialog processes Running is saturation (thresholds in `triage-playbook.md`).
- The `Time` column is read as seconds in the current state. It was empty on every idle row, so this reading is still unconfirmed on a busy instance; if the values look like clock times, read the raw table instead.
- `Program`, `User` and `Table` identify what a process is doing. Summarise the user names; do not paste them into a shared report without a go-ahead.
- Run it on each application server. The counts of one instance say nothing about another.

Variant, the whole system in one table (`ABAPGetSystemWPTable`, with an `Instance` column). Use it only when the user wants every instance together, and say that the counts are for all instances:
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPGetSystemWPTable); RC=$?
printf '%s\n' "$OUT" | cut -c1-220 | head -n 120
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
printf '%s\n' "$OUT" | awk -F', *' '/^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i}; h=1; next} h && t && s && NF>=s {c[$t" "$s]++} END {for (k in c) print "ALL_INSTANCES", c[k], k}' | sort -k3
```
With two application servers the system-wide table holds the rows of both instances, so its counts are the two together. Either server returns the same system-wide table, so adding the output of two hosts double counts.

### `check_sap_dispatcher_queue`
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> ABAPGetWPTable); RC=$?
printf '%s\n' "$OUT" | cut -c1-220 | head -n 80
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
printf '%s\n' "$OUT" | awk -F', *' '/^(Instance, No, Typ|No, Typ)/ {for (i=1;i<=NF;i++) {if ($i=="Typ") t=i; if ($i=="Status") s=i}; h=1; next} h && t && s && NF>=s {c[$t" "$s]++} END {for (k in c) print "WP", c[k], k}' | sort -k3
echo "---QUEUE_STATISTICS---"
Q=$(sc <SAP_NR> GetQueueStatistic); RCQ=$?
printf '%s\n' "$Q" | awk -F', *' '/^Typ, / {for (i=1;i<=NF;i++) {x=tolower($i); if (x=="high") hi=i; if (x=="max") mx=i}; h=1; print; next} h && hi && mx && NF>=mx {print $0 (($hi+0>=$mx+0 && $mx+0>0) ? "   <== high-water mark reached the maximum" : ""); next} {print}' | cut -c1-200 | head -n 60
echo "___RC=${RCQ}___"
```
Read it:
- On a stopped instance the work-process table printed `FAIL: DpAttachStartService failed` (the per-instance call) and `GetQueueStatistic` printed `FAIL: No queue information available`. That pair means the instance is not running; it is not an empty healthy queue.
- The queue columns on a running instance are `Typ, Now, High, Max, Writes, Reads`, with rows `ABAP/NOWP`, `ABAP/DIA`, `ABAP/UPD`, `ABAP/FREE_1`, `ABAP/BTC`, `ABAP/SPO`, `ABAP/UP2` and `ICM/Intern`. `Now` is the current depth, `High` the highest depth since the start, `Max` the limit. A request type whose high-water mark equals its maximum has overflowed at least once since the start, so requests were dropped. Say "since the last start".
- A freshly started instance can show a small `ABAP/UPD` high-water mark (a normal start-up burst) far below its maximum. Compare `High` with `Max`, not with other rows.

### `check_sap_icm_status`
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
echo "=== ICM threads ==="; OUT=$(sc <SAP_NR> ICMGetThreadList); RC=$?
printf '%s\n' "$OUT" | cut -c1-200 | head -n 40; echo "___RC=${RC}___"
echo "=== ICM connections (first 30) ==="; OUT=$(sc <SAP_NR> ICMGetConnectionList); RC=$?
printf '%s\n' "$OUT" | cut -c1-200 | head -n 30; echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Read it: `FAIL: IcmMniInit failed: Internal ICM error` (exit 1) was seen on a stopped instance. The ICM is part of the ABAP instance. On a running, idle instance the thread list has the columns `name, id, requests, protocol, status, requesttype` with ten `Worker` threads `idle` (each with a request count in the hundreds) plus `MAIN` and `WATCHDOG` `running` (waiting for data) and the placeholder rows `SIGNAL` and `UNKNOWN`, and the connection list prints only its header (columns `conid, protocol, role, requesttype, peer_address, peer_port, local_address, local_port, proc_timeout, keepalive_timeout, connection_time, nihdl`). For thread exhaustion compare the worker threads that are not `idle` with the total; this was not seen under load.

### `check_sap_gateway_status`
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
OUT=$(sc <SAP_NR> GWGetConnectionList); RC=$?
printf '%s\n' "$OUT" | cut -c1-200 | head -n 40
echo "___RC=${RC}___ TOTAL_LINES=$(printf '%s\n' "$OUT" | wc -l)"
```
Read it: `FAIL: GwMonDispConnTbl4 failed` (exit 1) was seen on a stopped instance. On a running, idle instance the list printed only its header (columns `index, local_luname, local_tpname, remote_luname, remote_tpname, user, state, destination, convid, protocol, lastrequest, errorcode, local_address, remote_address`): no gateway connections. On a busy one, many connections in a state other than the normal one point to RFC load; summarise counts by state and name no partner system without a go-ahead.

### `check_sap_web_dispatcher`
A SAP Web Dispatcher is a separate instance. Use its instance number as `<SAP_NR>`; find it in `GetSystemInstanceList` (it has its own row). If the system has none, the ICM check above is the web entry point.
```bash
sc() { su - <sap_sid>adm -c "sapcontrol -nr $1 -function $2" 2>&1; }
echo "=== processes ==="; OUT=$(sc <SAP_NR> GetProcessList); RC=$?; printf '%s\n' "$OUT" | cut -c1-200 | head -n 30; echo "___RC=${RC}___"
echo "=== ICM threads ==="; sc <SAP_NR> ICMGetThreadList | cut -c1-200 | head -n 40
echo "=== ICM connections (first 30) ==="; sc <SAP_NR> ICMGetConnectionList | cut -c1-200 | head -n 30
```
