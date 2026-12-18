"""Declare the BAMI data preparation and modeling pipeline."""

from viper import metrics
from viper.authoring import (
    StageDraft,
    StageInputDraft,
    experiment,
    input,
    replicate,
    stage,
    variant,
)
from viper.outputs import output
from viper.roles import DataRole

from bami.data.atlas import K562_DOWNLOAD
from bami.data.control_nuisance import prepare_control_nuisance
from bami.data.control_programs import (
    fit_ctrl_programs,
    prepare_control_expression,
)
from bami.data.gears import GEARS_K562_DOWNLOAD
from bami.data.gene_panels import (
    select_control_genes,
    select_response_genes,
)
from bami.data.normalize import NormalizeLog1p, normalize_atlas
from bami.data.qc import select_cells
from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.control_programs import (
    ControlProgramDiagnosticConfig,
    inspect_control_programs,
)

# Shared inputs
atlas = K562_DOWNLOAD.outputs["atlas"]
gears = GEARS_K562_DOWNLOAD.outputs["gears_archive"]

immediate_early_genes = input(
    "immediate_early_genes",
    path="config/immediate_early_genes.json",
    data_role=DataRole.TRAIN,
)

gene_exclusions = input(
    "gene_exclusions",
    path="config/control_gene_exclusions.json",
    data_role=DataRole.TRAIN,
)


# Cell selection
qc = stage(
    select_cells,
    stage_id="select_cells",
    metrics=(metrics.measure(cell_retention),),
    inputs=(atlas,),
    outputs={
        "cell_qc": output(
            relative_path="cell_qc.json",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Expression normalization
normalization = stage(
    normalize_atlas,
    stage_id="normalize_atlas",
    metrics=(metrics.measure(NormalizeLog1p),),
    inputs=(atlas, qc.outputs["cell_qc"]),
    outputs={
        "slim_atlas": output(
            relative_path="slim_atlas.h5ad",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Control gene panel
control_panel = stage(
    select_control_genes,
    stage_id="select_control_genes",
    inputs=(
        atlas,
        qc.outputs["cell_qc"],
        gene_exclusions,
        immediate_early_genes,
    ),
    outputs={
        "control_panel": output(
            relative_path="control_panel.json",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Response gene panel
response_panel = stage(
    select_response_genes,
    stage_id="select_response_genes",
    inputs=(atlas, gears),
    outputs={
        "response_panel": output(
            relative_path="response_panel.json",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Control expression matrix
expression = stage(
    prepare_control_expression,
    stage_id="prepare_control_expression",
    inputs=(
        normalization.outputs["slim_atlas"],
        control_panel.outputs["control_panel"],
    ),
    outputs={
        "control_expression": output(
            relative_path="control_expression.npz",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Nuisance measurements
nuisance = stage(
    prepare_control_nuisance,
    stage_id="prepare_control_nuisance",
    inputs=(
        normalization.outputs["slim_atlas"],
        expression.outputs["control_expression"],
        immediate_early_genes,
    ),
    outputs={
        "control_nuisance_variables": output(
            relative_path="control_nuisance_variables.npz",
            data_role=DataRole.TRAIN,
        ),
    },
)


# Consensus NMF
control_programs = stage(
    fit_ctrl_programs,
    stage_id="fit_control_programs",
    inputs=(
        expression.outputs["control_expression"],
        nuisance.outputs["control_nuisance_variables"],
    ),
    outputs={
        "control_programs": output(
            relative_path="control_programs.npz",
            data_role=DataRole.TRAIN,
        ),
    },
)


def program_diagnostic_stage(
    fit: StageInputDraft,
    panel: StageInputDraft,
    *,
    top_genes: int = 10,
) -> StageDraft:
    """Bind fitted programs and their gene panel to the diagnostic."""

    return stage(
        inspect_control_programs,
        stage_id="inspect_control_programs",
        config=ControlProgramDiagnosticConfig(top_genes=top_genes),
        inputs={
            "control_programs": fit,
            "control_panel": panel,
        },
        outputs={
            "report": output(
                relative_path="control_program_diagnostics.csv",
                data_role=DataRole.TRAIN,
            ),
        },
    )


program_diagnostics = program_diagnostic_stage(
    control_programs.outputs["control_programs"],
    control_panel.outputs["control_panel"],
)

preparation = (
    K562_DOWNLOAD,
    GEARS_K562_DOWNLOAD,
    qc,
    normalization,
    control_panel,
    response_panel,
    expression,
    nuisance,
    control_programs,
)

study = experiment(
    experiment_id="bami_preparation",
    variants=(
        variant(
            "baseline",
            stages=preparation,
            estimator=control_programs.outputs["control_programs"],
        ),
    ),
    replicates=(replicate(seed=9),),
)
