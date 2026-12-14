# Install the project Python environment and aria2.
#
# Run from the repository root:
#   bash scripts/setup/bootstrap.sh

set -euo pipefail

# 1. Run the setup commands from the repository root.
cd "$(dirname "$0")/../.."

# 2. Install uv when command -v uv fails, or when --uv is supplied.
if ! command -v uv > /dev/null 2>&1 || [[ "${1:-}" == "--uv" ]]; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

# 3. Install aria2 when command -v aria2c fails.
if ! command -v aria2c > /dev/null 2>&1; then
    sudo apt-get -o DPkg::Lock::Timeout=120 update -qq
    sudo apt-get -o DPkg::Lock::Timeout=120 install -y aria2
fi

# 4. Install the selected Python and the dependencies recorded in uv.lock.
uv python install
uv sync --locked

# 5. Provision the configured BAMI bucket when --provision-storage is supplied.
if [[ "${1:-}" == "--provision-storage" ]]; then
    bucket=$(uv run --no-sync python -c 'import tomllib; print(tomllib.load(open("viper.toml", "rb"))["viper_cloud"]["bucket"])')
    project=jep-casanare-03
    if ! gcloud storage buckets describe "gs://$bucket" --project="$project" >/dev/null; then
        gcloud storage buckets create "gs://$bucket" --project="$project" \
            --default-storage-class=STANDARD --location=US \
            --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=7d
    fi
    gcloud storage buckets describe "gs://$bucket" --project="$project"
fi
