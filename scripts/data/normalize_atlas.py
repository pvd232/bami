r"""Normalize the cells selected by QC and print the saved run path.

atlas_run is the resolved.yaml path printed by download_atlas.py.
qc_run is the resolved.yaml path printed by select_cells.py.

Find saved inputs in the catalog::

    uv run viper search-artifacts --artifact atlas --artifact cell_qc

The table identifies each producer run. Use the saved run paths printed by the
download and QC scripts as the two arguments below.

Run from the repository root::

    uv run python scripts/data/normalize_atlas.py \
        experiments/download_k562_01m96ajyst5qvxdq2cd8h1beks/runs/baseline/01M96AJYST5QVXDQ2CD8H1BEKS/resolved.yaml \
        experiments/select_cells_01m9kpr5sw01qsqt0zj9f52rvd/runs/baseline/01M9KPR5SW01QSQT0ZJ9F52RVD/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.normalize import NormalizeConfig, normalize_atlas
from bami.loaders.file import load

# 1. Read the raw-atlas and QC run paths from the command line.
parser = ArgumentParser()
parser.add_argument("atlas_run")
parser.add_argument("qc_run")
args = parser.parse_args()

# 2. Give normalize_atlas the saved atlas file and QC record.
normalization = stage(
    normalize_atlas,
    stage_id="normalize_atlas",
    config=NormalizeConfig(),
    # run_artifact() identifies each file through the run that created it.
    inputs={
        "atlas": run_artifact(args.atlas_run),
        "cell_qc": run_artifact(args.qc_run),
    },
    # load gives later stages a readable FileObject for slim_atlas.h5ad.
    # DataRole.TRAIN marks the file as training data.
    outputs={
        "slim_atlas": output(
            path="slim_atlas.h5ad", loader=load, data_role=DataRole.TRAIN
        )
    },
)

# 3. Set the thread count and NumPy randomness controls for normalization.
# execution.run() runs normalize_atlas and saves the normalized atlas.
result = execution.run(
    plan=plan(
        stage=normalization,
        reproducibility=NumPyReproducibilitySpec(),
    )
)
# 4. Print the saved run path for stages that read normalized expression.
print(result.path)
