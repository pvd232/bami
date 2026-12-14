#!/usr/bin/env bash
# Called on the VM by start_cpu.sh with the VM's Unix expiration time.
# Emit only the public key. The Mac registers it with pvd232/bami.
set -euo pipefail
umask 077
deadline=${1:?supply the VM expiration timestamp}
[[ $deadline =~ ^[0-9]{10}$ ]]
ttl=$((deadline - $(date +%s)))
(( ttl > 5 && ttl <= 14400 )) || { echo 'Invalid BAMI key lifetime.' >&2; exit 1; }

# 1. Keep the signing agent alive across logout, bounded by the VM deadline.
dir=/run/bami-git
export SSH_AUTH_SOCK="$dir/socket"
sudo -n systemd-run --quiet --collect --unit=bami-git --uid="$(id -un)" \
    -p RuntimeDirectory=bami-git -p RuntimeDirectoryMode=0700 \
    -p RuntimeMaxSec="${ttl}s" -p LimitCORE=0 /usr/bin/ssh-agent -D -a "$SSH_AUTH_SOCK"
for _ in {1..50}; do
    [[ -S $SSH_AUTH_SOCK ]] && break
    sleep 0.1
done
[[ -S $SSH_AUTH_SOCK && $(findmnt -n -o FSTYPE -T "$dir") == tmpfs ]]

# 2. Generate on tmpfs and erase the private file as soon as the agent holds it.
trap 'rm -f "$dir/key"' EXIT
ssh-keygen -q -t ed25519 -N '' -C "$(hostname -s)" -f "$dir/key"
remaining=$((deadline - $(date +%s)))
(( remaining > 0 ))
ssh-add -q -t "$remaining" "$dir/key"
rm "$dir/key"
ssh-add -T "$dir/key.pub"
cat "$dir/key.pub"
