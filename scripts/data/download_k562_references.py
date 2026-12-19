"""Download and catalogue the original K562 reference workbooks.

Run from the repository root::

    uv run python scripts/data/download_k562_references.py
"""

from viper import execution
from viper.authoring import plan

from bami.data.k562_references import K562_REFERENCE_DOWNLOAD


# 1. Construct a standalone execution plan.
# VIPER requires a primary result selection for a multi-output
# stage. Both workbook outputs remain part of the execution.

download_plan = plan(
    stage=K562_REFERENCE_DOWNLOAD,
    output="dixit_states",
    framework="numpy",
)


# 2. Execute the HTTP requests, verify the downloaded bytes,
# and publish the resulting artifacts through VIPER.

result = execution.run(download_plan)


# 3. Report the saved run path for the subsequent build stage.

print(result.path)