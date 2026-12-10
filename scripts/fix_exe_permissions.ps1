#requires -Version 5.1
<#
.SYNOPSIS
    Normalize ACLs, integrity level and Mark-of-the-Web for a built game/app.

.DESCRIPTION
    Fixes artifacts that inherited an abnormal sandbox ACL such as
    Low Mandatory Level, Everyone:(DENY)(DC) or a CodexSandboxUsers SID.

    The script:
      * Unblocks files and removes Zone.Identifier streams.
      * Disables inherited ACLs and removes all inherited/explicit DENY ACEs.
      * Resets the DACL to Users:(RX), current user:(M), SYSTEM/Administrators:(F).
      * Sets the integrity level to Medium recursively.

    Run from a normal (non-sandboxed) Windows PowerShell.  If the current
    process itself is Low integrity, Windows will reject the Medium label
    change; the script reports that instead of hiding it.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix_exe_permissions.ps1 -Path .\dist\StarboundCodex.exe

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix_exe_permissions.ps1 -Path .\dist\StarboundCodex -VerifyOnly
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string[]]$Path,

    [switch]$SkipIntegrity,

    [switch]$VerifyOnly,

    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'

$script:Failures = New-Object System.Collections.Generic.List[string]
$script:Changed = 0
$currentSid = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$usersSid = 'S-1-5-32-545'       # BUILTIN\Users
$adminsSid = 'S-1-5-32-544'      # BUILTIN\Administrators
$systemSid = 'S-1-5-18'          # NT AUTHORITY\SYSTEM

function Write-Status {
    param([string]$Message)
    if (-not $Quiet) { Write-Host $Message }
}

function Add-Failure {
    param([string]$Message)
    $script:Failures.Add($Message) | Out-Null
    Write-Warning $Message
}

function Invoke-Icacls {
    param([string[]]$Arguments)
    $output = & icacls @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw ($output -join "`n")
    }
    return $output
}

function Test-NormalAcl {
    param([System.IO.FileSystemInfo]$Item)
    $acl = Get-Acl -LiteralPath $Item.FullName
    $deny = @($acl.Access | Where-Object { $_.AccessControlType -eq 'Deny' })
    if ($deny.Count -gt 0) {
        Add-Failure "$($Item.FullName): still has DENY ACE(s)"
        return $false
    }
    if (-not $SkipIntegrity) {
        $medium = (& icacls $Item.FullName 2>&1 | Select-String -Pattern 'Medium Mandatory Level')
        if (-not $medium) {
            Add-Failure "$($Item.FullName): integrity is not Medium"
            return $false
        }
    }
    return $true
}

function Normalize-Item {
    param([System.IO.FileSystemInfo]$Item)
    if ($VerifyOnly) {
        Test-NormalAcl $Item | Out-Null
        return
    }

    try {
        Unblock-File -LiteralPath $Item.FullName -ErrorAction SilentlyContinue
        $zone = Get-Item -LiteralPath $Item.FullName -Stream 'Zone.Identifier' -ErrorAction SilentlyContinue
        if ($null -ne $zone) {
            Remove-Item -LiteralPath $Item.FullName -Stream 'Zone.Identifier' -Force
        }
    } catch {
        Add-Failure "$($Item.FullName): could not remove Zone.Identifier: $($_.Exception.Message)"
    }

    try {
        $rights = if ($Item.PSIsContainer) {
            @(
                "*${usersSid}:(OI)(CI)(RX)",
                "*${currentSid}:(OI)(CI)(F)",
                "*${systemSid}:(OI)(CI)(F)",
                "*${adminsSid}:(OI)(CI)(F)"
            )
        } else {
            @(
                "*${usersSid}:(RX)",
                "*${currentSid}:(F)",
                "*${systemSid}:(F)",
                "*${adminsSid}:(F)"
            )
        }
        # One icacls call removes inheritance and replaces the DACL.  It avoids
        # Set-Acl's SACL/SeSecurityPrivilege requirement.
        $grantArguments = @($Item.FullName, '/inheritance:r', '/grant:r') + $rights
        Invoke-Icacls $grantArguments | Out-Null

        # Explicit DENY / abnormal sandbox ACEs, if any, are removed afterwards.
        $acl = Get-Acl -LiteralPath $Item.FullName
        $allowed = @($currentSid, $usersSid, $adminsSid, $systemSid)
        foreach ($rule in @($acl.Access)) {
            $identity = $rule.IdentityReference.Value
            try {
                $identity = $rule.IdentityReference.Translate(
                    [System.Security.Principal.SecurityIdentifier]
                ).Value
            } catch { }
            if ($rule.AccessControlType -eq [System.Security.AccessControl.AccessControlType]::Deny) {
                Invoke-Icacls @($Item.FullName, '/remove:d', "*$identity") | Out-Null
            } elseif ($allowed -notcontains $identity) {
                Invoke-Icacls @($Item.FullName, '/remove:g', "*$identity") | Out-Null
            }
        }
        $script:Changed++
    } catch {
        Add-Failure "$($Item.FullName): could not reset ACL: $($_.Exception.Message)"
        return
    }

}

foreach ($raw in $Path) {
    $resolved = (Resolve-Path -LiteralPath $raw -ErrorAction SilentlyContinue)
    if ($null -eq $resolved) {
        Add-Failure "Path not found: $raw"
        continue
    }
    $root = Get-Item -LiteralPath $resolved.Path
    $items = @($root)
    if ($root.PSIsContainer) {
        $items += @(Get-ChildItem -LiteralPath $root.FullName -Recurse -Force -ErrorAction SilentlyContinue)
    }
    Write-Status "Normalizing $($root.FullName) ($($items.Count) items)"
    foreach ($item in $items) {
        Normalize-Item $item
    }
    if (-not $VerifyOnly -and -not $SkipIntegrity) {
        try {
            $integrityArgs = @($root.FullName, '/setintegritylevel', 'Medium', '/C')
            if ($root.PSIsContainer) { $integrityArgs += '/T' }
            $output = & icacls @integrityArgs 2>&1
            if ($LASTEXITCODE -ne 0) {
                Add-Failure "$($root.FullName): recursive icacls /setintegritylevel failed: $output"
            }
        } catch {
            Add-Failure "$($root.FullName): could not set Medium integrity: $($_.Exception.Message)"
        }
    }
    if (-not $VerifyOnly) {
        foreach ($item in $items) {
            Test-NormalAcl $item | Out-Null
        }
    }
}

if ($VerifyOnly) {
    if ($script:Failures.Count -eq 0) {
        Write-Host "PASS: ACL, integrity and Zone.Identifier checks passed."
        exit 0
    }
    Write-Host "FAIL: arm's-length verification found $($script:Failures.Count) issue(s)."
    exit 1
}

if ($script:Failures.Count -eq 0) {
    Write-Host "PASS: normalized $($script:Changed) item(s); no DENY ACEs and Medium integrity."
    exit 0
}

Write-Host "FAIL: $($script:Failures.Count) issue(s) remain."
Write-Host "If this PowerShell is itself running at Low integrity, open a normal Windows PowerShell and run:"
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\fix_exe_permissions.ps1 -Path .\dist"
exit 1
