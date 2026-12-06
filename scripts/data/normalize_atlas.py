from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.normalize import NormalizeConfig, normalize_atlas
from bami.loaders.file import load

parser = ArgumentParser()
parser.add_argument("atlas_run", help="Completed atlas run's resolved.yaml")
parser.add_argument("qc_run", help="Completed cell QC run's resolved.yaml")
args = parser.parse_args()

normalization = stage(
    normalize_atlas,
    stage_id="normalize_atlas",
    config=NormalizeConfig(),
    inputs={
        "atlas": run_artifact(args.atlas_run),
        "cell_qc": run_artifact(args.qc_run),
    },
    outputs={
        "slim_atlas": output(
            path="slim_atlas.h5ad", loader=load, data_role=DataRole.TRAIN
        )
    },
)
result = execution.run(
    plan=plan(stage=normalization, reproducibility=NumPyReproducibilitySpec())
)
print(result.path)
