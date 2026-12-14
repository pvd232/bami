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
  "project_instructions": "Use $HOME/bami. This VM and disk expire after four hours.",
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

# 3. Receive the dedicated runtime key only on the non-forwarded connection.
[[ $1 == activate ]] || exit 2
IFS= read -r tunnel
[[ $tunnel =~ ^tunnel_[A-Za-z0-9_-]+$ ]]
cat > "$config/runtime.key"
[[ -s $config/runtime.key ]]
python3 "$bin/activate.py" --config "$config/profile.json" --tunnel-id "$tunnel"

# 4. Wait for the outbound tunnel before reporting readiness.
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
