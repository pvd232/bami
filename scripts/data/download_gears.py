"""Download the GEARS K562 reference archive.

The printed resolved.yaml path identifies the saved reference archive.

Run from the repository root::

    uv run python scripts/data/download_gears.py
"""

from viper import execution
from viper.authoring import plan
from viper.runtime import NumPyReproducibilitySpec

from bami.data.gears import GEARS_K562_DOWNLOAD

result = execution.run(
    plan(
        stage=GEARS_K562_DOWNLOAD,
        reproducibility=NumPyReproducibilitySpec(),
    )
)
print(result.path)
