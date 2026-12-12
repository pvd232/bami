r"""Select the control gene panel and print its saved run path.

atlas_run is the resolved.yaml path printed by download_atlas.py.
qc_run is the resolved.yaml path printed by select_cells.py.
The IEG list also supplies the genes used for the nuisance expression score.

Run from the repository root::

    uv run python scripts/data/select_control_genes.py \
        experiments/download_k562_01m96ajyst5qvxdq2cd8h1beks/runs/baseline/01M96AJYST5QVXDQ2CD8H1BEKS/resolved.yaml \
        experiments/select_cells_01m9kpr5sw01qsqt0zj9f52rvd/runs/baseline/01M9KPR5SW01QSQT0ZJ9F52RVD/resolved.yaml
"""

from argparse import ArgumentParser

from viper import execution
from viper.authoring import input, plan, run_artifact, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.runtime import NumPyReproducibilitySpec

from bami.data.gene_panels import ControlPanelConfig, select_control_genes
from bami.loaders.file import load

# 1. Read the atlas and QC run paths and both gene-list paths.
parser = ArgumentParser(description="Select the control-state gene panel")
parser.add_argument("atlas_run")
parser.add_argument("qc_run")
parser.add_argument("--exclusions", default="config/control_gene_exclusions.json")
parser.add_argument("--ieg-genes", default="config/immediate_early_genes.json")
args = parser.parse_args()

# 2. Give select_control_genes the atlas, QC record, and gene lists.
panel = stage(
    select_control_genes,
    stage_id="select_control_genes",
    config=ControlPanelConfig(),
    # run_artifact() identifies each file through the run that created it.
    inputs={
        "atlas": run_artifact(args.atlas_run),
        "cell_qc": run_artifact(args.qc_run),
        # Track the local exclusion JSON as an input to this run.
        "gene_exclusions": input(
            "gene_exclusions", path=args.exclusions, data_role=DataRole.TRAIN
        ),
        "immediate_early_genes": input(
            "immediate_early_genes", path=args.ieg_genes, data_role=DataRole.TRAIN
        ),
    },
    # load gives later stages a readable FileObject for control_panel.json.
    # DataRole.TRAIN marks the file as training data.
    outputs={
        "control_panel": output(
            path="control_panel.json", loader=load, data_role=DataRole.TRAIN
        ),
    },
)

# 3. Set the thread count and NumPy randomness controls for gene selection.
# execution.run() runs select_control_genes and saves the gene panel.
result = execution.run(
    plan=plan(stage=panel, reproducibility=NumPyReproducibilitySpec())
)
# 4. Print the saved panel run path for stages that represent control cells.
print(result.path)
