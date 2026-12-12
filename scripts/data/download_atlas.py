"""Download the raw K562 atlas and print the saved run path.

The printed resolved.yaml path is the atlas_run input for select_cells.py
and normalize_atlas.py.

Run from the repository root::

    uv run python scripts/data/download_atlas.py
"""

from viper import execution
from viper.authoring import plan
from viper.runtime import NumPyReproducibilitySpec

# 1. Use the URL and output filename from bami.data.atlas.
from bami.data.atlas import K562_DOWNLOAD

# 2. Create and run the atlas download plan.
# The plan records the thread count and NumPy randomness controls.
# VIPER records the downloaded file and the code used for the run.
result = execution.run(
    plan(stage=K562_DOWNLOAD, reproducibility=NumPyReproducibilitySpec())
)
# 3. Print the saved atlas run path for the scripts that use the atlas.
print(result.path)
