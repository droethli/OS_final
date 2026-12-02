# Shared PowerShell 7 functions. No VM or security settings are modified.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
[Threading.Thread]::CurrentThread.CurrentCulture=[Globalization.CultureInfo]::InvariantCulture

function Write-JsonFile($Path, $Object) {
    $text = $Object | ConvertTo-Json -Depth 60
    [IO.File]::WriteAllText($Path, $text + "`n", [Text.UTF8Encoding]::new($false))
}

function Assert-Id([string]$Value) {
    if ($Value -cnotmatch '^[A-Za-z0-9_-]{1,64}$') { throw "Invalid identifier: $Value" }
}

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    $output = & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
    return ($output -join "`n")
}

function Invoke-Guest($Config, [string]$IP, [string]$Command) {
    return Invoke-Checked ssh @('-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        '-o','ConnectTimeout=10',"$($Config.ssh_user)@$IP", "cd $($Config.guest_repo) && $Command")
}

function Get-Clock($Config, [string]$IP) {
    $samples = for ($i=0; $i -lt 5; $i++) {
        $begin = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000.0
        $guestTime = [double](Invoke-Guest $Config $IP '.venv/bin/python -c "import time; print(time.time())"')
        $end = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()/1000.0
        @{ host_epoch_s=($begin+$end)/2; offset_s=$guestTime-($begin+$end)/2;
           rtt_s=$end-$begin; uncertainty_s=($end-$begin)/2 }
    }
    return $samples | Sort-Object rtt_s | Select-Object -First 1
}

function Get-VMSettings([string]$Name) {
    $raw = Invoke-Checked VBoxManage @('showvminfo',$Name,'--machinereadable')
    $values = @{}
    foreach ($line in $raw -split "`n") {
        if ($line -match '^([^=]+)=(.*)$') { $values[$matches[1].Trim('"')]=$matches[2].Trim('"') }
    }
    $keys = @('cpus','memory','vram','graphicscontroller','accelerate3d','cpuexecutioncap',
        'nic1','nic2','nictype1','nictype2','cableconnected1','cableconnected2','hostonlyadapter2',
        'storagecontrollername0','storagecontrollertype0','storagecontrollerportcount0',
        'pae','hwvirtex','nestedpaging','paravirtprovider','firmware')
    $hardware = [ordered]@{}
    foreach ($key in $keys) {
        if (-not $values.ContainsKey($key)) { throw "Missing VirtualBox hardware field $key; review version support" }
        $hardware[$key]=$values[$key]
    }
    if ($values['nic1'] -ne 'nat' -or $values['cableconnected1'] -ne 'off' -or
        $values['nic2'] -ne 'hostonly' -or $values['cableconnected2'] -ne 'on') {
        throw 'Require disconnected NAT adapter 1 and connected host-only adapter 2'
    }
    foreach ($key in @('nic3','nic4','nic5','nic6','nic7','nic8')) {
        if ($values.ContainsKey($key) -and $values[$key] -ne 'none') { throw 'Unexpected extra NIC' }
    }
    if ($raw -match '(?m)^Forwarding\(') { throw 'NAT forwarding is outside scope' }
    return @{ state=$values['VMState']; hardware=$hardware }
}

function Invoke-Preflight($Config, [string]$IP, [string]$OSLabel, [string]$Mode, $TrafficProfile, [string]$Python) {
    if ($Config.ssh_user -cnotmatch '^[a-z_][a-z0-9_-]{0,31}$' -or
        $Config.guest_repo -cnotmatch '^/[A-Za-z0-9_./-]+$') { throw 'Unsafe SSH user/repository path' }
    $allowed = @($Config.guests.desktop.ip, $Config.guests.server.ip)
    if ($allowed[0] -eq $allowed[1] -or $Config.guests.$OSLabel.ip -ne $IP) { throw 'Wrong OS/IP mapping' }
    $env:CHECK_IP=$IP; $env:CHECK_ALLOWED=$allowed -join ','; $env:CHECK_SUBNET=$Config.host_only_subnet
    $null = Invoke-Checked $Python @('-c','import os; from scripts.common import target; print(target(os.environ["CHECK_IP"],os.environ["CHECK_ALLOWED"].split(","),os.environ["CHECK_SUBNET"]))')
    $route = Find-NetRoute -RemoteIPAddress $IP | Select-Object -Last 1
    if ($route.InterfaceAlias -ne $Config.host_only_interface -or $route.NextHop -ne '0.0.0.0') {
        throw 'Target route is not the explicitly configured direct host-only interface'
    }
    $active = Get-VMSettings $Config.guests.$OSLabel.vm
    if ($active.state -ne 'running') { throw 'Selected guest is not running' }
    $otherOS = if ($OSLabel -eq 'desktop') { 'server' } else { 'desktop' }
    $other = Get-VMSettings $Config.guests.$otherOS.vm
    if (($active.hardware | ConvertTo-Json -Compress) -ne ($other.hardware | ConvertTo-Json -Compress)) {
        throw 'Guest virtual hardware differs'
    }
    if ($Mode -ne 'demo' -and $other.state -ne 'poweroff') { throw 'Other VM must be powered off' }
    $k6 = Invoke-Checked k6 @('version')
    if (-not $k6.StartsWith($Config.k6_version)) { throw 'k6 differs from configured pinned version' }
    $guest = (Invoke-Guest $Config $IP '.venv/bin/python -m scripts.guest_metadata') | ConvertFrom-Json -AsHashtable
    if ($guest.distribution.ID -ne 'ubuntu' -or $guest.distribution.VERSION_ID -ne '24.04' -or $guest.root_filesystem -ne 'ext4') { throw 'Require Ubuntu 24.04 LTS with the agreed ext4 guest filesystem' }
    $local = (Invoke-Checked $Python @('-c','import json; from scripts.common import git_state,source_hashes; print(json.dumps(dict(**git_state(),source_hashes=source_hashes())))')) | ConvertFrom-Json -AsHashtable
    if ($guest.commit -ne $local.commit) { throw 'Host/guest Git commit mismatch' }
    foreach ($key in $local.source_hashes.Keys) {
        if ($guest.source_hashes[$key] -ne $local.source_hashes[$key]) { throw "Source hash mismatch: $key" }
    }
    if ($guest.source_hashes.Count -ne $local.source_hashes.Count) { throw 'Guest source inventory differs' }
    if ($guest.reboot_required) { throw 'Guest requires reboot' }
    $cpu = @(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
    $system = Get-CimInstance Win32_ComputerSystem
    $windows = Get-CimInstance Win32_OperatingSystem
    if ($windows.FreePhysicalMemory*1024 -lt [Math]::Max(512MB,.05*$windows.TotalVisibleMemorySize*1024)) { throw 'Insufficient available host memory before traffic' }
    $hostInfo = @{ cpu=$cpu; ram_bytes=[long]$system.TotalPhysicalMemory;
        windows_build=$windows.BuildNumber; windows_version=$windows.Version;
        virtualbox=(Invoke-Checked VBoxManage @('--version')); k6=$k6;
        logical_processors=[Environment]::ProcessorCount;
        power_plan=(Invoke-Checked powercfg @('/getactivescheme')) }
    if ($Mode -eq 'formal') {
        if (-not $local.clean -or -not $guest.clean -or $local.commit -ne $TrafficProfile.freeze.commit) { throw 'Formal requires clean frozen commit on host and guest' }
        if ($guest.uptime_s -gt 600) { throw 'Formal requires fresh guest reboot/login; uptime over 600 s' }
        foreach ($key in $TrafficProfile.freeze.source_hashes.Keys) {
            if ($local.source_hashes[$key] -ne $TrafficProfile.freeze.source_hashes[$key]) { throw 'Frozen source mismatch' }
        }
        $frozen = $TrafficProfile.freeze.software.guests[$OSLabel]
        foreach ($key in @('python','python_build','python_compiler','dependencies','kernel','logical_cpus','mem_total_kib','root_filesystem')) {
            $a = $guest[$key] | ConvertTo-Json -Depth 10 -Compress
            $b = $frozen[$key] | ConvertTo-Json -Depth 10 -Compress
            if ($key -eq 'dependencies') {
                foreach ($dep in $frozen[$key].Keys) { if ($guest[$key][$dep] -ne $frozen[$key][$dep]) { throw 'Frozen dependencies differ' } }
            } elseif ($a -ne $b) { throw "Frozen runtime differs: $key" }
        }
        foreach ($key in $active.hardware.Keys) {
            if ($TrafficProfile.freeze.hardware.vm[$key] -ne $active.hardware[$key]) { throw "Frozen VM setting differs: $key" }
        }
        if ($TrafficProfile.freeze.monitoring.interface -ne $Config.guest_interface -or $TrafficProfile.freeze.monitoring.device -ne $Config.guest_device) { throw 'Frozen monitoring NIC/device differs' }
        foreach ($key in @('ram_bytes','windows_build','windows_version','virtualbox','k6','power_plan','logical_processors')) {
            if ($TrafficProfile.freeze.hardware.host[$key] -ne $hostInfo[$key]) { throw "Frozen host differs: $key" }
        }
        if (($TrafficProfile.freeze.hardware.host.cpu | ConvertTo-Json -Compress) -ne ($hostInfo.cpu | ConvertTo-Json -Compress)) { throw 'Frozen physical CPU differs' }
    }
    return @{ guest=$guest; host_info=$hostInfo; vm=$active.hardware; local=$local; k6=$k6 }
}
