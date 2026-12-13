r"""Fit recurring control-cell gene programs on CUDA.

Run from the repository root on a CUDA-equipped machine::

    uv run python scripts/fit_control_programs.py \
        "$CONTROL_EXPRESSION_RUN" "$CONTROL_NUISANCE_RUN"

The two variables identify the resolved.yaml paths printed by
prepare_control_expression.py and prepare_control_nuisance.py.
"""

from argparse import ArgumentParser

import torch
from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec

from bami.data.control_programs import ControlProgramFitConfig, fit_ctrl_programs
from bami.loaders.file import load

parser = ArgumentParser(description="Fit control programs on CUDA")
parser.add_argument("control_expression_run")
parser.add_argument("control_nuisance_run")
parser.add_argument("--seed", type=int, default=9)
args = parser.parse_args()

# 2. Bind the prepared matrices and declare the fitted output.
fit = stage(
    fit_ctrl_programs,
    stage_id="fit_control_programs",
    config=ControlProgramFitConfig(),
    inputs={
        "control_expression": run_artifact(args.control_expression_run),
        "control_nuisance_variables": run_artifact(args.control_nuisance_run),
    },
    outputs={
        "control_programs": output(
            path="control_programs.npz", loader=load, data_role=DataRole.TRAIN
        )
    },
)

run_plan = plan(
    stage=fit,
    seed=args.seed,
    compute=CUDAComputeSpec(
        model=torch.cuda.get_device_name(0),
        count=1,
    ),
    reproducibility="reproducible",
)

result = execution.run(plan=run_plan)
print(result.path)
