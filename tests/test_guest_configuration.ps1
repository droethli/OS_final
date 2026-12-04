# SYNTHETIC fixtures. Uses no SSH, real Windows adapters, VMs, or benchmark traffic.
. "$PSScriptRoot/../scripts/preflight.ps1"
function Expect-Rejection([scriptblock]$Action,[string]$Message) {
    try { & $Action | Out-Null } catch {
        if ($_.Exception.Message -notmatch $Message) { throw "Unexpected rejection: $_" }
        return
    }
    throw "Expected rejection matching: $Message"
}
function Copy-Fixture($Value) { return $Value | ConvertTo-Json -Depth 30 | ConvertFrom-Json -AsHashtable }
$fixture=@{
    schema_version=2;host_only_interface='Ethernet 3';host_only_ip='192.168.56.1';
    host_only_subnet='192.168.56.0/24';host_only_adapter_description='VirtualBox Host-Only Ethernet Adapter';
    app_port=8000;ssh_port=22;k6_version='k6 v1.0.0';
    guests=@{
        desktop=@{ip='192.168.56.101';vm='Synthetic Desktop';ssh_user='desktop_fixture';guest_repo='/home/desktop_fixture/checkout';guest_interface='ens37';guest_device='nvme0n1';ip_assignment='static'};
        server=@{ip='192.168.56.102';vm='Synthetic Server';ssh_user='server';guest_repo='/home/server/OS_final';guest_interface='enp0s8';guest_device='vda';ip_assignment='static'}
    }
}
foreach ($label in @('desktop','server')) {
    $guest=$fixture.guests[$label]
    $argsForGuest=Get-SSHArguments $fixture $guest.ip 'read-only command'
    if ($argsForGuest -notcontains "$($guest.ssh_user)@$($guest.ip)" -or
        $argsForGuest[-1] -ne "cd $($guest.guest_repo) && read-only command") { throw 'Wrong per-guest SSH mapping' }
    $copyArgs=Get-SCPArguments $fixture $guest.ip "$($guest.guest_repo)/data/raw/smoke/test" '/synthetic/output'
    if ($copyArgs -notcontains "$($guest.ssh_user)@$($guest.ip):$($guest.guest_repo)/data/raw/smoke/test/*") { throw 'Wrong per-guest scp mapping' }
    if ((Get-GuestSettings $fixture $label).guest_interface -ne $guest.guest_interface) { throw 'Wrong per-guest monitoring mapping' }
}
$unknown=Copy-Fixture $fixture;$unknown.guests.desktop.guest_device=$null
Expect-Rejection { Get-GuestSettings $unknown desktop } 'Unverified.*guest_device'
Get-GuestSettings $unknown server | Out-Null
$legacy=Copy-Fixture $fixture;$legacy.schema_version=1
Expect-Rejection { Get-GuestSettings $legacy server } 'schema 2 required'
Expect-Rejection { Get-GuestForIP $fixture '8.8.8.8' } 'exactly one'
$public=Copy-Fixture $fixture;$public.guests.server.ip='8.8.8.8'
Expect-Rejection { Get-SSHArguments $public '8.8.8.8' 'do not connect' } 'private guest IPv4'
$offNetwork=Copy-Fixture $fixture;$offNetwork.guests.server.ip='192.168.3.6'
Expect-Rejection { Get-SSHArguments $offNetwork '192.168.3.6' 'do not connect' } 'outside.*subnet'
foreach ($unsafe in @('root','bad;user')) {
    $invalid=Copy-Fixture $fixture;$invalid.guests.server.ssh_user=$unsafe
    Expect-Rejection { Get-GuestSettings $invalid server } 'SSH user'
}
$invalid=Copy-Fixture $fixture;$invalid.guests.server.guest_repo='/tmp/../private'
Expect-Rejection { Get-GuestSettings $invalid server } 'repository path'

# Every collection mode requires the other VM fully off, including this laptop's demo.
foreach ($mode in @('smoke','pilot','formal','demo')) {
    Assert-SingleGuest @{state='running'} @{state='poweroff'} $mode
    foreach ($state in @('running','paused','saved')) {
        Expect-Rejection { Assert-SingleGuest @{state='running'} @{state=$state} $mode } 'powered off'
    }
}
Assert-RunningVMList '"Synthetic Desktop" {not-a-real-uuid}' 'Synthetic Desktop'
Expect-Rejection { Assert-RunningVMList '"Synthetic Desktop" {fixture1}
"Unrelated Synthetic VM" {fixture2}' 'Synthetic Desktop' } 'Exactly one VirtualBox VM'
Expect-Rejection { Assert-RunningVMList '' 'Synthetic Desktop' } 'Exactly one VirtualBox VM'

$observation=@{distribution=@{ID='ubuntu';VERSION_ID='26.04';PRETTY_NAME='Ubuntu 26.04.1 LTS'};
    python='3.14.4';python_implementation='CPython';root_filesystem='ext4';compatibility_errors=@();
    monitor_inventory_error=$null;network_interfaces=@('lo','enp0s8');root_disks=@('vda')}
Assert-GuestCompatibility $observation $fixture.guests.server server
$wrong=Copy-Fixture $observation;$wrong.distribution.VERSION_ID='24.04';$wrong.distribution.PRETTY_NAME='Ubuntu 24.04.3 LTS'
Expect-Rejection { Assert-GuestCompatibility $wrong $fixture.guests.server server } '24.04.3.*26.04.1'
$wrong=Copy-Fixture $observation;$wrong.python='3.12.3'
Expect-Rejection { Assert-GuestCompatibility $wrong $fixture.guests.server server } '3.12.3.*3.14.4'
$wrong=Copy-Fixture $observation;$wrong.root_disks=@('vda','vdb')
Expect-Rejection { Assert-GuestCompatibility $wrong $fixture.guests.server server } 'single whole'
$wrong=Copy-Fixture $observation;$wrong.network_interfaces=@('lo','ens99')
Expect-Rejection { Assert-GuestCompatibility $wrong $fixture.guests.server server } 'NIC.*not found'

# Alias and description are deliberately different; the route must use the alias.
function Find-NetRoute([string]$RemoteIPAddress) { return [pscustomobject]@{InterfaceAlias='Ethernet 3';NextHop='0.0.0.0';InterfaceIndex=3} }
function Get-NetAdapter([string]$Name) { return [pscustomobject]@{Name='Ethernet 3';InterfaceDescription='VirtualBox Host-Only Ethernet Adapter'} }
function Get-NetIPAddress([int]$InterfaceIndex,[string]$AddressFamily) { return [pscustomobject]@{IPAddress='192.168.56.1';PrefixLength=24} }
Assert-HostOnlyAdapter $fixture '192.168.56.102'
function Find-NetRoute([string]$RemoteIPAddress) { return [pscustomobject]@{InterfaceAlias='VirtualBox Host-Only Ethernet Adapter';NextHop='0.0.0.0';InterfaceIndex=3} }
Expect-Rejection { Assert-HostOnlyAdapter $fixture '192.168.56.102' } 'must use alias'

$previous=@{phase='formal';experiment_id='launch';commit='synthetic';status='completed';profile_sha256='shared_hash'}
Assert-SharedProfile $previous launch shared_hash
Expect-Rejection { Assert-SharedProfile $previous launch other_hash } 'profile differs'
Assert-SharedProfile $previous launch_new_version other_hash
$previous.phase='pilot';Assert-SharedProfile $previous launch other_rate_profile
Write-Host 'Synthetic per-VM transport, alias, runtime, single-VM and common-profile checks passed.'
