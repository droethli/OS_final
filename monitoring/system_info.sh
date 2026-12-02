#!/usr/bin/env bash
set -u
printf 'UTC: '; date -u --iso-8601=seconds
uname -srvmo
cat /etc/os-release
printf '\nCPU/memory/filesystem\n'
lscpu | sed -E '/NUMA node[0-9]+ CPU|Vulnerability/d'
free -k
findmnt -n -o FSTYPE,OPTIONS /
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
printf '\nSwap\n'
swapon --show --bytes
printf '\nKernel command line (review before sharing)\n'
sed -E 's/(UUID|PARTUUID)=[^ ]+/\1=REDACTED/g' /proc/cmdline
printf '\nKernel build config\n'
if [ -r "/boot/config-$(uname -r)" ]; then cat "/boot/config-$(uname -r)"; else printf 'unavailable\n'; fi
printf '\nPackages\n'
dpkg-query -W -f='${Package}\t${Version}\n'
printf '\nDefault target/running service units\n'
systemctl get-default
systemctl list-units --type=service --state=running --no-legend --plain --no-pager
printf '\nSession types/state (no user IDs)\n'
for session in $(loginctl list-sessions --no-legend 2>/dev/null | awk '{print $1}'); do
  loginctl show-session "$session" -p Type -p Class -p Active -p State
done
printf '\nTop processes by RSS (no command arguments/usernames)\n'
ps -eo comm,pcpu,rss,nlwp --sort=-rss | head -21
exit 0
