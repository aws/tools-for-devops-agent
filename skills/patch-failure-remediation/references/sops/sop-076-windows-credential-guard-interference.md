# SOP-076: Resolve Windows Patch Failure Due to Credential Guard / Device Guard Interference

| Field | Value |
|-------|-------|
| ID | SOP-076 |
| Category | windows_credential_guard_interference |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2016, 2019, 2022, 2025 |
| Requires Reboot | Yes |
| Estimated Duration | 120 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- Virtualization-Based Security (VBS) updates fail with `0x800F0984`
- `0x800F0922` ("CBS_E_INSTALLERS_FAILED") on Secure Kernel updates
- Credential Guard / HVCI update fails to enable post-reboot
- Device Guard policy prevents loading of update-required drivers
- Code Integrity policy blocks unsigned Windows Update components
- Boot failure after enabling Credential Guard via patch

## Root Cause

Credential Guard / Device Guard interference when:

- VBS (Virtualization-Based Security) requires specific CPU features not available on instance type
- HVCI (Hypervisor-Enforced Code Integrity) blocks unsigned kernel components during update
- Code Integrity (CI) policy rejects update drivers that aren't in policy
- Credential Guard enablement patch fails because instance lacks nested virtualization
- UEFI lock of Credential Guard prevents security patch configuration changes
- EC2 instance type doesn't support the required virtualization extensions for VBS

## Related Failure Patterns

- SOP-057 (Driver Update) — HVCI blocks unsigned drivers
- SOP-068 (Execution Policy) — WDAC is related to Device Guard
- SOP-074 (BitLocker) — VBS/BitLocker share Secure Boot dependencies

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Understanding of customer's security baseline requirements

## Diagnosis

```powershell
$vbs = Get-CimInstance -ClassName Win32_DeviceGuard -Namespace root\Microsoft\Windows\DeviceGuard -ErrorAction SilentlyContinue
if ($vbs) {
    Write-Output "VBS Status: $($vbs.VirtualizationBasedSecurityStatus)"
    Write-Output "Credential Guard: $($vbs.SecurityServicesRunning -contains 1)"
    Write-Output "HVCI: $($vbs.SecurityServicesRunning -contains 2)"
} else { Write-Output "Device Guard WMI class not available" }
$reg = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -ErrorAction SilentlyContinue
Write-Output "EnableVirtualizationBasedSecurity: $($reg.EnableVirtualizationBasedSecurity)"
```

## Remediation Steps

### Step 1: Check VBS and Credential Guard configuration

```powershell
$dgReg = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -ErrorAction SilentlyContinue
$lsaReg = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -ErrorAction SilentlyContinue
Write-Output "VBS Enabled: $($dgReg.EnableVirtualizationBasedSecurity)"
Write-Output "HVCI Enabled: $($dgReg.HypervisorEnforcedCodeIntegrity)"
Write-Output "Credential Guard: $($lsaReg.LsaCfgFlags)"
Write-Output "RequirePlatformSecurityFeatures: $($dgReg.RequirePlatformSecurityFeatures)"
```

Expected output: Security feature state displayed
On failure: continue

### Step 2: Check if instance supports required virtualization features

```powershell
$proc = Get-CimInstance Win32_Processor | Select-Object -First 1
$vm = Get-CimInstance Win32_ComputerSystem
Write-Output "Processor: $($proc.Name)"
Write-Output "Virtualization: $($proc.VirtualizationFirmwareEnabled)"
Write-Output "Model: $($vm.Model)"
Write-Output "Manufacturer: $($vm.Manufacturer)"
$hypervisor = (Get-CimInstance Win32_ComputerSystem).HypervisorPresent
Write-Output "Hypervisor present: $hypervisor"
```

Expected output: Hardware capability info
On failure: continue

### Step 3: Disable VBS/HVCI if causing update failures (temporary for patching)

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
$trackFile = Join-Path $trackDir 'sop076-deviceguard.json'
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
$dgPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard'
if (Test-Path $dgPath) {
    $vbs = (Get-ItemProperty $dgPath -Name 'EnableVirtualizationBasedSecurity' -ErrorAction SilentlyContinue).EnableVirtualizationBasedSecurity
    if ($vbs -eq 1) {
        # Record the original value and type first (put back by Restore After Patching)
        Save-RegState -File $trackFile -Path $dgPath -Name 'EnableVirtualizationBasedSecurity'
        Set-ItemProperty $dgPath -Name 'EnableVirtualizationBasedSecurity' -Value 0
        Write-Output "VBS disabled (will take effect after reboot)"
    } else { Write-Output "VBS not enabled" }
    $hvci = (Get-ItemProperty $dgPath -Name 'HypervisorEnforcedCodeIntegrity' -ErrorAction SilentlyContinue).HypervisorEnforcedCodeIntegrity
    if ($hvci -eq 1) {
        Save-RegState -File $trackFile -Path $dgPath -Name 'HypervisorEnforcedCodeIntegrity'
        Set-ItemProperty $dgPath -Name 'HypervisorEnforcedCodeIntegrity' -Value 0
        Write-Output "HVCI disabled (will take effect after reboot)"
    }
} else { Write-Output "No DeviceGuard configuration found" }
```

Expected output: VBS/HVCI disabled or not configured
On failure: continue

### Step 4: Disable Credential Guard if blocking updates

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
$trackFile = Join-Path $trackDir 'sop076-lsa.json'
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
$lsaPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa'
$lsaCfg = (Get-ItemProperty $lsaPath -Name 'LsaCfgFlags' -ErrorAction SilentlyContinue).LsaCfgFlags
if ($lsaCfg -and $lsaCfg -ne 0) {
    # Record the original value and type first (1 = with UEFI lock, 2 = without); put back by Restore After Patching
    Save-RegState -File $trackFile -Path $lsaPath -Name 'LsaCfgFlags'
    Set-ItemProperty $lsaPath -Name 'LsaCfgFlags' -Value 0
    Write-Output "Credential Guard disabled (requires reboot)"
} else { Write-Output "Credential Guard not configured or already disabled" }
```

Expected output: CG status
On failure: continue

### Step 5: Verify configuration changes applied

```powershell
$dgPath = 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard'
$vbs = (Get-ItemProperty $dgPath -Name 'EnableVirtualizationBasedSecurity' -ErrorAction SilentlyContinue).EnableVirtualizationBasedSecurity
$lsa = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name 'LsaCfgFlags' -ErrorAction SilentlyContinue).LsaCfgFlags
if ($vbs -ne 1 -and $lsa -ne 1) { Write-Output "VBS/CG REMEDIATION OK (reboot needed to apply)" }
else { Write-Output "VBS/CG STILL CONFIGURED: VBS=$vbs CG=$lsa" }
```

Expected output: "VBS/CG REMEDIATION OK"
On failure: abort

## Validation

```powershell
$vbs = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -Name 'EnableVirtualizationBasedSecurity' -ErrorAction SilentlyContinue).EnableVirtualizationBasedSecurity
if ($vbs -ne 1) { "CREDENTIAL GUARD REMEDIATION OK" } else { "VBS STILL ENABLED" }
```

Expected: "CREDENTIAL GUARD REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Restore the original VBS/HVCI/Credential Guard registry values

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop076-deviceguard.json', 'sop076-lsa.json')) {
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
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-076 tracking files found (no VBS/HVCI/Credential Guard values were changed; no reboot needed)" }
elseif ($failed -eq 0) { Write-Output "SOP-076 VBS/CG VALUES RESTORED (reboot required to take effect - not rebooting)" }
else { Write-Output "NOT RESTORED: SOP-076 RESTORE INCOMPLETE: $failed tracking file(s) kept"; exit 1 }
```

Expected output: "SOP-076 VBS/CG VALUES RESTORED (reboot required to take effect - not rebooting)"
On failure: continue

> **Note:** The restored VBS/HVCI/Credential Guard settings only take effect after the next reboot. Do NOT reboot automatically — inform the customer that a reboot is required to re-activate these protections and that it should be scheduled in an approved maintenance window.

## Rollback

Run the steps in Restore After Patching.

## Escalation

If VBS/CG cannot be disabled:
- Check if UEFI lock is preventing changes: requires firmware-level intervention
- For EC2: most instance types don't support nested virtualization for VBS
- Nitro instances on metal: may support VBS if customer specifically enabled
- Customer security team must approve disabling CG even temporarily
- If HVCI is blocking driver updates: add driver hash to CI supplemental policy
- Consider moving to instance type that fully supports VBS if customer requires it

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-076 diagnosis 1 sha256:23b918fcb588a4e1`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `23b918fcb588a4e1` |
| step 1 | windows | `6358114e141521dd` |
| step 2 | windows | `3c6dc2a1cc36b79c` |
| step 3 | windows | `8d5f3a88ddf5e459` |
| step 4 | windows | `448958d20609a3b1` |
| step 5 | windows | `9b1f8d2db54fde45` |
| validation 1 | windows | `eb502b86a032f0a0` |
| restore 1 | windows | `c1688fe2949cb6f4` |
