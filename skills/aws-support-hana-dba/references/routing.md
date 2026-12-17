# Placeholders, discovery and routing

## 1. Values to collect before the first host-side check
**Read the connection map first (`connection-map.md`).** If the map holds a value, use it and do not ask. Ask only for what the map and AWS cannot give. Do not guess SIDs, instance numbers or key names.

| Placeholder | Meaning | How to find it |
|---|---|---|
| `<HANA_SID>` / `<hana_sid>` | 3-character HANA SID, upper and lower case | the map; else SSM for SAP, or send `ls /usr/sap` to the HANA host |
| `<HANA_NR>` | HANA instance number, 2 digits | the map; else `ls /usr/sap/<HANA_SID>` shows `HDB<nr>` |
| `<INSTANCE_ID>` | EC2 instance id of the right host | the map; else discovery below |
| `<USERSTORE_KEY>` | hdbuserstore key on the HANA host | the map first. Only if the map has none: the filtered listing in `connection-map.md` section 3, with the user's agreement, or ask the DBA |
| `<TENANT>` | tenant database name in a multi-tenant system | the map (`hana_db_name`); else `SELECT DATABASE_NAME FROM SYS.M_DATABASES` on the system database |
| `<ABAP_SCHEMA>` | schema of the ABAP tables: `SAPHANADB` on S/4HANA, often `SAP<SID>` or `SAPSR3` on ECC and BW. Only `trace_transport_impact` needs it | `SELECT SCHEMA_NAME FROM SYS.SCHEMAS WHERE SCHEMA_NAME LIKE 'SAP%'`. The list also holds runtime and tool schemas; the ABAP schema is the one that contains table `T000` |
| `<view_name>`, `<hours_back>`, `<limit>` ... | parameters you choose | each check lists its default and range. `<hours_back>*3600` means: pick the value, multiply by 3600 and write the number (24 hours becomes 86400) |

## 2. Discovery (AWS-side, read-only, no approval)
```
aws ec2 describe-instances --filters "Name=tag:Name,Values=<pattern>*" "Name=instance-state-name,Values=running" \
  --query 'Reservations[].Instances[].[InstanceId,Tags[?Key==`Name`]|[0].Value,InstanceType,Placement.AvailabilityZone,PrivateIpAddress]'
aws ssm describe-instance-information --filters "Key=InstanceIds,Values=<id1>,<id2>" \
  --query 'InstanceInformationList[].[InstanceId,PingStatus,PlatformName]'
aws ssm-sap list-applications
aws ssm-sap get-application --application-id <APP_ID>
aws ssm-sap list-components --application-id <APP_ID>
aws ssm-sap list-databases --application-id <APP_ID>
```
Launch Wizard Name tags look like `LaunchWizard-<APP>:<ROLE>:<host>`. **The role in a tag is an install-time label, not the current role**: after a takeover the tagged standby can be the primary. An instance without `PingStatus` `Online` cannot be reached by SSM, so no host-side check can run on it.

## 3. Which host for which command

| Command type | Host |
|---|---|
| `hdbsql`, `M_*` views, backup catalog, parameters | The HANA primary (a secondary only when the check says so) |
| ABAP tables in `<ABAP_SCHEMA>` | The HANA primary (the ABAP data lives in HANA) |
| `HDB info`, `sapcontrol` for HANA | The HANA node, with `<HANA_NR>` |
| OS checks (logs, files) | Each host separately. Say which host a result came from |
| `crm_mon`, `pcs status` | Any cluster node |

Work processes, ABAP dumps (ST22), the system log (SM21) and ST03 workload belong to the application hosts: `aws-support-basis-admin`.

## 4. Find the current HSR primary
Needed for replication, backup and any check that must run on the primary. The map records the roles, but roles can change after a failover: if a check fails with the replication-secondary error, run this probe on any HANA node (root shell). It reads Pacemaker first, then `SAPHanaSR-showAttr`, then `hdbnsutil -sr_state`.

```bash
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

- `CRM_XML:` the `<resource>` whose `id` contains `SAPHana` and whose `role` is `Master` (newer Pacemaker prints `Promoted`); the `<node name>` inside it is the primary.
- `SHOWATTR:` the row whose `roles` field starts `4:P:` is the primary (an `srr` column exists only on some versions); the node is in the `Host` column.
- `SR_STATE:` a line such as `site name: SITE1 (primary) host=<name>`, or `mode: primary` on the node you queried. `mode: sync`, `syncmem` or `async` means a secondary.
- `NONE:` no cluster or replication found: treat it as a single node.

If both nodes claim primary, stop and report a possible split brain: do not pick one. Map a hostname to an instance with `aws ec2 describe-instances --filters "Name=private-dns-name,Values=<host>,<host>.*"`.

## 5. Virtual host names and overlay IPs
A cluster virtual host name or overlay IP is not an instance. Resolve it before you target SSM, and again after any failover, restart or Pacemaker event; an answer from earlier in the session can be wrong:

```
aws ec2 describe-route-tables --route-table-ids <RTB_ID> \
  --query "RouteTables[].Routes[?DestinationCidrBlock=='<OVERLAY_IP>/32'].[InstanceId,NetworkInterfaceId]"
aws ec2 describe-instances --filters Name=network-interface.addresses.private-ip-address,Values=<VIP> \
  --query 'Reservations[].Instances[].InstanceId'
```
