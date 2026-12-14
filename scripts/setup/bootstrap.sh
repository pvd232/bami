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
    bucket=$(uv run --no-sync python -c 'import tomllib; print(tomllib.load(open("viper.toml", "rb"))["viper_cloud"]["bucket"])')
    project=jep-casanare-03
    if ! gcloud storage buckets describe "gs://$bucket" --project="$project" >/dev/null; then
        gcloud storage buckets create "gs://$bucket" --project="$project" \
            --default-storage-class=STANDARD --location=US \
            --uniform-bucket-level-access --public-access-prevention --soft-delete-duration=7d
    fi
    gcloud storage buckets describe "gs://$bucket" --project="$project"
fi
