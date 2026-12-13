r"""Prepare aligned nuisance variables for control-cell regression.

Run from the repository root::

    uv run python scripts/data/prepare_control_nuisance.py \
        experiments/normalize_atlas_01m9m27pme50k92npch5g33r11/runs/baseline/01M9M27PME50K92NPCH5G33R11/resolved.yaml \
        experiments/prepare_control_expression_01m9n3wg0f85r8bg3dfm57x114/runs/baseline/01M9N3WG0F85R8BG3DFM57X114/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import input, plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.control_nuisance import prepare_control_nuisance
from bami.loaders.file import load

parser = ArgumentParser(description="Prepare control-cell nuisance vars")
parser.add_argument("slim_atlas_run")
parser.add_argument("control_expression_run")
args = parser.parse_args()

# 1. Bind the two saved artifacts and shared IEG list
nuisance = stage(
    prepare_control_nuisance,
    stage_id="prepare_control_nuisance",
    inputs={
        "slim_atlas": run_artifact(args.slim_atlas_run),
        "control_expression": run_artifact(args.control_expression_run),
        "immediate_early_genes": input(
            "immediate_early_genes",
            path="config/immediate_early_genes.json",
            data_role=DataRole.TRAIN,
        ),
    },
    outputs={
        "control_nuisance_variables": output(
            path="control_nuisance_variables.npz", loader=load, data_role=DataRole.TRAIN
        )
    },
)

# 2. Calc the vars under NumPy reproducibility ctrls
result = execution.run(
    plan=plan(stage=nuisance, reproducibility=NumPyReproducibilitySpec())
)
print(result.path)
