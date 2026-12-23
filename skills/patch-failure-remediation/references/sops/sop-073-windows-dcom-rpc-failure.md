# SOP-073: Resolve Windows Patch Failure Due to DCOM/RPC Configuration Errors

| Field | Value |
|-------|-------|
| ID | SOP-073 |
| Category | windows_dcom_rpc_failure |
| Severity | Medium |
| Risk Level | Medium |
| Platforms | Windows |
| Distributions | Windows Server 2012 R2, 2016, 2019, 2022, 2025 |
| Requires Reboot | Yes |
| Estimated Duration | 180 seconds |
| Last Validated | 2026-06-01 |

## Symptoms

- `0x80080005` ("Server execution failed") during Windows Update COM operations
- `0x800706BA` ("The RPC server is unavailable") on WUA initialization
- `0x80070721` ("A security package specific error occurred")
- Windows Update COM objects cannot be instantiated
- `Microsoft.Update.Session` creation fails in PowerShell
- Event ID 10016 DCOM permission errors for Windows Update related CLSIDs
- WMI queries to Win32_QuickFixEngineering fail

## Root Cause

DCOM/RPC failures during patching when:

- RPC service (RpcSs) not running or corrupted
- DCOM permissions changed by security hardening (2022 DCOM hardening enforcement)
- COM+ catalog corruption
- DCOM Launch/Activation permissions removed for SYSTEM or Network Service
- RPC endpoint mapper cannot resolve WUA service endpoint
- DCOM hardening update (KB5004442 chain) broke WUA COM registration
- Server 2012 R2: DCOM security level incompatible with newer update agent
- Third-party software registered conflicting COM class IDs

## Related Failure Patterns

- SOP-023 (WMI/CIM) — WMI depends on DCOM/RPC
- SOP-052 (WUA Hang) — RPC timeout can present as hang
- SOP-066 (Registry ACL) — DCOM config stored in registry

## Prerequisites

- Instance is reachable via SSM (PingStatus: Online)
- Changes to DCOM security require reboot to take effect

## Diagnosis

```powershell
Get-Service RpcSs,DcomLaunch,RpcLocator | Select-Object Name,Status,StartType
try { $session = New-Object -ComObject Microsoft.Update.Session; Write-Output "COM: WUA Session created OK" }
catch { Write-Output "COM FAILURE: $($_.Exception.Message)" }
Get-WinEvent -LogName System -MaxEvents 20 | Where-Object { $_.Id -eq 10016 -or $_.ProviderName -match 'DCOM|RPC' } | Select-Object TimeCreated,Id,Message | Select-Object -First 5
```

## Remediation Steps

### Step 1: Verify RPC and DCOM services are running

```powershell
$services = @('RpcSs','DcomLaunch','RpcEptMapper')
foreach ($svc in $services) {
    $s = Get-Service $svc -ErrorAction SilentlyContinue
    Write-Output "${svc}: $($s.Status) ($($s.StartType))"
    if ($s.Status -ne 'Running') {
        Start-Service $svc -ErrorAction SilentlyContinue
        Write-Output "  Started $svc"
    }
}
```

Expected output: Services running
On failure: continue

### Step 2: Test COM object creation for Windows Update

```powershell
$comObjects = @('Microsoft.Update.Session', 'Microsoft.Update.AutoUpdate', 'Microsoft.Update.SystemInfo')
foreach ($obj in $comObjects) {
    try {
        $instance = New-Object -ComObject $obj -ErrorAction Stop
        Write-Output "OK: $obj"
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($instance) | Out-Null
    } catch { Write-Output "FAIL: $obj - $($_.Exception.Message)" }
}
```

Expected output: COM objects created successfully
On failure: continue

### Step 3: Re-register Windows Update COM components

```powershell
$dlls = @('wuapi.dll','wuaueng.dll','wucltux.dll','wuwebv.dll','wups.dll','wups2.dll')
foreach ($dll in $dlls) {
    $path = "$env:SystemRoot\System32\$dll"
    if (Test-Path $path) { & regsvr32.exe /s $path }
}
Write-Output "WUA COM components re-registered"
```

Expected output: "WUA COM components re-registered"
On failure: continue

### Step 4: Reset DCOM default permissions if corrupted

> Note: DCOM can be disabled on purpose as hardening. If it is, this step enables it only for the patch window: it records the original `EnableDCOM` value first, and Restore After Patching puts it back after the patch Install (whether it succeeded or failed) and straight away if remediation aborts. A change to `EnableDCOM` takes effect after a reboot.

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
$trackFile = Join-Path $trackDir 'sop073-dcom.json'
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
# Check DCOM machine-wide default permissions
$dcomReg = 'HKLM:\SOFTWARE\Microsoft\Ole'
$defaultPerm = (Get-ItemProperty $dcomReg -Name 'DefaultLaunchPermission' -ErrorAction SilentlyContinue).DefaultLaunchPermission
if (-not $defaultPerm) {
    Write-Output "WARNING: Default DCOM launch permissions missing — may need repair"
} else { Write-Output "DCOM default permissions present" }
# Ensure DCOM is enabled
$enableDCOM = (Get-ItemProperty $dcomReg -Name 'EnableDCOM' -ErrorAction SilentlyContinue).EnableDCOM
if ($enableDCOM -ne 'Y') {
    Save-RegState -File $trackFile -Path $dcomReg -Name 'EnableDCOM'
    Set-ItemProperty $dcomReg -Name 'EnableDCOM' -Value 'Y'
    Write-Output "DCOM enabled for the patch window (was '$enableDCOM'; recorded in $trackFile)"
} else { Write-Output "DCOM already enabled" }
```

Expected output: DCOM configuration verified
On failure: continue

### Step 5: Verify WUA COM objects work after remediation

```powershell
try {
    $session = New-Object -ComObject Microsoft.Update.Session
    $searcher = $session.CreateUpdateSearcher()
    Write-Output "DCOM/RPC REMEDIATION OK: WUA COM operational"
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($session) | Out-Null
} catch { Write-Output "DCOM STILL BROKEN: $($_.Exception.Message)" }
```

Expected output: "DCOM/RPC REMEDIATION OK"
On failure: abort

## Validation

```powershell
try {
    $s = New-Object -ComObject Microsoft.Update.Session
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($s) | Out-Null
    "DCOM REMEDIATION OK"
} catch { "DCOM STILL FAILING" }
```

Expected: "DCOM REMEDIATION OK"

## Restore After Patching

Run these steps after the patch Install has finished — whether it succeeded or failed — and also straight away if remediation aborts. They undo only what this SOP changed, using the tracking files it wrote.

### Restore Step 1: Put back the original EnableDCOM value changed in Step 4

```powershell
$trackDir = Join-Path $env:ProgramData 'PatchRemediation'
$trusted = @('S-1-5-18', 'S-1-5-32-544')  # SYSTEM, Administrators
function Test-Trusted([string]$Path) { $trusted -contains (Get-Acl -LiteralPath $Path).GetOwner([System.Security.Principal.SecurityIdentifier]).Value }
$found = 0; $failed = 0
foreach ($n in @('sop073-dcom.json')) {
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
if ($found -eq 0) { Write-Output "NOTHING TO RESTORE: no SOP-073 tracking file found (no DCOM setting was changed)" }
elseif ($failed -eq 0) { Write-Output "SOP-073 DCOM SETTING RESTORED (takes effect after the next reboot - not rebooting)" }
else { Write-Output "NOT RESTORED: SOP-073 RESTORE INCOMPLETE: $failed tracking file(s) kept"; exit 1 }
```

Expected output: "SOP-073 DCOM SETTING RESTORED (...)" or "NOTHING TO RESTORE"
On failure: continue

> **Note:** a restored `EnableDCOM` value takes effect after the next reboot. Don't reboot automatically; tell the customer a reboot is needed to put DCOM back the way it was.

## Rollback

Run the steps in Restore After Patching. Re-registering the Windows Update COM components in Step 3 is non-destructive and isn't undone.

## Escalation

If DCOM/RPC failures persist:
- Run `sfc /scannow` to repair corrupted system DLLs
- Check Component Services (dcomcnfg) for corrupted app registrations
- For Event 10016: specific CLSID permissions need repair via Component Services MMC
- For DCOM hardening (Server 2022+): ensure KB5004442 compatibility updates applied
- If RPC service won't start: check `HKLM:\SYSTEM\CurrentControlSet\Services\RpcSs` registry entries
- COM+ catalog repair: `comrepl.exe` or re-register all COM+ applications

## Block hashes

Generated by `.github/scripts/patch_sop_manifest.py`; don't edit. Put the hash of the block you send in the
command's `Comment`: `<SOP-ID> <block> sha256:<hash>`, for example `SOP-073 diagnosis 1 sha256:458e7810044d6035`.

| Block | Platform | sha256 |
| --- | --- | --- |
| diagnosis 1 | windows | `458e7810044d6035` |
| step 1 | windows | `4d52d5375bbbae5a` |
| step 2 | windows | `0f2da47fd0a0fb3a` |
| step 3 | windows | `f372cd7f316945df` |
| step 4 | windows | `452d28504bb413f9` |
| step 5 | windows | `6bdbe1a4fd447bf6` |
| validation 1 | windows | `eea1bef243ce4590` |
| restore 1 | windows | `a0432bd86053754c` |
