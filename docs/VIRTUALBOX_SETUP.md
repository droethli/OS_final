# One-laptop preparation

The owner authorized Ubuntu 26.04.1 LTS / CPython 3.14.4 on both guests on
2026-12-04. The current verified per-VM connections, observed 25 GiB / 1-vCPU
allocations, and remaining topology corrections are in [RUNBOOK](RUNBOOK.md).
Windows alias is `Ethernet 3`; its VirtualBox description is a distinct field.
The generic provisioning examples below do not override the current local config.

Use an actual Windows laptop with hardware virtualization available, sufficient
RAM for one 4 GiB guest plus Windows/k6, and SSD capacity for two dynamically
provisioned 40 GiB disks and raw traces. These are proposals; record real limits.
The development environment is not this laptop. Do not disable Hyper-V, VBS,
security protections or default services. Record the existing backend and hold it
fixed. Power management and thermal behavior are observations, not tuning targets.

Install Git, VirtualBox, CPython 3.12, PowerShell 7 and the Windows SSH client
through their official installers. These commands are for the owner to execute
during preparation; they are not run by experiment scripts:

```powershell
winget install --exact --id Git.Git
winget install --exact --id Oracle.VirtualBox
winget install --exact --id Python.Python.3.12 --scope user
winget install --exact --id Microsoft.PowerShell
Get-Command git, ssh, scp, py, pwsh
$env:PATH += ';C:\Program Files\Oracle\VirtualBox'
VBoxManage --version
Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory, HypervisorPresent
Get-CimInstance Win32_OperatingSystem | Select-Object Version, BuildNumber, FreePhysicalMemory
Get-Volume | Select-Object DriveLetter, FileSystem, Size, SizeRemaining
powercfg /getactivescheme
```

If SSH is missing, enable the official Windows **OpenSSH Client** optional feature
through Windows Settings; do not install an SSH server on the host for this project.
Record exact versions from the installed tools. No security/backend change is
necessary for this project; if performance is limited, report the limitation.

In VirtualBox Manager, create **Ubuntu-Desktop** and **Ubuntu-Server** manually:

1. Download normal Ubuntu Desktop 26.04.1 LTS and Ubuntu Server 26.04.1 LTS ISOs from
   [Ubuntu releases](https://releases.ubuntu.com/26.04/). Record point releases and
   verify each ISO against the official SHA256SUMS, e.g. `Get-FileHash .\ubuntu-*.iso`.
2. Both VMs: Linux/Ubuntu 64-bit, 2 vCPU, 4096 MiB, CPU execution cap 100%, same
   firmware/chipset/paravirtualization settings; 40 GiB dynamic VDI on the same
   SSD; same SATA controller/name/port; Desktop **VBoxSVGA**, Server **VMSVGA**,
   both **128 MiB VRAM, 3D disabled** (owner-authorized stability exception);
   same NIC types and Guest Additions policy. Use a standard unprivileged user
   named `experiment` on both if convenient. Never run the app as root.
3. Install normal default Desktop app selection and normal non-minimized Server.
   Use ext4 and record partitioning/default swap. For simple disk monitoring a
   conventional ext4 partition is easiest; if default LVM is used, identify the
   single parent virtual disk and monitor that alone. Do not equalize kernels or
   change services/swap. Record installer choices, ISO hashes and snapshot policy.
4. Adapter 1: NAT during install only; **no port forwarding**. Adapter 2: host-only
   on the same host-only adapter. No bridged NIC or extra interfaces. In VirtualBox
   Tools → Network, create/select a host-only /24, e.g. host `192.168.56.1`.
   Keep DHCP pool away from `.101`/`.102` or use verified reservations. Never
   attach this network to a public interface.

These are read-only inspection commands (replace VM names if needed):

```powershell
VBoxManage list hostonlyifs
VBoxManage list dhcpservers
VBoxManage showvminfo Ubuntu-Desktop --machinereadable
VBoxManage showvminfo Ubuntu-Server --machinereadable
Get-NetAdapter | Select-Object Name, InterfaceDescription, Status, ifIndex
Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceAlias, IPAddress, PrefixLength
```

Raw `showvminfo` contains local paths/UUIDs. Keep any preparation export private,
then transcribe the nonidentifying settings; the runner records a sanitized
subset. Review VirtualBox's VM log **locally** for active virtualization backend
(e.g. Hyper-V/NEM versus native VT-x/AMD-V); record an observation, not the full
log. Disk format/provisioning/size, common SSD, snapshots, ext4, backend, installer
choices and Guest Additions policy require manual confirmation in pilot review.
The graphics-controller difference has unknown performance impact and is a
potential confound; do not attempt to remove it by making the VMs unstable.
All other hardware equality checks remain required. Current names are
`UBUNTUDESKTOP` and `UBUNTUSERVER`; use those for the existing installations.

Inside each guest, during preparation with NAT connected:

```bash
sudo apt update
sudo apt full-upgrade
sudo apt install git python3 python3-venv openssh-server
sudo systemctl enable --now ssh
sudo reboot
```

Record the update window, then keep package versions stable through pilots/formal
runs. If either guest updates later, inventory and repilot before a new freeze.
Keep Desktop logged in with no browser or terminal workload during measurements.
Check `uname -r`, `python3 --version`, `swapon --show`, `ip -br address`.

Assign verified host-only addresses with no gateway/default route. Interface names
below are examples; confirm the adapter MAC locally against VirtualBox before
editing. Do not replace existing NAT/network configuration blindly.

Desktop example using NetworkManager (inspect existing profiles first):

```bash
nmcli device status
nmcli connection show
# Run once only if a host-only connection does not already exist:
sudo nmcli connection add type ethernet ifname enp0s8 con-name experiment-host-only \
  ipv4.method manual ipv4.addresses 192.168.56.101/24 ipv4.never-default yes
sudo nmcli connection up experiment-host-only
```

Server example: add only the host-only stanza in a new netplan file after inspecting
the existing configuration. Replace `enp0s8` and address with verified values:

```bash
ip -br link
sudo cat /etc/netplan/*.yaml
sudo tee /etc/netplan/60-experiment-host-only.yaml >/dev/null <<'YAML'
network:
  version: 2
  ethernets:
    enp0s8:
      dhcp4: false
      addresses: [192.168.56.102/24]
      optional: true
YAML
sudo chmod 600 /etc/netplan/60-experiment-host-only.yaml
sudo netplan try
ip -4 address show dev enp0s8
ip -4 route
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt -n -o SOURCE,FSTYPE /
```

Use VirtualBox console for these edits; accept `netplan try` only after confirming
connectivity. Document actual interface and whole virtual disk (often `sda`).
Both host-only links must have only their connected subnet route, no gateway.
Guest IPs must differ, be private RFC1918 IPv4 and match the two exact allowlisted
addresses in the local configuration. No subnet scanning is needed.

Set up SSH key access without placing keys in the repository. On each guest,
read the host-key fingerprint locally; on Windows verify it on first connection:

```bash
# Guest console
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

```powershell
# Host: generate a dedicated key if needed; normal user-owned SSH configuration.
ssh-keygen -t ed25519 -f "$env:USERPROFILE/.ssh/os_experiment"
Get-Content "$env:USERPROFILE/.ssh/os_experiment.pub" |
  ssh experiment@192.168.56.101 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'
Get-Content "$env:USERPROFILE/.ssh/os_experiment.pub" |
  ssh experiment@192.168.56.102 'umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys'
```

Use the key through `ssh-agent` or add `IdentityFile ~/.ssh/os_experiment` for these
two hosts in your **private** SSH config. Keep normal known-host checking; do not
use `StrictHostKeyChecking=no`. Confirm batch access before running the harness:

```powershell
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes experiment@192.168.56.101 'python3 --version'
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes experiment@192.168.56.102 'python3 --version'
```

After cloning/installing from RUNBOOK, synchronize guest clocks while NAT still
works, then disconnect adapter 1's cable in **both** VM Settings → Network →
Advanced → Cable Connected. Keep adapter 2 connected. Power off the unused VM.
Verify SSH and HTTP still work with NAT disconnected. Do not install packages,
pull Git or transfer artifacts during the timed event. Do not take snapshots
during measurements. Manual power operations are intentional; the runner does
not change VM settings or shut down another guest on your behalf.
