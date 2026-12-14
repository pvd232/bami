#!/usr/bin/env bash
# From the Mac, run: bash scripts/setup/start_cpu.sh
# On the VM, use git for pvd232 or agent-github git for pvd2112.
# Optional one-time setup: bash scripts/setup/start_cpu.sh --configure-terminal
# Use a dedicated BAMI tunnel ID and a runtime key with Tunnels Read + Use.
# The VM and its boot disk expire in four hours, even while connected.
set -euo pipefail
umask 077

# 1. Keep the optional terminal credentials on the Mac, outside Git.
terminal="$HOME/.config/bami/terminal"
if [[ ${1:-} == --configure-terminal ]]; then
    set +x
    read -rp 'Dedicated BAMI tunnel ID: ' tunnel
    [[ $tunnel =~ ^tunnel_[A-Za-z0-9_-]+$ ]] || { echo 'Invalid tunnel ID.' >&2; exit 1; }
    read -rsp 'Restricted tunnel runtime key: ' key
    echo
    [[ -n $key ]] || { echo 'Missing runtime key.' >&2; exit 1; }
    mkdir -p "${terminal%/*}"
    tmp=$(mktemp "$terminal.XXXXXXXX")
    printf '%s\n%s' "$tunnel" "$key" > "$tmp"
    mv -f "$tmp" "$terminal"
    echo "Terminal configured for future launches. Use one BAMI VM at a time."
    exit 0
fi
[[ $# == 0 ]] || { echo 'Usage: start_cpu.sh [--configure-terminal]' >&2; exit 2; }

# 2. Verify both GitHub identities on the Mac before allocating a VM.
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
repo=git@github.com:pvd232/bami.git
branch=manual/normalize-atlas
author=$(git config --get user.name || true)
email=$(git config --get user.email || true)
if [[ -z $author || -z $email || $author$email == *$'\n'* ]]; then
    echo 'Set Git user.name and user.email on the Mac first.' >&2
    exit 1
fi
check_account() {
    local login=$1 key=$2 greeting
    ssh-add -T "$key.pub" 2>/dev/null || ssh-add -t 4h "$key"
    local ssh_args=(-o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -i "$key.pub")
    # GitHub identifies the account in its greeting and exits with status 1.
    greeting=$(ssh "${ssh_args[@]}" -T git@github.com 2>&1 || true)
    [[ $greeting == *"Hi $login!"* ]] || { echo "Check the GitHub key for $login." >&2; exit 1; }
    printf -v GIT_SSH_COMMAND '%q ' ssh "${ssh_args[@]}"
    export GIT_SSH_COMMAND
    git ls-remote --exit-code "$repo" "refs/heads/$branch" >/dev/null
}
check_account pvd2112 "$HOME/.ssh/id_ed25519_agent"
check_account pvd232 "$HOME/.ssh/id_ed25519"
host_key=$(ssh-keygen -F github.com -f "$HOME/.ssh/known_hosts" |
    awk '$2 == "ssh-ed25519" && !seen++ {print $3}') || host_key=
[[ "$host_key" =~ ^[A-Za-z0-9+/=]+$ ]] || {
    echo "Verify GitHub's Ed25519 host key on the Mac first." >&2
    exit 1
}
if [[ -f $terminal ]]; then
    [[ ! -L $terminal && -O $terminal && $(stat -f %Lp "$terminal") == 600 ]] ||
        { echo "Expected a private, user-owned $terminal (mode 600)." >&2; exit 1; }
    git ls-remote --exit-code git@github.com:pvd232/JEP.git HEAD >/dev/null
else
    echo 'SSH only. Run with --configure-terminal once to enable direct ChatGPT access.'
fi

# 3. Use the existing Taiwan network, attached workload identity and IAP.
vm="bami-cpu-$(date +%s)-$$"
route=(--project=jep-casanare-03 --zone=asia-east1-b --account=pvd2112@columbia.edu)
echo "Creating $vm. Automatic deletion in four hours includes the boot disk."
gcloud compute instances create "$vm" "${route[@]}" \
    --machine-type=e2-standard-2 --no-address --labels=workload=bami-dev \
    --image-project=ubuntu-os-cloud --image-family=ubuntu-2404-lts-amd64 \
    --boot-disk-size=50GB --boot-disk-auto-delete \
    --service-account=495543090294-compute@developer.gserviceaccount.com \
    --scopes=cloud-platform --max-run-duration=4h --instance-termination-action=DELETE
connect=(gcloud compute ssh "$vm" "${route[@]}" --tunnel-through-iap)
printf 'Reconnect with %s -- -A\n' "${connect[*]}"
printf 'Retire with gcloud compute instances delete %s %s --delete-disks=all\n' "$vm" "${route[*]}"

# 4. Send only public keys and Git settings. The Mac agent signs each request.
bootstrap=$(cat <<'REMOTE'
set -euo pipefail
umask 077
IFS= read -r author
IFS= read -r email
IFS= read -r host_key
IFS= read -r personal_key
IFS= read -r agent_key
sudo apt-get -o DPkg::Lock::Timeout=120 update -qq
sudo apt-get -o DPkg::Lock::Timeout=120 install -y git gh curl aria2
git config --global user.name "$author"
git config --global user.email "$email"
mkdir -p ~/.ssh ~/.local/bin
printf '%s\n' "$personal_key" > ~/.ssh/bami-personal.pub
printf '%s\n' "$agent_key" > ~/.ssh/bami-agent.pub
printf 'github.com ssh-ed25519 %s\n' "$host_key" >> ~/.ssh/known_hosts
cat >> ~/.ssh/config <<'GITHUB'
Host github.com
    IdentityFile ~/.ssh/bami-personal.pub
    IdentitiesOnly yes
    BatchMode yes
    StrictHostKeyChecking yes
GITHUB

# Match the agent-github command on dev, using the forwarded agent for signing.
cat > ~/.local/bin/agent-github <<'AGENT'
#!/bin/sh
set -eu
export GH_CONFIG_DIR="$HOME/.config/gh-agent"
unset GH_TOKEN GITHUB_TOKEN GH_ENTERPRISE_TOKEN GITHUB_ENTERPRISE_TOKEN
export GIT_SSH_COMMAND="ssh -F /dev/null -i \"$HOME/.ssh/bami-agent.pub\" -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes"
export GIT_AUTHOR_NAME=pvd2112
export GIT_AUTHOR_EMAIL=366326214+pvd2112@users.noreply.github.com
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME"
export GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
exec "$@"
AGENT
chmod 700 ~/.local/bin/agent-github
git clone --branch "$branch" -- "$repo" bami
cd bami
bash scripts/setup/bootstrap.sh
git rev-parse HEAD
REMOTE
)
{
    printf '%s\n' "$author" "$email" "$host_key"
    awk '{print $1, $2}' "$HOME/.ssh/id_ed25519.pub" "$HOME/.ssh/id_ed25519_agent.pub"
} |
    "${connect[@]}" --command="branch=$branch; repo=$repo; $bootstrap" -- -A -T

# 5. Install the pinned terminal before sending its key over a separate IAP session.
if [[ -f $terminal ]]; then
    "${connect[@]}" --command='bash bami/scripts/setup/terminal.sh install' -- -A -T
    "${connect[@]}" --command='bash bami/scripts/setup/terminal.sh activate' -- -a -T < "$terminal"
fi

# 6. Give the developer an interactive shell with the Mac's agent forwarded.
exec "${connect[@]}" --command="cd bami && export PATH=\"\$HOME/.local/bin:\$PATH\" && exec bash -i" -- -A -t
