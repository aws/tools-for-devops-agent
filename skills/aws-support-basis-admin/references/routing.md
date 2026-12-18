# Placeholders, discovery and routing

## Values to collect before the first host-side check
**First read the connection map (SKILL.md Step 0, `connection-map.md`).** If the map holds a value, use it and do not ask the user. Ask only for what the map and AWS cannot give. Do not guess SIDs, instance numbers, schema names or key names.

| Placeholder | Meaning | How to find it |
|---|---|---|
| `<SAP_SID>` / `<sap_sid>` | 3-character SAP system SID, upper and lower case (`<sap_sid>adm` is the OS user) | the connection map; else `ls /usr/sap` on an application host |
| `<SAP_NR>` | Instance number of the application server (or Web Dispatcher) the command targets | the map; else `GetSystemInstanceList`, or `ls /usr/sap/<SAP_SID>` shows `D<nr>` |
| `<ASCS_NR>`, `<ERS_NR>`, `<AAS_NR>` | Instance numbers of the central services, enqueue replication and additional application server instances. Usually different from `<SAP_NR>` | the map; else `GetSystemInstanceList` (`MESSAGESERVER\|ENQUE`, `ENQREP` and `ABAP` rows), or `ls /usr/sap/<SAP_SID>` shows `ASCS<nr>`, `ERS<nr>`, `D<nr>` |
| `<INSTANCE_NAME>` | Instance directory name, for example `D12` or `ASCS10` | `ls -d /usr/sap/<SAP_SID>/*<SAP_NR>`; `GetInstanceProperties` prints `INSTANCE_NAME` |
| `<INSTANCE_ID>` | EC2 instance id of the right host | the map; else discovery below |
| `<HANA_SID>` / `<hana_sid>` | 3-character HANA SID, upper and lower case (`<hana_sid>adm` is the HANA OS user). Used for ABAP-table SQL, the replication probe and HANA's own `sapstartsrv` | the map; the HANA map; `dbs/hdb/dbname` in `DEFAULT.PFL`; SSM for SAP (below); or send `ls /usr/sap` to the HANA host |
| `<HANA_NR>` | HANA instance number, 2 digits | the HANA map; else `ls /usr/sap/<HANA_SID>` shows `HDB<nr>` |
| `<USERSTORE_KEY>` | hdbuserstore key on the HANA host | **the HANA connection map first.** Only if there is none: ask the DBA. Do not run `hdbuserstore LIST` unfiltered; use only the filtered form in `connection-map.md`, once, with the user's agreement. The key must exist on **both** HANA hosts, because the primary can change |
| `<ABAP_SCHEMA>` | Schema that holds the ABAP tables. `SAPHANADB` on S/4HANA, often `SAP<SID>` or `SAPSR3` on ECC and BW | the map; `dbs/hdb/schema` in `DEFAULT.PFL`; `SELECT SCHEMA_NAME FROM SYS.SCHEMAS WHERE SCHEMA_NAME LIKE 'SAP%'` (`abap_probe` in `check-database-checks.md` runs it; several `SAP%` schemas are normal, so use the one the map records) |
| `<TENANT>` | Tenant database name in a multi-tenant HANA system | the HANA map (`hana_db_name`); else `SELECT DATABASE_NAME FROM SYS.M_DATABASES` on SYSTEMDB |

The credential placeholders (`<HANA_NR>`, `<hana_host>`, `<MONITOR_USER>`, `<SECRET_NAME_OR_ARN>`, `<ABSOLUTE_PATH_OF_CUSTOMER_SCRIPT>`) appear only in `credentials.md` and the README (read-only database user). The DBA fills them, or they come from the HANA map. The agent never creates credentials.

`<name>` placeholders also stand for values you choose (for example `<days_back>`, `<limit>`). Each command lists its parameters with default and range. Where a check takes hours (`<hours_back>` in the HANA skill), `<hours_back>*3600` means: pick the value, multiply by 3600, and write the number (24 hours becomes 86400); this skill's ABAP checks use whole days instead because ABAP dates have no time part.

## Discovery (AWS-side, read-only, no approval)
```
aws ec2 describe-instances --filters "Name=tag:Name,Values=<pattern>*" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].[InstanceId,Tags[?Key==`Name`]|[0].Value,InstanceType,Placement.AvailabilityZone,PrivateIpAddress]'
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=<id1>,<id2>" \
  --query 'InstanceInformationList[].[InstanceId,PingStatus,PlatformName]'
aws ssm-sap list-applications
aws ssm-sap get-application --application-id <APP_ID>
aws ssm-sap list-components --application-id <APP_ID>
aws ssm-sap get-component --application-id <APP_ID> --component-id <COMPONENT_ID>
aws ssm-sap list-databases --application-id <APP_ID>
aws ssm-sap get-database --application-id <APP_ID> --component-id <COMPONENT_ID> --database-id <DB_ID>
```
Launch Wizard Name tags look like `LaunchWizard-<APP>:<ROLE>:<host>`. Identify HANA primary, HANA secondary, ASCS, ERS, PAS and AAS. An instance whose `PingStatus` is not `Online` cannot be reached by SSM, so no host-side check can run on it. SSM for SAP, when the customer registered the system, already holds SIDs, instance numbers and hosts. Read it before asking questions. Names such as "primary" and "standby" in tags and in the map are labels from installation time; the live role is in `hdbnsutil -sr_state`.

## Which host for which command
| Command type | Host |
|---|---|
| `sapcontrol` for work processes, dispatcher queue, ICM, gateway, system log, profile parameters, alert tree | The application server instance (PAS or AAS) with its own `<SAP_NR>`. Run once per application host to compare servers |
| `sapcontrol` for the enqueue lock table | The node where the enqueue server runs: the ASCS host with `<ASCS_NR>`, then the other central-services node if it prints `FAIL:`. In a cluster the instance number exists on both nodes and only one runs the enqueue server; the process list shows which |
| `sapcontrol` for a Web Dispatcher | The Web Dispatcher host with its own instance number |
| ABAP-table SQL (`check-database-checks.md`) | The HANA host that accepts SQL, which is the current primary. Name both HANA instance ids in one approval: the SQL guard makes the other host print `SQL_REFUSED`. Or read the role first |
| SUM and DMO files | The host where SUM runs, normally the primary application server |
| Transport directory files | The host that mounts the transport directory (`DIR_TRANS`); often an application or central-services host, not the HANA host |
| Developer traces, `sapstartsrv.log` | The host of the instance being investigated |
| `HDB info`, `sapcontrol` for HANA | HANA node, with `<HANA_NR>` and `<hana_sid>adm` |
| Boot history, OS logs and other OS checks (kernel parameters, packages, time sync) | Each host separately. Say which host a result came from |
| `crm_mon`, `pcs status` | Any cluster node |
| `hdbnsutil -sr_state` | Each HANA host (the only allowed `hdbnsutil` use) |

The ABAP-table checks read the schema in HANA directly. They open no RFC connection to the application server, so no RFC user is needed, and they work while the application is stopped as long as a HANA host accepts SQL.

## Find the current HSR primary
Needed for the ABAP-table checks, which must run on the primary. **Roles can swap**: after a takeover, or when the old primary was restarted and came back as the secondary, the map's "primary" is the wrong host. A mapped primary can refuse SQL with `-10709` while its HANA processes are GREEN: it is then a secondary, and the other host reports `mode: primary` and accepts SQL.
Two ways, use either:
1. **Send the ABAP-table script to both HANA hosts** (name both instance ids in one approval). Every script starts with the SQL guard (`check-database-checks.md`), so the host that does not accept SQL prints `SQL_REFUSED` and stops. Use the host that ran the script.
2. **Read the role first.** The single-line form is `su - <hana_sid>adm -c "hdbnsutil -sr_state" 2>&1 | head -c 6000`, sent to both hosts. A host with `mode: primary` (and `is source system: true`) is the primary; `mode: sync`, `syncmem` or `async` with `is secondary/consumer system: true` is a secondary. Site names do not tell the role. The wider probe below also works when `crm_mon` or `SAPHanaSR-showAttr` exist.
Send this read-only probe to any HANA node as a shell script (`run-protocol.md`, shell script block):
```
set +e
if command -v crm_mon >/dev/null 2>&1; then
    out=$(crm_mon --as-xml 2>/dev/null || true)
    [ -n "$out" ] && echo "CRM_XML:$out" | head -c 20000 && echo && exit 0
fi
if command -v SAPHanaSR-showAttr >/dev/null 2>&1; then
    out=$(SAPHanaSR-showAttr 2>/dev/null || true)
    [ -n "$out" ] && echo "SHOWATTR:" && echo "$out" && exit 0
fi
adm_user=$(id -un 2>/dev/null | grep 'adm$' || echo "")
if [ -z "$adm_user" ]; then
    for u in $(ls -1 /usr/sap 2>/dev/null | grep -v '^DAA$' | head -3); do
        adm_user="$(echo "$u" | tr '[:upper:]' '[:lower:]')adm"
        break
    done
fi
if [ -n "$adm_user" ]; then
    out=$(su - "$adm_user" -c "hdbnsutil -sr_state 2>/dev/null" 2>/dev/null || true)
    [ -n "$out" ] && echo "SR_STATE:" && echo "$out" && exit 0
fi
echo "NONE:"
```
Read the result:
- `CRM_XML:` In the `crm_mon` XML, the `<resource>` whose `id` contains `SAPHana` and whose `role` is `Master` (newer Pacemaker may print `Promoted`). The `<node name="...">` inside it is the primary.
- `SHOWATTR:` In the `SAPHanaSR-showAttr` table, the primary is the row whose `srr` column starts with `P`. The node name is in the `Host` column.
- `SR_STATE:` In `hdbnsutil -sr_state`, a line such as `site name: SITE1 (primary) host=<name>`, or `mode: primary` on the node you queried. `mode: sync`, `syncmem` or `async` means a secondary.
- `NONE:` No cluster or HSR found. Treat it as a single node.
If both nodes claim primary, stop and report a possible split brain. Do not pick one. If neither does, stop and say so. Replication health and failover readiness belong to the failover and cluster owner.
On a host with several SIDs the probe uses the first one it finds under `/usr/sap`; when the map gives `<hana_sid>`, the single-line form is more precise.
When the roles differ from the map, tell the user the map is out of date and name both hosts and their roles. Do not edit the map yourself; the user decides.

Map a hostname to an instance with `aws ec2 describe-instances --filters "Name=private-dns-name,Values=<host>,<host>.*"`.

## Find the active ASCS/enqueue host
In an ENSA2 cluster the enqueue server moves between the ASCS and ERS nodes on failover, and the instance number stays the same. The process list of the central-services instance tells which node runs it: `msg_server` and `enq_server` GREEN is the active node; the same instance GRAY, with the replicator GREEN, is the standby. `check_sap_first_look_all_hosts` reads the lock table only where `enq_server` is GREEN. Otherwise send the `EnqGetLockTable` sapcontrol call to the ASCS host first, then the other central-services node, then the application server. Use the first answer that does not contain `FAIL:`; `FAIL: IAdministration.getLocks failed` on one node while the other answers is the standby, not an outage.

## Virtual host names and overlay IPs
A cluster virtual hostname or overlay IP is not an instance. Resolve it to the live instance before you target SSM:
```
aws ec2 describe-route-tables --route-table-ids <RTB_ID> \
  --query "RouteTables[].Routes[?DestinationCidrBlock=='<OVERLAY_IP>/32'].[InstanceId,NetworkInterfaceId]"
aws ec2 describe-instances --filters Name=network-interface.addresses.private-ip-address,Values=<VIP> \
  --query 'Reservations[].Instances[].InstanceId'
```
Resolve again after any failover, restart or Pacemaker event. An answer from earlier in the session can be wrong. Host names in `GetSystemInstanceList` (for example the application server's virtual name) can be virtual names; resolve them the same way.
