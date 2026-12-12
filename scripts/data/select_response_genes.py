r"""Build the GEARS response gene panel and print its saved run path.

atlas_run is the saved run path printed by scripts/data/download_atlas.py.
gears_run is the saved run path printed by scripts/data/download_gears.py.

Run from the repository root::

    uv run python scripts/data/select_response_genes.py \
        experiments/download_k562_01m96ajyst5qvxdq2cd8h1beks/runs/baseline/01M96AJYST5QVXDQ2CD8H1BEKS/resolved.yaml \
        experiments/download_gears_k562_01m9my4r49yc0ecjpa7sjfm9xc/runs/baseline/01M9MY4R49YC0ECJPA7SJFM9XC/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.gene_panels import ResponsePanelConfig, select_response_genes
from bami.loaders.file import load

# 1. Read the raw-atlas and GEARS download run paths.
parser = ArgumentParser(description="Build the GEARS response gene panel")
parser.add_argument("atlas_run")
parser.add_argument("gears_run")
args = parser.parse_args()

# 2. Give select_response_genes the atlas and GEARS archive.
panel = stage(
    select_response_genes,
    stage_id="select_response_genes",
    config=ResponsePanelConfig(),
    # run_artifact() identifies each file through the run that created it.
    inputs={
        "atlas": run_artifact(args.atlas_run),
        "gears_archive": run_artifact(args.gears_run),
    },
    # load gives later stages a readable FileObject for response_panel.json.
    # DataRole.TRAIN marks the file as training data.
    outputs={
        "response_panel": output(
            path="response_panel.json", loader=load, data_role=DataRole.TRAIN
        )
    },
)

# 3. Set the thread count and NumPy randomness controls for the response run.
run_plan = plan(stage=panel, reproducibility=NumPyReproducibilitySpec())

# 4. Run select_response_genes and print its saved run path.
result = execution.run(plan=run_plan)
print(result.path)
