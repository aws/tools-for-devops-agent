# Host-side probes

Five optional probes run on a customer Linux host through AWS Systems Manager Run Command, and two of them also have a Windows form (`probe_tcp_connect_windows`, `probe_dns_resolve_windows`). They answer what the AWS API cannot: does the name resolve from that host (`probe_dns_resolve`), does a TCP connect to the RISE name and port succeed and how fast (`probe_tcp_connect`), which packet sizes pass (`probe_path_mtu`), how long the TLS handshake takes on HTTPS ports (`probe_tls_handshake`), and whether the source host itself hits a network allowance (`probe_host_network`).

## Systems Manager is required: say so every time

Every time you propose a probe, and every time you report one as not run, tell the user in plain words:

> Host probes run through AWS Systems Manager Run Command. They need an EC2 instance managed by Systems Manager (SSM Agent running, `PingStatus` `Online`, an instance profile such as `AmazonSSMManagedInstanceCore`), directed actions in this Agent Space, and your approval for each run. Linux hosts get every probe; Windows hosts get the TCP connect and DNS probes only. The agent cannot run them on an on-premises host: a person at the site runs the same script there and pastes the output.

Then say which host you checked and its `PingStatus`, or why none was usable. A verdict that rests only on AWS-side reads says "configuration reviewed, traffic not tested", with this reason.

They are **directed actions**. The operator approves each call in chat, and they are not available in autonomous investigations. If the Agent Space has no directed actions, or the host is not managed by SSM, do not try: report "not run: no way to execute on the host", give the script for a human to run, and carry on with the AWS-side checks. Never claim a result for a probe that did not run.

`AWS-RunShellScript` runs any command as root, so IAM cannot make it read-only. The approval card and the fixed script below are the control. Send the script as written after the placeholders are filled and validated (`safety-and-validation.md`). Do not add commands. Do not run `traceroute`, `tcpdump`, `iptables`, `ip`, `tc` or any other command on the host. `ping` runs only inside `probe_path_mtu`, as written there.

## Where to run

Run the probe on a host in the customer network that sends traffic the way the affected users do:
- the failing source host or one in the same subnet;
- for an on-premises problem, a host in an AWS VPC does not travel the on-premises path. It covers only the cloud half. Say so, and give the operator the same script to run on an on-premises Linux host if one exists (the agent cannot run it there);
- a second host in a different VPC or subnet that is known to work, for comparison. One vantage point cannot place a fault; two can.

Instance ids come from the connection map or the user. Check the host is online first with `check_source_context` and:

```
aws ssm describe-instance-information --region <REGION> --filters Key=InstanceIds,Values=<SOURCE_INSTANCE_ID> --query 'InstanceInformationList[].{Id:InstanceId,Ping:PingStatus,Platform:PlatformType,Agent:AgentVersion}'
```

`PingStatus` must be `Online`. `Platform` `Linux` uses the probes below with `AWS-RunShellScript`. `Platform` `Windows` uses the two probes in "Windows probe hosts" with `AWS-RunPowerShellScript`; the other probes are not run on Windows.

## The approval call

```
service:    ssm
operation:  send_command
parameters: InstanceIds  = ["<SOURCE_INSTANCE_ID>"]
            DocumentName = "AWS-RunShellScript"
            Parameters   = {"commands": ["<the script, one string>"], "executionTimeout": ["<60, or 120 for probe_tls_handshake>"]}
            Comment      = "rise-net 1"
```

Show the operator the script, the host, the target name and port list, that it changes nothing, and the expected size (under 2,000 characters). Wait. After approval, poll `get-command-invocation` until `Status` is `Success`, `Failed`, `TimedOut` or `Cancelled`. Read `StandardOutputContent` and `StandardErrorContent`. A `Failed` status with output is a result; read it.

## Bounds

- `<TARGET_HOST>` is exactly one value from the connection map (the RISE host name or the endpoint DNS name), and matches `^[A-Za-z0-9.-]{1,253}$`. Never take it from free text typed in the chat.
- `<PORT_LIST>` is a space-separated list of at most 6 ports, each a whole number from 1 to 65535, taken from the SAP port plan in the map. The SAP ports are in `responsibility-boundary.md`.
- `<HTTPS_PORT_LIST>` is at most 4 ports from the map that are marked HTTPS (for example `443<NN>` or a Web Dispatcher HTTPS port).
- `<SAMPLES>` is a whole number from 1 to 5 (1 to 3 for `probe_tls_handshake`). Use 3 during a fault (each failed attempt waits 5 seconds) and 5 for a baseline.
- Never probe a name or port that is not on the map. A probe of an arbitrary address is a scan.

## `probe_tcp_connect`
**Reference:** [Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html); exit codes of the shell `timeout` command are 124 on timeout.

Opens a TCP connection to each port, `<SAMPLES>` times, and records the result code and the elapsed milliseconds. It sends no data.

```
H='<TARGET_HOST>'; PORTS='<PORT_LIST>'; N=<SAMPLES>
echo "host=$(hostname) utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) target=$H"
for p in $PORTS; do
  i=1
  while [ $i -le $N ]; do
    s=$(date +%s%N)
    timeout 5 bash -c "exec 3<>/dev/tcp/$H/$p" 2>/dev/null
    rc=$?
    e=$(date +%s%N)
    echo "port=$p sample=$i rc=$rc ms=$(( (e - s) / 1000000 ))"
    i=$((i + 1))
  done
done
```

| Read the result | Meaning |
|---|---|
| `rc=0` | Connected. `ms` is the connect time |
| `rc=1` and a short `ms` | Refused: something answered and no service listens, or a firewall sent a reset. The path reaches an endpoint |
| `rc=124` and `ms` near 5000 | Timed out: dropped silently. A security group, network ACL, route or a down path |
| `rc` other than 0, 1 or 124 | The shell failed to run the test: report the output, do not interpret as network |

Use the **median** of the samples per port. The first sample is often slower (a warm-up outlier of 70 to 200 ms is normal). `success` means at least one connect worked; look at every sample for a partial failure such as `4, 4, 5000`.

The probe measures the TCP handshake only. A fast connect says the network and the listener are fine. It says nothing about TLS, authentication or SAP responsiveness. When connects are at baseline and users are slow, hand over to the application skills.

## `probe_dns_resolve`
**Reference:** [Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html); [Route 53 Resolver](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver.html).

Resolves the target name with the host's own resolver, as an application would.

```
H='<TARGET_HOST>'
echo "host=$(hostname) utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) target=$H"
OUT=$(getent ahosts "$H" 2>&1); RC=$?
printf '%s\n' "$OUT" | awk '{print $1}' | sort -u | head -n 10
echo "rc=$RC"
```

| Read the result | Meaning |
|---|---|
| `rc=0` and one or more private addresses inside the expected range | Resolves. Compare with the endpoint network interface addresses or the RISE range in the map |
| `rc=0` and a public address | The name resolves outside the private path: the forwarding rule or private DNS is missing or not associated with this VPC |
| `rc=2` (not found) | Name not resolving: `check_dns_config` shows why |
| Addresses differ between two hosts | Different resolver path on the two hosts; compare their VPC and rule association |

A result from one host says nothing about another VPC. Say which host and VPC the answer belongs to.

## `probe_path_mtu`
**Reference:** [EC2 network MTU and Path MTU Discovery](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/network_mtu.html); `ping` exit codes: 0 reply, 1 no reply, 2 other error.

Sends two ICMP echo requests per size to the target name with the "don't fragment" flag set, then two small ones without it. The sizes are the packet sizes that matter on a RISE path: 1400, 1446 (the VPN MTU), 1500 and 8500 (the Transit Gateway MTU). It also prints the MTU of each interface.

```
H='<TARGET_HOST>'
echo "host=$(hostname) utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) target=$H"
for f in /sys/class/net/*; do echo "if=$(basename "$f") mtu=$(cat "$f/mtu")"; done
ping -c 2 -W 2 -s 56 "$H" >/dev/null 2>&1; echo "packet=84 df=off rc=$?"
for s in 1372 1418 1472 8472; do
  ping -M do -c 2 -W 2 -s $s "$H" >/dev/null 2>&1
  echo "packet=$((s + 28)) df=on rc=$?"
done
```

| Read the result | Meaning |
|---|---|
| `packet=84 df=off rc=1` | The target does not answer ICMP echo. RISE security groups often allow only the SAP ports, so this is common. The probe is inconclusive: say so, and rely on `check_path_mtu_config` and `probe_tls_handshake` |
| Small packets `rc=0`, a larger size `rc=1` | The path drops packets above the last size that passed. Compare with the segment MTUs in `check_path_mtu_config` |
| `rc=2` on a size | The host refused to send it, usually because it is larger than the interface MTU. Not a network result |
| Every size `rc=0` up to 1500 | Packets up to 1500 bytes pass in both directions. A larger size failing is expected on a VPN or 1500-byte path |

## `probe_tls_handshake`
**Reference:** [curl write-out variables](https://curl.se/docs/manpage.html#-w); [Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html).

For HTTPS ports only (Fiori, ICM, Web Dispatcher: `443<NN>` and the ports in the map marked HTTPS). Times the TCP connect, the TLS handshake and the first byte of one `GET` to `/sap/public/ping`, a public SAP service that needs no logon and changes nothing. Certificate checks are skipped (`-k`) so that the handshake is timed even with an internal certificate authority; this probe does not judge certificates.

```
H='<TARGET_HOST>'; PORTS='<HTTPS_PORT_LIST>'; N=<SAMPLES>
echo "host=$(hostname) utc=$(date -u +%Y-%m-%dT%H:%M:%SZ) target=$H"
for p in $PORTS; do
  i=1
  while [ $i -le $N ]; do
    out=$(curl -sk -o /dev/null --connect-timeout 5 --max-time 10 -w 'http=%{http_code} tcp_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer}' "https://$H:$p/sap/public/ping")
    rc=$?
    echo "port=$p sample=$i rc=$rc $out"
    i=$((i + 1))
  done
done
```

Bounds: at most 4 HTTPS ports and at most 3 samples, so the run stays under the 120-second `executionTimeout` used for this probe. Times are seconds from the start of the request: TLS handshake time is `tls_s - tcp_s`, server time is `ttfb_s - tls_s`.

| Read the result | Meaning |
|---|---|
| `rc=0`, `http=200` | ICM and the ABAP stack answered. Report TCP, TLS and server time separately |
| `rc=0`, `http=403`, `404` or `401` | The SAP web server answered; the ping service is not active or not public. The TLS time is still valid |
| `rc=7` | TCP connect failed: same meaning as a refused or failed `probe_tcp_connect` |
| `rc=28` with `tcp_s` set and `tls_s` 0 | The TCP connect worked and the TLS handshake stalled: typical of an MTU black hole (the server certificate is a large packet) or a TLS inspection device. Check `check_path_mtu_config` |
| `rc=35` | TLS handshake failed: protocol or cipher mismatch, or a device in the path. Behind the line if the customer path has no TLS device |
| TLS time well above the TCP connect time on every sample | Added time is in the TLS handshake, not in the network: a TLS device, a slow SAP-side TLS endpoint, or certificate revocation checks |
| `ttfb_s - tls_s` high, TCP and TLS at baseline | The network and TLS are fine: `Application_Layer` |

## `probe_host_network`
**Reference:** [ENA network performance metrics](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/monitoring-network-performance-ena.html); [processor state control](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/processor_state_control.html).

Reads the customer source host only, never a RISE host: interface MTU, the ENA counters that show the instance exceeded its bandwidth, packet-rate or connection-tracking allowance, the processor C-state settings that add wake-up latency, and the socket summary.

```
echo "host=$(hostname) utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
for f in /sys/class/net/*; do
  n=$(basename "$f"); [ "$n" = lo ] && continue
  echo "if=$n mtu=$(cat "$f/mtu")"
  ethtool -S "$n" 2>/dev/null | grep -E 'allowance_exceeded|conntrack_allowance_available'
done
echo "cmdline_cstate=$(grep -o 'max_cstate=[0-9]*' /proc/cmdline | tr '\n' ' ')"
[ -r /sys/module/intel_idle/parameters/max_cstate ] && echo "intel_idle_max_cstate=$(cat /sys/module/intel_idle/parameters/max_cstate)"
ss -s | head -n 3
```

The ENA counters count up from the last driver load. One read shows whether a limit was ever hit; two reads some minutes apart show whether it is being hit now. Say which.

| Read the result | Meaning |
|---|---|
| `bw_in_allowance_exceeded` or `bw_out_allowance_exceeded` rising | The instance hits its bandwidth allowance: queueing or drops on the host, not the network. Compare with `check_capacity_trend` |
| `pps_allowance_exceeded` rising | The instance hits its packet-rate allowance |
| `conntrack_allowance_exceeded` rising, or `conntrack_allowance_available` near 0 | The instance runs out of tracked connections: new connects fail or time out |
| No `max_cstate` setting on a latency-sensitive interface host | INFO: deep C-states add wake-up latency to short round trips. Setting `processor.max_cstate=1` and `intel_idle.max_cstate=1` is the owner's choice, on instance types that allow C-state control |
| `ethtool` lines missing | Not an ENA interface, or `ethtool` is not installed: say "not read" |

## Windows probe hosts

Many customers test SAP access from Windows hosts, because SAP GUI runs there. For a Windows host managed by Systems Manager, use the document `AWS-RunPowerShellScript` instead of `AWS-RunShellScript`, with the same approval, bounds, polling and reading rules. Only the two probes below have a Windows form. `probe_path_mtu`, `probe_tls_handshake` and `probe_host_network` are Linux only: on Windows, say they were not run and why.

PowerShell puts a quote in a value straight into the script, so the input rules in `safety-and-validation.md` apply with the same force: the host name and ports must match their rules and come from the map.

### `probe_tcp_connect_windows`
**Reference:** [Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html); .NET `System.Net.Sockets.TcpClient`.

Same measurement as `probe_tcp_connect`: a TCP connect per port and sample, 5-second timeout, no data sent.

```
$h = '<TARGET_HOST>'; $ports = '<PORT_LIST>' -split ' '; $n = <SAMPLES>
"host=$env:COMPUTERNAME utc=$((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')) target=$h"
foreach ($p in $ports) {
  for ($i = 1; $i -le $n; $i++) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $rc = 124
    try {
      $c = New-Object System.Net.Sockets.TcpClient
      $a = $c.BeginConnect($h, [int]$p, $null, $null)
      if ($a.AsyncWaitHandle.WaitOne(5000)) { try { $c.EndConnect($a); $rc = 0 } catch { $rc = 1 } }
      $c.Close()
    } catch { $rc = 2 }
    $sw.Stop()
    "port=$p sample=$i rc=$rc ms=$($sw.ElapsedMilliseconds)"
  }
}
```

The result codes mean the same as in `probe_tcp_connect`: `0` connected, `1` refused or reset, `124` timed out, `2` the script could not run the test (for example the name did not resolve).

### `probe_dns_resolve_windows`
**Reference:** [Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html); `Resolve-DnsName`.

```
$h = '<TARGET_HOST>'
"host=$env:COMPUTERNAME utc=$((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')) target=$h"
try {
  Resolve-DnsName -Name $h -ErrorAction Stop | Where-Object { $_.IPAddress } | Select-Object -First 10 -ExpandProperty IPAddress
  "rc=0"
} catch { "rc=2" }
```

Read it as `probe_dns_resolve`: private addresses in the expected range pass; a public address means the private DNS path is not used; `rc=2` means the name did not resolve. `Resolve-DnsName` shows IPv6 answers too.
