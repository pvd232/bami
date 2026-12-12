# Install the project Python environment and aria2.
#
# Run from the repository root:
#   bash scripts/setup/bootstrap.sh

set -euo pipefail

cd "$(dirname "$0")/../.."

if ! command -v uv > /dev/null 2>&1 || [[ "${1:-}" == "--uv" ]]; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source "$HOME/.local/bin/env"
fi

if ! command -v aria2c > /dev/null 2>&1; then
    sudo apt-get -o DPkg::Lock::Timeout=60 install -y aria2
fi

uv python install
uv sync --locked

if [[ "${1:-}" == "--provision-storage" ]]; then
    gcloud storage buckets create gs://bami-viper \
    --default-storage-class=STANDARD \
    --location=US \
    --uniform-bucket-level-access \
    --public-access-prevention
    gcloud storage buckets describe gs://bami-viper
fi

