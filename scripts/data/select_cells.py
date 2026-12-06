from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.qc import CellQcConfig, select_cells
from bami.loaders.file import load

parser = ArgumentParser()
parser.add_argument("atlas_run", help="Completed atlas run's resolved.yaml")
atlas = run_artifact(parser.parse_args().atlas_run)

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
print(result.path)
