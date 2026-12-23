# SOP-016: Resolve WPAD Proxy Issues Blocking Windows Patching

| Field | Value |
|-------|-------|
| ID | SOP-016 |
| Category | wpad_proxy |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2016, Windows Server 2019, Windows Server 2022 |
| Requires Reboot | No (recommend customer-scheduled reboot if WU still fails) |
| Estimated Duration | 300 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Windows patching fails with proxy-related download errors
- "WinHTTP Web Proxy Auto-Discovery Service" causing update timeouts
- Windows Update agent unable to reach WSUS or Windows Update endpoints
- Patch downloads stall or timeout due to WPAD proxy misconfiguration
- Error code "0x80072EE2" (ERROR_INTERNET_TIMEOUT) during patching
- Error code "0x80244022" (SUS_E_PT_HTTP_STATUS_SERVICE_UNAVAIL)
- "The request was not made because the proxy failed" in WindowsUpdate.log
- CBS.log shows "Download failed" with proxy-related HTTP errors

## Root Cause

WPAD (Web Proxy Auto-Discovery Protocol) proxy issues occur when:

- WinHttpAutoProxySvc service auto-discovers incorrect proxy settings from DNS or DHCP — the service queries for a "wpad" DNS record and follows whatever PAC file it finds
- WPAD DNS entry resolves to a non-functional or overloaded proxy server in the VPC
- Proxy auto-configuration (PAC) script is unreachable or returns invalid configuration that routes Windows Update traffic through an incompatible proxy
- WPAD interferes with direct connections to Windows Update/WSUS endpoints by forcing traffic through a proxy that blocks large downloads
- Domain-joined instances inherit Group Policy proxy settings that conflict with direct internet access
- The WinHTTP proxy settings differ from Internet Explorer/WinINET proxy settings, causing confusion about which path Windows Update uses

This is common in environments where instances are domain-joined and the domain configures WPAD, but the discovered proxy doesn't allow Windows Update traffic.

## Related Failure Patterns

- SOP-003 (Network Unreachable) — Linux equivalent of connectivity issues
- SOP-007 (AWS CLI Credentials) — similar pattern of misconfigured access paths on Windows

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Instance is Windows (Linux instances skip this remediation)
- Administrator access via SSM Run Command

## Diagnosis

Check current proxy configuration at all levels:

```powershell
Write-Output "=== WinHTTP Proxy ==="; netsh winhttp show proxy; Write-Output "=== IE/System Proxy ==="; Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings' | Select-Object ProxyEnable,ProxyServer,AutoConfigURL; Write-Output "=== WPAD Service ==="; Get-Service WinHttpAutoProxySvc | Select-Object Status,StartType
```

Check Windows Update log for proxy errors:

```powershell
Get-WindowsUpdateLog 2>$null; Select-String -Path "$env:TEMP\WindowsUpdate.log" -Pattern "proxy|WPAD|0x80072" -Context 0,2 | Select-Object -Last 10
```

## Remediation Steps

### Step 1: Check current WinHTTP proxy and WPAD service status

```powershell
$svc = Get-Service WinHttpAutoProxySvc -ErrorAction SilentlyContinue; Write-Output "WPAD Service: $($svc.Status), StartType: $($svc.StartType)"; netsh winhttp show proxy; Write-Output "Proxy check done"
```

Expected output: Service status and current proxy settings
On failure: continue

### Step 2: Get current WinHttpAutoProxySvc registry startup value

```powershell
$regPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\WinHttpAutoProxySvc'; $startValue = (Get-ItemProperty -Path $regPath -Name Start -ErrorAction SilentlyContinue).Start; Write-Output "Current Start value: $startValue"; Write-Output "Registry check done"
```

Expected output: "Current Start value: N" (3=Manual, 4=Disabled)
On failure: continue

### Step 3: Disable WinHttpAutoProxySvc and reset proxy

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
if (-not (Test-Path $trackDir)) { New-Item -ItemType Directory -Path $trackDir -Force | Out-Null }
# Restore trusts what this folder holds, so only SYSTEM and Administrators may own or change it
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if (-not (Test-Trusted $trackDir)) { throw "$trackDir is not owned by SYSTEM or Administrators - not using it; check it by hand" }
$acl = New-Object System.Security.AccessControl.DirectorySecurity; $acl.SetAccessRuleProtection($true, $false)
foreach ($sid in $trusted) { $acl.AddAccessRule((New-Object System.Security.AccessControl.FileSystemAccessRule((New-Object System.Security.Principal.SecurityIdentifier $sid), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'))) }
Set-Acl -LiteralPath $trackDir -AclObject $acl
Get-ChildItem -LiteralPath $trackDir -Recurse -Force | Where-Object { -not (Test-Trusted $_.FullName) } | ForEach-Object { throw "$($_.FullName) is not owned by SYSTEM or Administrators - not using $trackDir; check it by hand" }
$trackFile = Join-Path $trackDir 'sop016-winhttp-proxy.json'
function Save-RegState([string]$File, [string]$Path, [string]$Name) {
    # Record whether the value existed, its original value and type. An entry already recorded is never overwritten.
    $entries = @()
    if (Test-Path $File) { $entries = @((Get-Content -Raw $File | ConvertFrom-Json).Entries) }
    if (@($entries | Where-Object { $_.Path -eq $Path -and $_.Name -eq $Name }).Count -gt 0) { return }
    $state = [ordered]@{ Path = $Path; Name = $Name; KeyExisted = (Test-Path $Path); Existed = $false; Type = $null; Value = $null }
    if ($state.KeyExisted) {
        $key = Get-Item -Path $Path
        if ($key.GetValueNames() -contains $Name) {
            $state.Existed = $true
            $state.Type = $key.GetValueKind($Name).ToString()
            $raw = $key.GetValue($Name, $null, 'DoNotExpandEnvironmentNames')
            if ($state.Type -eq 'Binary') { $raw = [Convert]::ToBase64String([byte[]]$raw) }
            $state.Value = $raw
        }
    }
    $entries += [pscustomobject]$state
    ConvertTo-Json -InputObject ([pscustomobject]@{ Entries = @($entries) }) -Depth 5 | Set-Content -Path $File -Encoding UTF8 -ErrorAction Stop
}
# Record the WinHTTP proxy settings that 'netsh winhttp reset proxy' overwrites (64-bit and 32-bit views)
Save-RegState -File $trackFile -Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Connections' -Name 'WinHttpSettings'
Save-RegState -File $trackFile -Path 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Internet Settings\Connections' -Name 'WinHttpSettings'
# Record the original WinHttpAutoProxySvc StartupType and Status (never overwrite an earlier record)
$svcFile = Join-Path $trackDir 'sop016-winhttpautoproxysvc.json'
$svc = Get-Service WinHttpAutoProxySvc -ErrorAction SilentlyContinue
if ($svc -and -not (Test-Path $svcFile)) {
    $delayed = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\WinHttpAutoProxySvc' -Name DelayedAutostart -ErrorAction SilentlyContinue).DelayedAutostart -eq 1
    [pscustomobject]@{ Name = 'WinHttpAutoProxySvc'; StartupType = $svc.StartType.ToString(); DelayedAutoStart = [bool]$delayed; Status = $svc.Status.ToString() } | ConvertTo-Json | Set-Content -Path $svcFile -Encoding UTF8 -ErrorAction Stop
}
Set-Service -Name WinHttpAutoProxySvc -StartupType Disabled -ErrorAction SilentlyContinue; Stop-Service -Name WinHttpAutoProxySvc -Force -ErrorAction SilentlyContinue; netsh winhttp reset proxy; Restart-Service wuauserv -Force -ErrorAction SilentlyContinue; Write-Output "WPAD disabled, proxy reset, WUA restarted"
```

Expected output: "WPAD disabled, proxy reset, WUA restarted"
On failure: abort

> **Note:** A reboot may be required if Windows Update components still cache stale proxy settings after the WUA service restart. Do NOT reboot automatically — inform the customer that a reboot is recommended and schedule it via an approved RFC/maintenance window.

### Step 4: Verify Windows Update connectivity (no reboot performed by this SOP)

```powershell
$result = Test-NetConnection -ComputerName "windowsupdate.microsoft.com" -Port 443 -WarningAction SilentlyContinue; if ($result.TcpTestSucceeded) { Write-Output "WU connectivity OK" } else { Write-Output "WU connectivity FAILED" }
```

Expected output: "WU connectivity OK"
On failure: abort

## Validation

```powershell
$svc = Get-Service WinHttpAutoProxySvc -ErrorAction SilentlyContinue; $wu = Test-NetConnection -ComputerName "windowsupdate.microsoft.com" -Port 443 -WarningAction SilentlyContinue; if ($wu.TcpTestSucceeded) { Write-Output "WPAD REMEDIATION OK" } else { Write-Output "WPAD REMEDIATION FAILED" }
```

Expected: "WPAD REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore the original WinHTTP proxy settings

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop016-winhttp-proxy.json')) {
    $trackFile = Join-Path $trackDir $n
    if (-not (Test-Path $trackFile)) { Write-Output "No tracking file $n - nothing to restore for it"; continue }
    if (-not ((Test-Trusted $trackDir) -and (Test-Trusted $trackFile))) { $found++; $failed++; Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; continue }
    $found++; $fileFailed = $false
    foreach ($e in @((Get-Content -Raw $trackFile | ConvertFrom-Json).Entries)) {
        try {
            if ($e.Existed) {
                if (-not (Test-Path $e.Path)) { New-Item -Path $e.Path -Force -ErrorAction Stop | Out-Null }
                $v = $e.Value
                if ($e.Type -eq 'Binary') { $v = [Convert]::FromBase64String([string]$e.Value) }
                elseif ($e.Type -eq 'MultiString') { $v = [string[]]@($e.Value) }
                New-ItemProperty -Path $e.Path -Name $e.Name -Value $v -PropertyType $e.Type -Force -ErrorAction Stop | Out-Null
                Write-Output "Restored $($e.Path)\$($e.Name) to its original value $($e.Value) ($($e.Type))"
            } else {
                Remove-ItemProperty -Path $e.Path -Name $e.Name -ErrorAction SilentlyContinue
                Write-Output "Removed $($e.Path)\$($e.Name) (it did not exist before)"
                if (-not $e.KeyExisted -and (Test-Path $e.Path)) {
                    $k = Get-Item -Path $e.Path
                    if ($k.ValueCount -eq 0 -and $k.SubKeyCount -eq 0) {
                        Remove-Item -Path $e.Path -Force -ErrorAction SilentlyContinue
                        Write-Output "Removed key $($e.Path) (it did not exist before)"
                    }
                }
            }
        } catch {
            $fileFailed = $true
            Write-Output "WARNING: could not restore $($e.Path)\$($e.Name): $($_.Exception.Message)"
        }
    }
    if ($fileFailed) { $failed++; Write-Output "Kept $trackFile so this step can be re-run" }
    else { Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue }
}
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-016 WinHTTP proxy tracking file found (proxy settings were not changed)" }
elseif ($failed -eq 0) { Write-Output "SOP-016 WINHTTP PROXY RESTORED" }
else { Write-Output "NOT RESTORED: SOP-016 WINHTTP PROXY RESTORE INCOMPLETE: tracking file kept"; exit 1 }
```

Expected output: "SOP-016 WINHTTP PROXY RESTORED"
On failure: continue

### Restore Step 2: Restore WinHttpAutoProxySvc startup type and status

```powershell
$svcFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop016-winhttpautoproxysvc.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if ((Test-Path $svcFile) -and -not ((Test-Trusted (Split-Path $svcFile)) -and (Test-Trusted $svcFile))) { Write-Output "NOT RESTORED: $svcFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
if (-not (Test-Path $svcFile)) {
    Write-Output "NOTHING TO RESTORE: no SOP-016 WinHttpAutoProxySvc tracking file found (service was not changed)"
} else {
    $s = Get-Content -Raw $svcFile | ConvertFrom-Json
    if ($s.StartupType -eq 'Automatic' -and $s.DelayedAutoStart) { & sc.exe config WinHttpAutoProxySvc start= delayed-auto | Out-Null }
    else { Set-Service -Name WinHttpAutoProxySvc -StartupType $s.StartupType -ErrorAction SilentlyContinue }
    if ($s.Status -eq 'Running') { Start-Service -Name WinHttpAutoProxySvc -ErrorAction SilentlyContinue }
    $now = Get-Service WinHttpAutoProxySvc -ErrorAction SilentlyContinue
    if ($now -and $now.StartType.ToString() -eq $s.StartupType -and ($s.Status -ne 'Running' -or $now.Status -eq 'Running')) {
        Remove-Item -Path $svcFile -Force -ErrorAction SilentlyContinue
        Write-Output "WinHttpAutoProxySvc StartupType=$($s.StartupType) Status=$($now.Status) (was $($s.Status) before remediation)"
        Write-Output "SOP-016 WINHTTPAUTOPROXYSVC RESTORED"
    } else {
        Write-Output "WARNING: WinHttpAutoProxySvc is StartupType=$($now.StartType) Status=$($now.Status), expected StartupType=$($s.StartupType) Status=$($s.Status) - tracking file kept"
    }
}
```

Expected output: "SOP-016 WINHTTPAUTOPROXYSVC RESTORED"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Prevention

To prevent WPAD-related patch failures:
- Configure a Group Policy to bypass proxy for Windows Update URLs: `*.windowsupdate.microsoft.com`, `*.update.microsoft.com`
- Set WinHTTP proxy bypass list: `netsh winhttp set proxy proxy-server="proxy:8080" bypass-list="*.windowsupdate.microsoft.com;*.update.microsoft.com;169.254.169.254"`
- For instances that don't need WPAD at all, disable it permanently via Group Policy

## Escalation

If Windows Update still fails after WPAD is disabled:
- Check if a transparent proxy or firewall is intercepting HTTPS traffic (TLS inspection breaking Windows Update certificate pinning)
- Verify security group allows outbound 443 to 0.0.0.0/0 or at minimum to Microsoft's IP ranges
- Check if WSUS is configured: `reg query "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate" /v WUServer` — if WSUS is set, the instance must reach WSUS, not the internet
- Run Windows Update troubleshooter: `Get-TroubleshootingPack -Path "$env:SystemRoot\diagnostics\system\WindowsUpdate" | Invoke-TroubleshootingPack`

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-016 diagnosis 1 sha256:b99200ea40ecde26`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `b99200ea40ecde26` |
| diagnosis 2 | windows | `fc63516a93293cc8` |
| step 1 | windows | `f56740c379e4d8d4` |
| step 2 | windows | `d6acc601b937a940` |
| step 3 | windows | `79d1ed333b554c78` |
| step 4 | windows | `fa786bccd8296719` |
| validation 1 | windows | `5f45ec5059bd1a77` |
| restore 1 | windows | `03d947b220b68367` |
| restore 2 | windows | `fd79057f43b7ac6a` |
