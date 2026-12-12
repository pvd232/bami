r"""Select cells from a saved atlas run and print the QC run path.

atlas_run is the resolved.yaml path printed by download_atlas.py.
This script prints the qc_run path for normalize_atlas.py.

Run from the repository root::

    uv run python scripts/data/select_cells.py \
        experiments/download_k562_01m96ajyst5qvxdq2cd8h1beks/runs/baseline/01M96AJYST5QVXDQ2CD8H1BEKS/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.qc import CellQcConfig, select_cells
from bami.loaders.file import load

# 1. Read the raw-atlas run path from the command line.
parser = ArgumentParser()
parser.add_argument("atlas_run", help="Completed atlas run's resolved.yaml")
# The saved run identifies the raw atlas file for VIPER.
atlas = run_artifact(parser.parse_args().atlas_run)

# 2. Give VIPER the QC function, its atlas input, and cell_qc.json output.
qc = stage(
    select_cells,
    stage_id="select_cells",
    config=CellQcConfig(),
    inputs={"atlas": atlas},
    # load gives later stages a readable FileObject for cell_qc.json.
    # DataRole.TRAIN marks the file as training data.
    outputs={
        "cell_qc": output(path="cell_qc.json", loader=load, data_role=DataRole.TRAIN)
    },
)

# 3. Set the thread count and NumPy randomness controls for the QC run.
# execution.run() runs select_cells and saves the QC result.
result = execution.run(plan=plan(stage=qc, reproducibility=NumPyReproducibilitySpec()))
# 4. Print the QC run path for normalization and control-gene selection.
print(result.path)
