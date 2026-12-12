"""Download the GEARS K562 reference archive.

The printed resolved.yaml path identifies the saved reference archive.

Run from the repository root::

    uv run python scripts/data/download_gears.py
"""

from viper import execution
from viper.authoring import plan
from viper.runtime import NumPyReproducibilitySpec

# 1. Use the URL and output filename from bami.data.gears.
from bami.data.gears import GEARS_K562_DOWNLOAD

# 2. Create and run the GEARS download plan.
# The plan records the thread count and NumPy randomness controls.
# VIPER records the downloaded ZIP and the code used for the run.
result = execution.run(
    plan(
        stage=GEARS_K562_DOWNLOAD,
        reproducibility=NumPyReproducibilitySpec(),
    )
)
# 3. Print the saved GEARS run path for select_response_genes.py.
print(result.path)
