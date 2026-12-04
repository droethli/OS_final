# Syntax and pure guard tests; Windows CIM/network/VirtualBox behavior requires the laptop.
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$bad=$false
Get-ChildItem "$PSScriptRoot/../scripts/*.ps1" | ForEach-Object {
    $tokens=$null;$parseErrors=$null
    $null=[System.Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$tokens,[ref]$parseErrors)
    if ($parseErrors.Count) { $bad=$true; $parseErrors | Format-List }
}
if ($bad) { throw 'PowerShell syntax errors' }
. "$PSScriptRoot/../scripts/preflight.ps1"
Assert-Id 'valid_123'
foreach ($value in @('../escape','a;whoami','')) {
    $rejected=$false
    try { Assert-Id $value } catch { $rejected=$true }
    if (-not $rejected) { throw "Identifier accepted: $value" }
}
function Invoke-Checked([string]$Program,[string[]]$Arguments) { return $script:vmFixture }
$script:vmFixture=@'
VMState="poweroff"
cpus=2
memory=4096
vram=128
graphicscontroller="vmsvga"
accelerate3d="off"
cpuexecutioncap=100
nic1="nat"
nic2="hostonly"
nictype1="82540EM"
nictype2="82540EM"
cableconnected1="off"
cableconnected2="on"
hostonlyadapter2="fixture adapter"
storagecontrollername0="SATA"
storagecontrollertype0="IntelAhci"
storagecontrollerportcount0=2
pae="on"
hwvirtex="on"
nestedpaging="on"
paravirtprovider="default"
firmware="BIOS"
'@
$settings=Get-VMSettings 'synthetic fixture'
if ($settings.state -ne 'poweroff' -or $settings.hardware.memory -ne '4096') { throw 'VM parser failed' }
$script:vmFixture += "`nnic3=`"bridged`""
$rejected=$false
try { Get-VMSettings 'synthetic fixture' | Out-Null } catch { $rejected=$true }
if (-not $rejected) { throw 'Extra NIC accepted' }

# Exercise collector writer/guard behavior using explicitly synthetic CIM/route mocks.
function Get-CimInstance([string]$ClassName,[string]$Filter) {
    if ($ClassName -eq 'Win32_OperatingSystem') {
        return [pscustomobject]@{FreePhysicalMemory=8388608;TotalVisibleMemorySize=16777216}
    }
    return [pscustomobject]@{PercentProcessorTime=20}
}
function Get-Volume([string]$FilePath) { return [pscustomobject]@{SizeRemaining=10737418240} }
function Find-NetRoute([string]$RemoteIPAddress) {
    return [pscustomobject]@{InterfaceAlias='synthetic host-only';NextHop='0.0.0.0'}
}
$temp=Join-Path ([IO.Path]::GetTempPath()) ('synthetic-host-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory $temp
try {
    & "$PSScriptRoot/../scripts/collect_host_metrics.ps1" -OutputPath "$temp/host.csv" -StopFile "$temp/stop" -AbortFile "$temp/abort" -K6PidFile "$temp/k6.pid" -VolumePath $temp -TargetIP '192.168.56.101' -HostInterface 'synthetic host-only' -DurationSeconds 1
    $rows=@(Import-Csv "$temp/host.csv")
    if ($rows.Count -lt 1 -or [double]$rows[0].available_mib -ne 8192 -or $rows[0].abort_reason) { throw "Synthetic host units/writer test failed: $($rows | ConvertTo-Json -Compress)" }
    function Find-NetRoute([string]$RemoteIPAddress) { return [pscustomobject]@{InterfaceAlias='wrong interface';NextHop='0.0.0.0'} }
    & "$PSScriptRoot/../scripts/collect_host_metrics.ps1" -OutputPath "$temp/bad.csv" -StopFile "$temp/stop" -AbortFile "$temp/abort" -K6PidFile "$temp/k6.pid" -VolumePath $temp -TargetIP '192.168.56.101' -HostInterface 'synthetic host-only' -DurationSeconds 2
    if ((Get-Content -Raw "$temp/abort") -ne 'target_route_left_approved_host_only_interface') { throw 'Route guard failed' }
} finally { Remove-Item -Recurse -Force $temp }
Write-Host 'PowerShell syntax, identifiers, VM guards and synthetic host writer/route guard passed. Actual Windows orchestration not exercised.'
. "$PSScriptRoot/test_guest_configuration.ps1"
