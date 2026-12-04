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

function Assert-K6Version([string]$Observed,[string]$Configured) {
    foreach ($entry in @($Configured,$Observed)) {
        if ($entry.Trim() -notmatch '^k6(?:\.exe)? v(?<version>[0-9]+\.[0-9]+\.[0-9]+)(?: \([^\r\n()]*\))?$' -or
            $matches.version -cne '1.0.0') { throw 'k6 requires exact pinned v1.0.0 (k6 or k6.exe name); observed/configured version mismatch' }
    }
}

function Get-GuestSettings($Config, [string]$OSLabel) {
    if ($Config['schema_version'] -ne 2) { throw 'Configuration schema 2 required. Move ssh_user, guest_repo, guest_interface and guest_device into each guests.desktop/server record; see local_config.example.json.' }
    foreach ($field in @('host_only_subnet','host_only_ip','host_only_interface','host_only_adapter_description','k6_version')) {
        if (-not $Config[$field]) { throw "Missing configuration field: $field" }
    }
    if ($OSLabel -notin @('desktop','server')) { throw 'Unknown OS label' }
    $selected=$Config.guests[$OSLabel]
    if (-not $selected) { throw "Missing guests.$OSLabel configuration" }
    foreach ($field in @('ip','vm','ssh_user','guest_repo','guest_interface','guest_device')) {
        if (-not $selected[$field]) { throw "Unverified guests.$OSLabel.$field : replace its null value with an observed value before smoke testing" }
    }
    $exception=Get-HardwareException
    if ($selected['expected_graphics_controller'] -cne $exception.graphicscontroller_by_os[$OSLabel]) { throw "Set guests.$OSLabel.expected_graphics_controller to '$($exception.graphicscontroller_by_os[$OSLabel])' from the authorized contract; see local_config.example.json" }
    $address=[Net.IPAddress]::Parse($selected.ip)
    $bytes=$address.GetAddressBytes()
    if ($address.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or $address.ToString() -cne $selected.ip -or
        -not ($bytes[0] -eq 10 -or ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or ($bytes[0] -eq 192 -and $bytes[1] -eq 168))) { throw 'Only canonical private guest IPv4 addresses are allowed' }
    $subnetParts=$Config.host_only_subnet -split '/'
    $network=[Net.IPAddress]::Parse($subnetParts[0]);$prefix=[int]$subnetParts[1]
    if ($network.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or $prefix -lt 1 -or $prefix -gt 30) { throw 'Invalid host-only IPv4 subnet' }
    $networkBytes=$network.GetAddressBytes()
    for ($i=0;$i -lt 4;$i++) {
        $bits=[Math]::Min(8,[Math]::Max(0,$prefix-$i*8));$mask=[int](256-[Math]::Pow(2,8-$bits))
        if (($bytes[$i] -band $mask) -ne $networkBytes[$i]) { throw 'Guest IP lies outside the explicit host-only subnet' }
    }
    if ($selected.ssh_user -cnotmatch '^[a-z_][a-z0-9_-]{0,31}$' -or $selected.ssh_user -eq 'root') { throw "Invalid/unprivileged SSH user required for $OSLabel" }
    if ($selected.guest_repo -cnotmatch '^/[A-Za-z0-9_./-]+$' -or $selected.guest_repo -match '(^|/)\.\.(/|$)') { throw "Unsafe absolute repository path for $OSLabel" }
    if ($selected.guest_interface -cnotmatch '^[A-Za-z0-9_.-]+$' -or $selected.guest_device -cnotmatch '^[A-Za-z0-9_-]+$') { throw "Invalid interface/device for $OSLabel" }
    if ($selected.vm -match '[\r\n"]' -or $selected.vm.Length -gt 128) { throw 'Invalid VirtualBox VM name' }
    if ($Config['app_port'] -ne 8000 -or $Config['ssh_port'] -ne 22) { throw 'This experiment requires application port 8000 and SSH port 22' }
    return $selected
}

function Get-GuestForIP($Config, [string]$IP) {
    $labels=@('desktop','server' | Where-Object { $Config.guests[$_].ip -ceq $IP })
    if ($labels.Count -ne 1) { throw 'IP must map to exactly one explicitly configured guest' }
    return Get-GuestSettings $Config $labels[0]
}

function Get-SSHArguments($Config, [string]$IP, [string]$Command) {
    $selected=Get-GuestForIP $Config $IP
    return @('-p',[string]$Config.ssh_port,'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        '-o','ConnectTimeout=10',"$($selected.ssh_user)@$IP", "cd $($selected.guest_repo) && $Command")
}

function Invoke-Guest($Config, [string]$IP, [string]$Command) {
    return Invoke-Checked ssh (Get-SSHArguments $Config $IP $Command)
}

function Assert-SingleGuest($Active, $Other, [string]$Mode) {
    if ($Active.state -ne 'running') { throw 'Selected guest is not running' }
    if ($Other.state -ne 'poweroff') { throw "Other VM must be powered off for $Mode; observed state: $($Other.state)" }
}

function Assert-RunningVMList([string]$Output,[string]$SelectedName) {
    $names=@(foreach ($line in $Output -split "`n") { if ($line -match '^"([^"]+)"\s+\{') { $matches[1] } })
    if ($names.Count -ne 1 -or $names[0] -cne $SelectedName) { throw 'Exactly one VirtualBox VM, the selected guest, may be running; shut down other VMs before collection' }
}

function Assert-HostOnlyAdapter($Config, [string]$IP) {
    $route=Find-NetRoute -RemoteIPAddress $IP | Select-Object -Last 1
    if ($route.InterfaceAlias -cne $Config.host_only_interface -or $route.NextHop -ne '0.0.0.0') {
        throw "Target route must use alias '$($Config.host_only_interface)' directly; observed '$($route.InterfaceAlias)' via '$($route.NextHop)'. Adapter description is not the Windows alias."
    }
    $adapter=Get-NetAdapter -Name $Config.host_only_interface
    if ($adapter.Name -cne $Config.host_only_interface -or $adapter.InterfaceDescription -cne $Config.host_only_adapter_description) { throw 'Host-only adapter alias/description differs from the verified local configuration' }
    $prefix=[int]($Config.host_only_subnet -split '/')[1]
    $addresses=@(Get-NetIPAddress -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4)
    if (-not @($addresses | Where-Object { $_.IPAddress -eq $Config.host_only_ip -and $_.PrefixLength -eq $prefix }).Count) { throw 'Host-only IPv4 address/prefix differs from configured host_only_ip/subnet' }
}

function Assert-GuestCompatibility($Guest, $Selected, [string]$OSLabel) {
    if ($Guest['compatibility_errors'] -and $Guest.compatibility_errors.Count) { throw "$OSLabel compatibility discrepancy: $($Guest.compatibility_errors -join '; ')" }
    if ($Guest.distribution.ID -ne 'ubuntu' -or $Guest.distribution.VERSION_ID -ne '26.04' -or $Guest.distribution.PRETTY_NAME -notmatch '^Ubuntu 26\.04\.1 LTS') { throw "$OSLabel reports $($Guest.distribution.PRETTY_NAME); revised contract requires Ubuntu 26.04.1 LTS. No workload started." }
    if ($Guest.python -ne '3.14.4' -or $Guest.python_implementation -ne 'CPython') { throw "$OSLabel reports $($Guest.python_implementation) $($Guest.python); revised contract requires CPython 3.14.4 on both guests, with exact builds matched before freeze" }
    if ($Guest.root_filesystem -ne 'ext4') { throw "$OSLabel root filesystem is $($Guest.root_filesystem); contract requires ext4" }
    if ($Guest['monitor_inventory_error']) { throw "$OSLabel monitoring inventory failed: $($Guest.monitor_inventory_error)" }
    if ($Selected.guest_interface -notin $Guest.network_interfaces) { throw "$OSLabel NIC '$($Selected.guest_interface)' not found. Observed: $($Guest.network_interfaces -join ', ')" }
    if ($Guest.root_disks.Count -ne 1 -or $Selected.guest_device -ne $Guest.root_disks[0]) { throw "$OSLabel disk '$($Selected.guest_device)' must be the single whole virtual disk underlying root; observed: $($Guest.root_disks -join ', ')" }
}

function Assert-SharedProfile($Existing, [string]$ExperimentId, [string]$Hash) {
    if ($Existing.phase -eq 'formal' -and $Existing.experiment_id -eq $ExperimentId -and
        $Existing['commit'] -and $Existing.status -ne 'preflight_failed' -and $Existing.profile_sha256 -ne $Hash) {
        throw 'Formal profile differs from an existing attempt in this experiment. Preserve it and start a new experiment version after repiloting both.'
    }
}

function Get-SCPArguments($Config, [string]$IP, [string]$Remote, [string]$Destination) {
    $selected=Get-GuestForIP $Config $IP
    return @('-q','-P',[string]$Config.ssh_port,'-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        "$($selected.ssh_user)@${IP}:$Remote/*",$Destination)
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

function Get-HardwareException {
    return Get-Content -Raw "$PSScriptRoot/hardware_contract.json" | ConvertFrom-Json -AsHashtable
}

function Assert-VMHardwarePair($VMs) {
    $exception=Get-HardwareException
    if ($VMs.Count -ne 2 -or -not $VMs.Contains('desktop') -or -not $VMs.Contains('server')) { throw 'Both per-OS virtual hardware records required' }
    foreach ($label in @('desktop','server')) {
        $vm=$VMs[$label]
        foreach ($key in @('graphicscontroller','vram','accelerate3d')) {
            $expected=if ($key -eq 'graphicscontroller') { $exception.graphicscontroller_by_os[$label] } else { $exception[$key] }
            if ($vm[$key] -cne $expected) { throw "$label $key must be '$expected'; observed '$($vm[$key])'" }
        }
    }
    $keys=@($VMs.desktop.Keys)+@($VMs.server.Keys) | Sort-Object -Unique
    $differences=@(foreach ($key in $keys) {
        if ($key -ne 'graphicscontroller' -and ($VMs.desktop[$key] -cne $VMs.server[$key] -or
            -not $VMs.desktop.Contains($key) -or -not $VMs.server.Contains($key))) { $key }
    })
    if ($differences.Count) { throw "Guest virtual hardware differs outside authorized graphics exception: $($differences -join ', ')" }
}

function Assert-FrozenVMHardware($VMs, $Hardware, [string]$OSLabel) {
    if ($Hardware['vm_by_os']) {
        Assert-VMHardwarePair $Hardware.vm_by_os
        $exception=Get-HardwareException
        if (($Hardware.exception | ConvertTo-Json -Depth 10 -Compress) -ne ($exception | ConvertTo-Json -Depth 10 -Compress)) { throw 'Frozen hardware exception differs from authorized contract' }
        foreach ($label in @('desktop','server')) {
            $observed=$VMs[$label];$frozen=$Hardware.vm_by_os[$label]
            if ($observed.Count -ne $frozen.Count) { throw "Frozen VM inventory differs: $label" }
            foreach ($key in $observed.Keys) {
                if ($frozen[$key] -cne $observed[$key]) { throw "Frozen VM setting differs: $label.$key" }
            }
        }
        $common=$Hardware.vm
        if ($common.Count -ne $VMs.desktop.Count-1 -or $common.Contains('graphicscontroller')) { throw 'Frozen common VM hardware inventory differs' }
        foreach ($key in $common.Keys) {
            if ($common[$key] -cne $VMs.desktop[$key]) { throw "Frozen common VM setting differs: $key" }
        }
    } else {
        foreach ($key in $VMs[$OSLabel].Keys) {
            if ($Hardware.vm[$key] -cne $VMs[$OSLabel][$key]) { throw "Frozen VM setting differs: $key" }
        }
    }
}

function Invoke-Preflight($Config, [string]$IP, [string]$OSLabel, [string]$Mode, $TrafficProfile, [string]$Python) {
    $selected=Get-GuestSettings $Config $OSLabel
    $allowed = @($Config.guests.desktop.ip, $Config.guests.server.ip)
    if ($allowed[0] -eq $allowed[1] -or $Config.guests.$OSLabel.ip -ne $IP) { throw 'Wrong OS/IP mapping' }
    $env:CHECK_IP=$IP; $env:CHECK_ALLOWED=$allowed -join ','; $env:CHECK_SUBNET=$Config.host_only_subnet
    $null = Invoke-Checked $Python @('-c','import os; from scripts.common import target; print(target(os.environ["CHECK_IP"],os.environ["CHECK_ALLOWED"].split(","),os.environ["CHECK_SUBNET"]))')
    if ($IP -eq $Config.host_only_ip) { throw 'Guest target cannot be the Windows host address' }
    Assert-HostOnlyAdapter $Config $IP
    $active = Get-VMSettings $selected.vm
    $otherOS = if ($OSLabel -eq 'desktop') { 'server' } else { 'desktop' }
    if (-not $Config.guests[$otherOS]['vm']) { throw "Verify guests.$otherOS.vm before checking that the other VM is powered off" }
    $other = Get-VMSettings $Config.guests[$otherOS].vm
    Assert-SingleGuest $active $other $Mode
    Assert-RunningVMList (Invoke-Checked VBoxManage @('list','runningvms')) $selected.vm
    $vms=@{};$vms[$OSLabel]=$active.hardware;$vms[$otherOS]=$other.hardware
    Assert-VMHardwarePair $vms
    $k6 = Invoke-Checked k6 @('version')
    Assert-K6Version $k6 $Config.k6_version
    $guest = (Invoke-Guest $Config $IP '.venv/bin/python -m scripts.guest_metadata') | ConvertFrom-Json -AsHashtable
    Assert-GuestCompatibility $guest $selected $OSLabel
    if ($selected['ip_assignment'] -notin @('static','reserved')) { Write-Warning "$OSLabel IP assignment is unverified; confirm static addressing or a reservation before profile freeze/formal testing" }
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
        foreach ($key in @('python','python_implementation','python_build','python_compiler','dependencies','kernel','logical_cpus','mem_total_kib','root_filesystem','distribution')) {
            $a = $guest[$key] | ConvertTo-Json -Depth 10 -Compress
            $b = $frozen[$key] | ConvertTo-Json -Depth 10 -Compress
            if ($key -eq 'dependencies') {
                foreach ($dep in $frozen[$key].Keys) { if ($guest[$key][$dep] -ne $frozen[$key][$dep]) { throw 'Frozen dependencies differ' } }
            } elseif ($a -ne $b) { throw "Frozen runtime differs: $key" }
        }
        Assert-FrozenVMHardware $vms $TrafficProfile.freeze.hardware $OSLabel
        if ($selected['ip_assignment'] -notin @('static','reserved')) { throw 'Formal requires verified static/reserved target addressing' }
        $frozenMonitor=if ($TrafficProfile.freeze['monitoring_by_os']) { $TrafficProfile.freeze.monitoring_by_os[$OSLabel] } else { $TrafficProfile.freeze.monitoring }
        if ($frozenMonitor.interface -ne $selected.guest_interface -or $frozenMonitor.device -ne $selected.guest_device) { throw 'Frozen monitoring NIC/device differs for selected OS' }
        if ($TrafficProfile.freeze['targets_by_os']) {
            $frozenTarget=$TrafficProfile.freeze.targets_by_os[$OSLabel]
            if ($frozenTarget.guest_ip -ne $IP -or $frozenTarget.host_interface -ne $Config.host_only_interface -or $frozenTarget.subnet -ne $Config.host_only_subnet) { throw 'Frozen host-only target mapping differs' }
        }
        foreach ($key in @('ram_bytes','windows_build','windows_version','virtualbox','k6','power_plan','logical_processors')) {
            if ($TrafficProfile.freeze.hardware.host[$key] -ne $hostInfo[$key]) { throw "Frozen host differs: $key" }
        }
        if (($TrafficProfile.freeze.hardware.host.cpu | ConvertTo-Json -Compress) -ne ($hostInfo.cpu | ConvertTo-Json -Compress)) { throw 'Frozen physical CPU differs' }
    }
    return @{ guest=$guest; host_info=$hostInfo; vm=$active.hardware; vm_by_os=$vms;
        hardware_exception=(Get-HardwareException); local=$local; k6=$k6 }
}
