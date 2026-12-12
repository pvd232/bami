"""Download the raw K562 atlas and print the saved run path.

The printed resolved.yaml path is the atlas_run input for select_cells.py
and normalize_atlas.py.

Run from the repository root::

    uv run python scripts/data/download_atlas.py
"""

from viper import execution
from viper.authoring import plan
from viper.runtime import NumPyReproducibilitySpec

from bami.data.atlas import K562_DOWNLOAD

result = execution.run(
    plan(stage=K562_DOWNLOAD, reproducibility=NumPyReproducibilitySpec())
)
print(result.path)
