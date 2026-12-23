# SOP-066: Resolve Windows Update Failure Due to Registry Permissions / ACL Corruption

| Field | Value |
|-------|-------|
| ID | SOP-066 |
| Category | windows_registry_acl_corruption |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | No |
| Estimated Duration | 180 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- `0x80070005` ("Access is denied") when Windows Update writes to registry
- `0x8024401C` ("WU_E_PT_HTTP_STATUS_REQUEST_TIMEOUT") due to config read failure
- Windows Update Agent cannot read its own configuration
- CBS cannot write package state to Component Based Servicing registry
- Event ID 7000/7001 — services fail to start due to registry ACL
- WSUS configuration not readable despite registry values existing

## Root Cause

Registry ACL corruption blocks Windows Update when:

- Security hardening script overwrote registry key permissions too broadly
- Third-party cleanup tool removed inherited permissions from WU keys
- Domain GPO applied restrictive ACLs on HKLM\SOFTWARE\Microsoft\Windows
- Manual registry permission change propagated incorrectly
- CIS/STIG hardening removed SYSTEM/TrustedInstaller write access
- Server 2012 R2: security update broke ACL inheritance on servicing keys

## Related Failure Patterns

- SOP-056 (GPO Blocking) — GPO can also restrict registry access
- SOP-062 (Corrupt Profile) — profile issues can affect per-user registry ACLs

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Run commands as SYSTEM (SSM default) to match WUA execution context

## Diagnosis

```powershell
$keys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing',
    'HKLM:\SYSTEM\CurrentControlSet\Services\wuauserv'
)
foreach ($k in $keys) {
    try { $acl = Get-Acl $k; Write-Output "OK: $k (Owner: $($acl.Owner))" }
    catch { Write-Output "BLOCKED: $k - $($_.Exception.Message)" }
}
```

## Remediation Steps

### Step 1: Test read/write access to Windows Update registry keys

```powershell
$testKeys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing',
    'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'
)
foreach ($k in $testKeys) {
    if (Test-Path $k) {
        try { Get-Acl $k | Out-Null; Write-Output "READ OK: $k" }
        catch { Write-Output "READ FAIL: $k" }
    } else { Write-Output "MISSING: $k" }
}
```

Expected output: Access test results
On failure: continue

### Step 2: Reset Windows Update registry key permissions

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
$trackFile = Join-Path $trackDir 'sop066-acl.json'
function Save-AclState([string]$File, [string]$Path) {
    # Record the key's full original security descriptor (owner, DACL, inheritance). An entry already recorded is never overwritten.
    $entries = @()
    if (Test-Path $File) { $entries = @((Get-Content -Raw $File | ConvertFrom-Json).Entries) }
    if (@($entries | Where-Object { $_.Path -eq $Path }).Count -gt 0) { return }
    $entries += [pscustomobject]@{ Path = $Path; Sddl = (Get-Acl -Path $Path).Sddl }
    ConvertTo-Json -InputObject ([pscustomobject]@{ Entries = @($entries) }) -Depth 5 | Set-Content -Path $File -Encoding UTF8 -ErrorAction Stop
}
$wuKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate'
if (Test-Path $wuKey) {
    # Repair on the EXISTING ACL so ACEs WU relies on (Users read, ALL APPLICATION PACKAGES, etc.)
    # are preserved — do NOT replace the DACL with only 3 ACEs.
    Save-AclState -File $trackFile -Path $wuKey
    $acl = Get-Acl $wuKey
    $acl.SetOwner([System.Security.Principal.NTAccount]"NT AUTHORITY\SYSTEM")
    # Keep inheritance enabled and preserve existing inherited ACEs.
    $acl.SetAccessRuleProtection($false, $true)
    $rules = @(
        [System.Security.AccessControl.RegistryAccessRule]::new("NT AUTHORITY\SYSTEM", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"),
        [System.Security.AccessControl.RegistryAccessRule]::new("BUILTIN\Administrators", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"),
        [System.Security.AccessControl.RegistryAccessRule]::new("NT SERVICE\TrustedInstaller", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
    )
    # AddAccessRule merges the required ACEs onto the existing DACL rather than replacing it.
    foreach ($r in $rules) { $acl.AddAccessRule($r) }
    Set-Acl $wuKey $acl
    Write-Output "WindowsUpdate key permissions repaired (required ACEs added, existing preserved)"
} else { Write-Output "WindowsUpdate key not found" }
```

Expected output: "WindowsUpdate key permissions repaired (required ACEs added, existing preserved)"
On failure: continue

Not restorable: this step repairs the ACL on the Windows Update key (owner SYSTEM, inheritance on, FullControl for SYSTEM, Administrators and TrustedInstaller added to the existing entries). That repair is the fix, so it isn't undone after patching. The original security descriptor is recorded first, and Rollback puts it back if the customer's policy requires the hardened ACL.

### Step 3: Reset Component Based Servicing registry permissions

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
$trackFile = Join-Path $trackDir 'sop066-acl.json'
function Save-AclState([string]$File, [string]$Path) {
    # Record the key's full original security descriptor (owner, DACL, inheritance). An entry already recorded is never overwritten.
    $entries = @()
    if (Test-Path $File) { $entries = @((Get-Content -Raw $File | ConvertFrom-Json).Entries) }
    if (@($entries | Where-Object { $_.Path -eq $Path }).Count -gt 0) { return }
    $entries += [pscustomobject]@{ Path = $Path; Sddl = (Get-Acl -Path $Path).Sddl }
    ConvertTo-Json -InputObject ([pscustomobject]@{ Entries = @($entries) }) -Depth 5 | Set-Content -Path $File -Encoding UTF8 -ErrorAction Stop
}
$cbsKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing'
if (Test-Path $cbsKey) {
    # Repair on the EXISTING ACL so ACEs the servicing stack relies on are preserved —
    # do NOT replace the DACL with only 3 ACEs.
    Save-AclState -File $trackFile -Path $cbsKey
    $acl = Get-Acl $cbsKey
    $acl.SetOwner([System.Security.Principal.NTAccount]"NT AUTHORITY\SYSTEM")
    # Keep inheritance enabled and preserve existing inherited ACEs.
    $acl.SetAccessRuleProtection($false, $true)
    $rules = @(
        [System.Security.AccessControl.RegistryAccessRule]::new("NT AUTHORITY\SYSTEM", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"),
        [System.Security.AccessControl.RegistryAccessRule]::new("BUILTIN\Administrators", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"),
        [System.Security.AccessControl.RegistryAccessRule]::new("NT SERVICE\TrustedInstaller", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow")
    )
    # AddAccessRule merges the required ACEs onto the existing DACL rather than replacing it.
    foreach ($r in $rules) { $acl.AddAccessRule($r) }
    Set-Acl $cbsKey $acl
    Write-Output "CBS key permissions repaired (required ACEs added, existing preserved)"
} else { Write-Output "CBS key not found" }
```

Expected output: "CBS key permissions repaired (required ACEs added, existing preserved)"
On failure: continue

Not restorable: this step repairs the ACL on the Component Based Servicing key (owner SYSTEM, inheritance on, FullControl for SYSTEM, Administrators and TrustedInstaller added to the existing entries). That repair is the fix, so it isn't undone after patching. The original security descriptor is recorded first, and Rollback puts it back if the customer's policy requires the hardened ACL.

### Step 4: Reset WUA service registry permissions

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
$trackFile = Join-Path $trackDir 'sop066-acl.json'
function Save-AclState([string]$File, [string]$Path) {
    # Record the key's full original security descriptor (owner, DACL, inheritance). An entry already recorded is never overwritten.
    $entries = @()
    if (Test-Path $File) { $entries = @((Get-Content -Raw $File | ConvertFrom-Json).Entries) }
    if (@($entries | Where-Object { $_.Path -eq $Path }).Count -gt 0) { return }
    $entries += [pscustomobject]@{ Path = $Path; Sddl = (Get-Acl -Path $Path).Sddl }
    ConvertTo-Json -InputObject ([pscustomobject]@{ Entries = @($entries) }) -Depth 5 | Set-Content -Path $File -Encoding UTF8 -ErrorAction Stop
}
$svcKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\wuauserv'
if (Test-Path $svcKey) {
    # Repair on the EXISTING ACL so ACEs the service relies on are preserved —
    # do NOT replace the DACL.
    Save-AclState -File $trackFile -Path $svcKey
    $acl = Get-Acl $svcKey
    $acl.SetOwner([System.Security.Principal.NTAccount]"NT AUTHORITY\SYSTEM")
    # Keep inheritance enabled and preserve existing inherited ACEs.
    $acl.SetAccessRuleProtection($false, $true)
    # AddAccessRule merges the required ACEs onto the existing DACL rather than replacing it.
    $acl.AddAccessRule([System.Security.AccessControl.RegistryAccessRule]::new("NT AUTHORITY\SYSTEM", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"))
    $acl.AddAccessRule([System.Security.AccessControl.RegistryAccessRule]::new("BUILTIN\Administrators", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"))
    $acl.AddAccessRule([System.Security.AccessControl.RegistryAccessRule]::new("NT SERVICE\TrustedInstaller", "FullControl", "ContainerInherit,ObjectInherit", "None", "Allow"))
    Set-Acl $svcKey $acl
    Write-Output "WUA service key permissions repaired (required ACEs added, existing preserved)"
}
```

Expected output: "WUA service key permissions repaired (required ACEs added, existing preserved)"
On failure: continue

Not restorable: this step repairs the ACL on the WUA service key (owner SYSTEM, inheritance on, FullControl for SYSTEM, Administrators and TrustedInstaller added to the existing entries). That repair is the fix, so it isn't undone after patching. The original security descriptor is recorded first, and Rollback puts it back if the customer's policy requires the hardened ACL.

### Step 5: Verify Windows Update can read/write configuration

```powershell
$testVal = "SOP066_Test_$(Get-Random)"
$wuKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate'
try {
    Set-ItemProperty $wuKey -Name $testVal -Value 1 -ErrorAction Stop
    Remove-ItemProperty $wuKey -Name $testVal -Force
    Write-Output "REGISTRY ACL REMEDIATION OK"
} catch { Write-Output "REGISTRY STILL BLOCKED: $($_.Exception.Message)" }
```

Expected output: "REGISTRY ACL REMEDIATION OK"
On failure: abort

## Validation

```powershell
$keys = @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate', 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing')
$allOk = $true
foreach ($k in $keys) {
    try { Get-Acl $k | Out-Null } catch { $allOk = $false }
}
if ($allOk) { "REGISTRY ACL REMEDIATION OK" } else { "REGISTRY ACL STILL BROKEN" }
```

Expected: "REGISTRY ACL REMEDIATION OK"

## Rollback

The ACL repairs in Steps 2 to 4 are permanent by design (see the note on each step) and aren't part of Restore After Patching. Run this only if the repair itself has to be undone, for example because the customer's security policy requires the hardened ACL; it puts back exactly the security descriptor each step recorded.

```powershell
$trackFile = Join-Path (Join-Path $env:ProgramData 'PatchRemediation') 'sop066-acl.json'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
if (-not (Test-Path $trackFile)) { Write-Output "NOTHING TO ROLL BACK: no SOP-066 ACL tracking file found (no key ACL was changed)"; exit 0 }
if (-not ((Test-Trusted (Split-Path $trackFile)) -and (Test-Trusted $trackFile))) { Write-Output "NOT RESTORED: $trackFile is not owned by SYSTEM or Administrators - not trusting it; check by hand"; exit 1 }
$failed = 0
foreach ($e in @((Get-Content -Raw $trackFile | ConvertFrom-Json).Entries)) {
    try {
        $acl = Get-Acl -Path $e.Path
        $acl.SetSecurityDescriptorSddlForm([string]$e.Sddl)
        Set-Acl -Path $e.Path -AclObject $acl -ErrorAction Stop
        if ((Get-Acl -Path $e.Path).Sddl -eq $e.Sddl) { Write-Output "Restored original ACL on $($e.Path)" } else { $failed++; Write-Output "WARNING: ACL on $($e.Path) doesn't match the recorded original" }
    } catch { $failed++; Write-Output "WARNING: could not restore the ACL on $($e.Path): $($_.Exception.Message)" }
}
if ($failed -eq 0) { Remove-Item -Path $trackFile -Force -ErrorAction SilentlyContinue; Write-Output "SOP-066 ORIGINAL ACLS RESTORED" }
else { Write-Output "NOT RESTORED: $failed key ACL(s) not restored - $trackFile kept for retry"; exit 1 }
```

## Escalation

If registry ACLs cannot be fixed:
- **CAUTION — destructive, human-run only:** `secedit /configure /db reset.sdb /cfg %SystemRoot%\inf\defltbase.inf /overwrite` resets the ENTIRE system-wide security policy (all registry/file ACLs, user rights, and account policies) to Windows defaults. This can undo hardening, break other applications, and is not reversible by this SOP. It MUST NOT be run by automation — reserve it for a human operator who has taken a full backup and understands the blast radius.
- Check if STIG/CIS hardening script needs WU-specific exceptions
- For Server 2012 R2: `subinacl.exe` tool can reset registry tree permissions
- If TrustedInstaller SID is unresolvable: SFC scan may be needed to repair SID database
- Contact customer security team about patching-compatible hardening baselines

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-066 diagnosis 1 sha256:508af6c49a682cd2`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `508af6c49a682cd2` |
| step 1 | windows | `ed63599d12eca87b` |
| step 2 | windows | `463f434496d3acc1` |
| step 3 | windows | `5058b635f74eee05` |
| step 4 | windows | `defc8b5ff0a113b7` |
| step 5 | windows | `540e5bd66110b9cf` |
| validation 1 | windows | `2acdc2f624f2d1bc` |
| rollback 1 | windows | `3dc138ea1215e1b8` |
