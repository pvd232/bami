set -euo pipefail

cd "$(dirname "$0")/.."

uv python install "$(cat .python-version)"
uv sync --locked

if [[ "${1:-}" == "--provision-storage" ]]; then
    gcloud storage buckets create gs://bami-viper \
    --default-storage-class=STANDARD \
    --location=US \
    --uniform-bucket-level-access \
    --public-access-prevention
fi

gcloud storage buckets describe gs://bami-viper