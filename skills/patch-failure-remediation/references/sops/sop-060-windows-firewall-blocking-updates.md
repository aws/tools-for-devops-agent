# SOP-060: Resolve Windows Firewall / Network Profile Blocking Update Endpoints

| Field | Value |
|-------|-------|
| ID | SOP-060 |
| Category | windows_firewall_blocking_updates |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- `0x80072EE2` ("ERROR_INTERNET_TIMEOUT") on Windows Update
- `0x80072EFD` ("ERROR_INTERNET_CANNOT_CONNECT")
- `0x80072F8F` when firewall blocks HTTPS but not HTTP
- Windows Update scan finds 0 updates when patches are expected
- Network profile set to "Public" blocking WUA outbound traffic
- Third-party firewall software blocking Windows Update endpoints
- Updates download from WSUS on LAN but fail when targeting Microsoft directly

## Root Cause

Windows Update cannot reach required endpoints when:

- Windows Firewall outbound rules block HTTPS (443) to Microsoft/AWS endpoints
- Network profile incorrectly set to "Public" (more restrictive firewall)
- Third-party firewall (Symantec, McAfee, etc.) blocking WUA traffic
- Security group or NACL blocking required outbound ports
- VPC endpoint or proxy not configured for Windows Update URLs
- Windows Firewall service disabled but third-party firewall removed (no rules active)
- Server 2012 R2: IPsec policy blocking specific outbound connections

## Related Failure Patterns

- SOP-021 (WSUS Unreachable) — similar connectivity issue but WSUS-specific
- SOP-024 (TLS Failure) — TLS vs connectivity differentiation

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Understanding of customer's network security requirements

## Diagnosis

```powershell
$profile = Get-NetConnectionProfile | Select-Object Name,NetworkCategory
$fwState = Get-NetFirewallProfile | Select-Object Name,Enabled
Write-Output "Network profiles: $($profile | ForEach-Object { "$($_.Name)=$($_.NetworkCategory)" })"
Write-Output "Firewall state: $($fwState | ForEach-Object { "$($_.Name)=$($_.Enabled)" })"
Test-NetConnection -ComputerName "windowsupdate.microsoft.com" -Port 443 -WarningAction SilentlyContinue | Select-Object ComputerName,TcpTestSucceeded
```

## Remediation Steps

### Step 1: Check network profile and firewall state

```powershell
$profiles = Get-NetConnectionProfile
$fw = Get-NetFirewallProfile
Write-Output "=== Network Profiles ==="
$profiles | ForEach-Object { Write-Output "  $($_.InterfaceAlias): $($_.NetworkCategory)" }
Write-Output "=== Firewall Profiles ==="
$fw | ForEach-Object { Write-Output "  $($_.Name): Enabled=$($_.Enabled) DefaultOutbound=$($_.DefaultOutboundAction)" }
```

Expected output: Profile and firewall states listed
On failure: continue

### Step 2: Test connectivity to Windows Update endpoints

```powershell
$endpoints = @(
    @{Host="windowsupdate.microsoft.com"; Port=443},
    @{Host="update.microsoft.com"; Port=443},
    @{Host="download.windowsupdate.com"; Port=443},
    @{Host="download.microsoft.com"; Port=443}
)
foreach ($ep in $endpoints) {
    $result = Test-NetConnection -ComputerName $ep.Host -Port $ep.Port -WarningAction SilentlyContinue
    Write-Output "$($ep.Host):$($ep.Port) = $($result.TcpTestSucceeded)"
}
```

Expected output: Connectivity results for each endpoint
On failure: continue

### Step 3: Set network profile to Private if incorrectly Public

> Note: a Public network profile applies the most restrictive Windows Firewall rules. This step relaxes that only for the patch window: it records each interface it changes, and Restore After Patching sets those interfaces back to Public after the patch Install (whether it succeeded or failed) and straight away if remediation aborts. If the customer wants the profile to stay Private, that's their change to make afterwards.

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
$trackFile = Join-Path $trackDir 'sop060-netprofile.json'
$recorded = @()
if (Test-Path $trackFile) { $recorded = @((Get-Content -Raw $trackFile | ConvertFrom-Json).Interfaces | Where-Object { $_ }) }
$public = @(Get-NetConnectionProfile | Where-Object { $_.NetworkCategory -eq 'Public' })
if ($public.Count -gt 0) {
    # Record every interface before changing it; a re-run appends and never records an interface twice
    foreach ($p in $public) { if (-not ($recorded | Where-Object { $_.InterfaceIndex -eq $p.InterfaceIndex })) { $recorded += [pscustomobject]@{ InterfaceIndex = $p.InterfaceIndex; InterfaceAlias = $p.InterfaceAlias; OriginalCategory = 'Public' } } }
    ConvertTo-Json -InputObject ([pscustomobject]@{ Interfaces = @($recorded) }) -Depth 3 | Set-Content -Path $trackFile -Encoding UTF8 -ErrorAction Stop
    foreach ($p in $public) { Set-NetConnectionProfile -InterfaceIndex $p.InterfaceIndex -NetworkCategory Private -ErrorAction Stop }
    Write-Output "Changed $($public.Count) profile(s) from Public to Private (recorded in $trackFile)"
} else { Write-Output "No Public profiles found" }
```

Expected output: "Changed N profile(s) from Public to Private (recorded in ...)" or "No Public profiles found"
On failure: continue

### Step 4: Add Windows Update firewall exceptions

> Note: the rule is added only for the patch window. The step records that it created the rule, and Restore After Patching removes it. A rule with this name that already existed is left alone, before and after.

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
$trackFile = Join-Path $trackDir 'sop060-fwrule.json'
$ruleName = "Allow Windows Update HTTPS"
$existing = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if (-not $existing) {
    [pscustomobject]@{ RuleDisplayName = $ruleName; CreatedBySop = $true } | ConvertTo-Json | Set-Content -Path $trackFile -Encoding UTF8 -ErrorAction Stop
    New-NetFirewallRule -DisplayName $ruleName -Direction Outbound -Protocol TCP -RemotePort 443 -Action Allow -Profile Any -Program "$env:SystemRoot\System32\svchost.exe" -ErrorAction Stop | Out-Null
    Write-Output "Firewall rule added: $ruleName (recorded in $trackFile)"
} else { Write-Output "Firewall rule already exists - not changing it" }
```

Expected output: "Firewall rule added: ... (recorded in ...)" or "Firewall rule already exists - not changing it"
On failure: continue

### Step 5: Verify connectivity after changes

```powershell
$test = Test-NetConnection -ComputerName "windowsupdate.microsoft.com" -Port 443 -WarningAction SilentlyContinue
if ($test.TcpTestSucceeded) { Write-Output "CONNECTIVITY OK: Windows Update reachable" }
else { Write-Output "CONNECTIVITY FAILED: Still cannot reach Windows Update" }
```

Expected output: "CONNECTIVITY OK"
On failure: abort

## Validation

```powershell
$test = Test-NetConnection -ComputerName "download.windowsupdate.com" -Port 443 -WarningAction SilentlyContinue
if ($test.TcpTestSucceeded) { "FIREWALL REMEDIATION OK" } else { "STILL BLOCKED" }
```

Expected: "FIREWALL REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Set the network profiles changed in Step 3 back to Public

```powershell
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop060-netprofile.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if (-not (Test-Path $trackFile)) { Write-Output "NOTHING TO RESTORE: no SOP-060 network profile tracking file found (no profile was changed)"; exit 0 }
if (-not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
$failed = 0
foreach ($i in @((Get-Content -Raw $trackFile | ConvertFrom-Json).Interfaces | Where-Object { $_ })) {
    $cur = Get-NetConnectionProfile -InterfaceIndex $i.InterfaceIndex -ErrorAction SilentlyContinue
    if (-not $cur) { $failed++; Write-Output "WARNING: interface $($i.InterfaceAlias) (index $($i.InterfaceIndex)) not found - check its network profile by hand"; continue }
    try {
        Set-NetConnectionProfile -InterfaceIndex $i.InterfaceIndex -NetworkCategory $i.OriginalCategory -ErrorAction Stop
        Write-Output "$($i.InterfaceAlias): NetworkCategory=$($i.OriginalCategory) (as before remediation)"
    } catch { $failed++; Write-Output "WARNING: could not set $($i.InterfaceAlias) back to $($i.OriginalCategory): $($_.Exception.Message)" }
}
if ($failed -eq 0) { Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue; Write-Output "SOP-060 NETWORK PROFILES RESTORED" }
else { Write-Output "NOT RESTORED: $failed interface(s) not restored - $trackFile kept for retry"; exit 1 }
```

Expected output: "SOP-060 NETWORK PROFILES RESTORED" or "NOTHING TO RESTORE"
On failure: continue

### Restore Step 2: Remove the firewall rule added in Step 4

```powershell
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop060-fwrule.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if (-not (Test-Path $trackFile)) { Write-Output "NOTHING TO RESTORE: no SOP-060 firewall rule tracking file found (this SOP added no rule)"; exit 0 }
if (-not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
$rule = (Get-Content -Raw $trackFile | ConvertFrom-Json).RuleDisplayName
Remove-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue
if (Get-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue) { Write-Output "NOT RESTORED: firewall rule '$rule' is still present - $trackFile kept for retry"; exit 1 }
Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue
Write-Output "SOP-060 FIREWALL RULE REMOVED: $rule"
```

Expected output: "SOP-060 FIREWALL RULE REMOVED: ..." or "NOTHING TO RESTORE"
On failure: continue

## Rollback

Run the steps in Restore After Patching.

## Escalation

If connectivity still blocked:
- Issue is likely at VPC/security group level — check outbound SG rules for port 443
- Verify VPC endpoints or NAT Gateway allows traffic to Microsoft Update CDN
- Check if customer has proxy configured: `netsh winhttp show proxy`
- For Server 2012 R2: check if IPsec connection security rules are blocking
- Third-party firewalls: check Symantec/McAfee/Trend Micro application control rules
- If all endpoints blocked: customer may require WSUS for air-gapped environments

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-060 diagnosis 1 sha256:d17d8b4697ac8d85`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `d17d8b4697ac8d85` |
| step 1 | windows | `b55f7acdc7a8d187` |
| step 2 | windows | `02fc62472a5f4efd` |
| step 3 | windows | `adc82c49f0feabf8` |
| step 4 | windows | `3b001bcee348756e` |
| step 5 | windows | `bbadfbe2a2b7819f` |
| validation 1 | windows | `e252eac699e022ce` |
| restore 1 | windows | `c2e8d4812ba5d3b7` |
| restore 2 | windows | `6927a8c649c360d0` |
