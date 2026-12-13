#!/usr/bin/env bash
# Start a private, disposable BAMI development VM from the repository root.
#   bash scripts/setup/start_cpu.sh
# Load your GitHub key in ssh-agent first. The VM and disk expire after four
# hours, even while connected. Push work to Git and verify VIPER uploads early.
set -euo pipefail

# 1. Check the Mac's GitHub access before allocating a development machine.
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
repo=git@github.com:pvd232/bami.git
branch=manual/normalize-atlas
if ! ssh-add -l >/dev/null 2>&1; then
    echo "Load your GitHub key in ssh-agent first." >&2
    exit 1
fi
# Carry only the public host key already trusted by this Mac to the new VM.
host_key=$(ssh-keygen -F github.com -f "$HOME/.ssh/known_hosts" |
    awk '$2 == "ssh-ed25519" {print $3; exit}') || host_key=
[[ "$host_key" =~ ^[A-Za-z0-9+/=]+$ ]] || {
    echo "Verify GitHub's Ed25519 host key on the Mac first." >&2
    exit 1
}
GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes' \
    git ls-remote --exit-code "$repo" "refs/heads/$branch"

# 2. Use the existing Taiwan network, attached workload identity and IAP.
vm="bami-cpu-$(date +%s)-$$"
route=(--project=jep-casanare-03 --zone=asia-east1-b --account=pvd2112@columbia.edu)
echo "Creating $vm. Automatic deletion in four hours includes the boot disk."
gcloud compute instances create "$vm" "${route[@]}" \
    --machine-type=e2-standard-2 --no-address --labels=workload=bami-dev \
    --image-project=ubuntu-os-cloud --image-family=ubuntu-2404-lts-amd64 \
    --boot-disk-size=50GB --boot-disk-auto-delete \
    --service-account=495543090294-compute@developer.gserviceaccount.com \
    --scopes=cloud-platform --max-run-duration=4h --instance-termination-action=DELETE

# 3. Install the checkout and its locked development dependencies on the VM.
printf 'Reconnect with gcloud compute ssh %s %s --tunnel-through-iap -- -A\n' "$vm" "${route[*]}"
printf 'Retire with gcloud compute instances delete %s %s --delete-disks=all\n' "$vm" "${route[*]}"
bootstrap=$(cat <<'REMOTE'
set -euo pipefail
sudo apt-get -o DPkg::Lock::Timeout=120 update -qq
sudo apt-get -o DPkg::Lock::Timeout=120 install -y git curl aria2
mkdir -p -m 700 ~/.ssh
printf 'github.com ssh-ed25519 %s\n' "$host_key" >> ~/.ssh/known_hosts
git clone --branch "$branch" -- "$repo" bami
cd bami
bash scripts/setup/bootstrap.sh
export PATH="$HOME/.local/bin:$PATH"
git rev-parse HEAD
exec bash -i
REMOTE
)
exec gcloud compute ssh "$vm" "${route[@]}" --tunnel-through-iap \
    --command="host_key=$host_key; branch=$branch; repo=$repo; $bootstrap" -- -A -t
