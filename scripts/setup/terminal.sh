#!/usr/bin/env bash
# Called by scripts/setup/start_cpu.sh on the Taiwan VM after checkout.
# Use the same pinned Desktop Commander, job runner and systemd service as dev.
set -euo pipefail
umask 077

config=/etc/cloud-dev/bami
state=/var/lib/cloud-dev/bami
bin=/opt/cloud-dev/bami/bin

# 1. Fetch only the reviewed installer and dependency locks via the Mac agent.
if [[ $1 == install ]]; then
    revision=2b6e64098c68ced56f14398d910abf107446bdf0
    work=$(mktemp -d)
    trap 'rm -rf -- "$work"' EXIT
    git init -q "$work"
    git -C "$work" remote add origin git@github.com:pvd232/JEP.git
    git -C "$work" sparse-checkout set --no-cone '/infrastructure/cloud-dev/'
    git -C "$work" fetch -q --filter=blob:none --no-tags --depth=1 origin "$revision"
    git -C "$work" checkout -q --detach "$revision"
    cd "$work/infrastructure/cloud-dev"

    # 2. Target this disposable host. GCE already supplies its workload identity.
    cat > host.json <<JSON
{
  "schema_version": 1, "profile": "bami", "connection_name": "BAMI CPU",
  "project_instructions": "Use $HOME/bami and agent-github git for agent commits. This VM and disk expire after four hours.",
  "target": {
    "vm_name": "$(hostname -s)", "linux_user": "$(id -un)", "ssh_via_iap": true,
    "gcp_project": "jep-casanare-03", "zone": "asia-east1-b", "gcp_account": "pvd2112@columbia.edu"
  },
  "paths": {
    "workspace_root": "$HOME/bami", "project_root": "$HOME/.local/share/bami",
    "install_root": "/opt/cloud-dev/bami", "state_root": "$state", "config_root": "$config"
  },
  "transport": {"selected": null, "tunnel_id": null}
}
JSON
    python3 implementation/install.py --profile host.json
    CLOUD_DEV_CONFIG="$config/profile.json" python3 "$bin/probe_mcp.py"
    exit 0
fi

# 3. On first use, wait on the VM until the user saves the first secret version.
[[ ( $1 == activate || $1 == wait ) && -z ${SSH_AUTH_SOCK:-} ]] || exit 2
export PATH="/usr/local/bin:/usr/bin:/bin:/snap/bin"
secret=bami-cpu-tunnel
project=jep-casanare-03
latest_state() {
    gcloud secrets versions list "$secret" --project="$project" --limit=1 --format='value(state)'
}
version=$(latest_state)
if [[ -z $version && $1 == activate ]]; then
    install -m 700 "$0" "$bin/wait-for-bami"
    sudo -n systemd-run --quiet --collect --unit=bami-terminal-setup --uid="$(id -un)" \
        --setenv="HOME=$HOME" -p RuntimeMaxSec=4h /bin/bash "$bin/wait-for-bami" wait
    echo 'Waiting on the VM for the first version of bami-cpu-tunnel in Secret Manager.'
    exit 0
fi
while [[ -z $version ]]; do
    sleep 60
    version=$(latest_state)
done
[[ $version == enabled || $version == ENABLED ]] || { echo 'Latest tunnel secret is disabled.' >&2; exit 1; }

# 4. Use the agent's commit identity in the terminal and keep SSH sessions separate.
"$HOME/.local/bin/agent-github" python3 - "$config/profile.json" <<'PROFILE'
import json
import os
import sys
from pathlib import Path

path = Path(sys.argv[1])
profile = json.loads(path.read_text())
env = profile["resolved"].setdefault("project_environment", {})
for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
    env[name] = os.environ[name]
env["PATH"] = f"{Path.home()}/.local/bin:/usr/local/bin:/usr/bin:/bin:/snap/bin"
path.write_text(json.dumps(profile, indent=2) + "\n")
PROFILE

# 5. Read the two-line secret locally. Keep its value out of logs and arguments.
set +x
tmp=$(mktemp "$config/key.XXXXXXXX")
trap 'rm -f "$tmp"' EXIT
gcloud secrets versions access latest --secret="$secret" --project="$project" > "$tmp"
mapfile -t fields < "$tmp"
[[ ${#fields[@]} == 2 && ${fields[0]} =~ ^tunnel_[A-Za-z0-9_-]+$ && -n ${fields[1]} ]] ||
    { echo 'Expected a tunnel ID followed by a runtime key on the second line.' >&2; exit 1; }
printf '%s' "${fields[1]}" > "$tmp"
mv -f "$tmp" "$config/runtime.key"
python3 "$bin/activate.py" --config "$config/profile.json" --tunnel-id "${fields[0]}"
unset fields

# 6. Wait for the outbound tunnel before reporting readiness.
for _ in {1..30}; do
    if [[ -s $state/tunnel/health-url ]] &&
        curl -fsS --max-time 2 "$(cat "$state/tunnel/health-url")/readyz" >/dev/null 2>&1; then
        echo 'BAMI CPU tunnel ready. Select it in ChatGPT.'
        exit 0
    fi
    sleep 1
done
echo 'Check the BAMI tunnel registration and cloud-dev-bami-tunnel.service on the VM.' >&2
exit 1
