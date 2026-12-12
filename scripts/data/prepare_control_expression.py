r"""Extract normalized expression for control cells and the selected genes.

Save a smaller matrix so later fits can reuse the same control data. Each row
is a control cell retained by QC, and each column is a selected gene. The NPZ
also stores cell_ids for rows and gene_ids for columns.

slim_atlas_run comes from scripts/data/normalize_atlas.py and supplies values.
control_panel_run comes from scripts/data/select_control_genes.py and supplies
the selected genes' atlas column numbers and order.

Run from the repository root::

    uv run python scripts/data/prepare_control_expression.py \
        experiments/normalize_atlas_01m9m27pme50k92npch5g33r11/runs/baseline/01M9M27PME50K92NPCH5G33R11/resolved.yaml \
        experiments/select_control_genes_01m9mvwbavxxa69ja8rm8aqm8p/runs/baseline/01M9MVWBAVXXA69JA8RM8AQM8P/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.control_programs import (
    ControlExpressionConfig,
    prepare_control_expression,
)
from bami.loaders.file import load

# 1. Read the two saved run paths: normalized expression and selected genes.
parser = ArgumentParser(description="Prepare normalized control expression")
parser.add_argument("slim_atlas_run")
parser.add_argument("control_panel_run")
args = parser.parse_args()

# 2. Tell VIPER to extract control rows and selected gene columns from the atlas.
control_expression = stage(
    prepare_control_expression,
    stage_id="prepare_control_expression",
    config=ControlExpressionConfig(),
    # run_artifact() reuses the files produced by the two completed runs.
    inputs={
        "slim_atlas": run_artifact(args.slim_atlas_run),
        "control_panel": run_artifact(args.control_panel_run),
    },
    # The NPZ stores expression, cell_ids, and gene_ids as separate arrays.
    # load returns the saved file for later stages to read.
    outputs={
        "control_expression": output(
            path="control_expression.npz", loader=load, data_role=DataRole.TRAIN
        )
    },
)

# 3. Record the thread count and NumPy randomness controls for this run.
run_plan = plan(stage=control_expression, reproducibility=NumPyReproducibilitySpec())

# 4. Extract and save the matrix, then print the run path for later fits.
result = execution.run(plan=run_plan)
print(result.path)
