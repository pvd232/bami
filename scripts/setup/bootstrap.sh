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

# 5. Create gs://bami-viper when --provision-storage is supplied.
if [[ "${1:-}" == "--provision-storage" ]]; then
    gcloud storage buckets create gs://bami-viper \
    --default-storage-class=STANDARD \
    --location=US \
    --uniform-bucket-level-access \
    --public-access-prevention
    gcloud storage buckets describe gs://bami-viper
fi

