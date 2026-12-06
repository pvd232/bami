from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.qc import CellQcConfig, select_cells
from bami.loaders.path import load

atlas = run_artifact(
    "experiments/download_k562_01m91q57c4m8xc17t9c4c7ztwr/"
    "runs/baseline/01M91Q57C4M8XC17T9C4C7ZTWR/resolved.yaml"
)

qc = stage(
    select_cells,
    stage_id="select_cells",
    config=CellQcConfig(),
    inputs={"atlas": atlas},
    outputs={
        "cell_qc": output(
            path="cell_qc.json",
            loader=load,
            data_role=DataRole.TRAIN
        )
    }
)

result = execution.run(
    plan=plan(
        stage=qc,
        reproducibility=NumPyReproducibilitySpec()
    )
)