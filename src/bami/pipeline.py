"""Prepare the K562 gene resources and fit three control-program banks."""

from viper import artifact
from viper.authoring import ExperimentDraft, experiment, input, replicate, stage, variant
from viper.outputs import OutputDraft, output
from viper.roles import DataRole

from bami.data.annotation_stages import annotation_stages
from bami.data.atlas import K562_DOWNLOAD
from bami.data.cnmf_nuisance import prepare_nuisance
from bami.data.cnmf_representation import prepare_cnmf_expression
from bami.data.control_candidates import CandidateConfig, fit_candidates
from bami.data.control_consensus import fit_consensus
from bami.data.normalize import normalize_atlas, scaling_error
from bami.data.qc import select_cells
from bami.diagnostics.cell_retention import cell_retention


def training_file(path: str) -> OutputDraft:
    """Declare a file that VIPER allows later training stages to consume."""
    return output(relative_path=path, data_role=DataRole.TRAIN)


def preparation() -> ExperimentDraft:
    """Download the atlas once. Keep whole-atlas QC separate from training QC."""
    atlas = K562_DOWNLOAD.outputs["atlas"]
    qc = stage(
        select_cells,
        stage_id="select_cells",
        inputs=(atlas,),
        computations=(cell_retention,),
        outputs={"cell_qc": training_file("cell_qc.json")},
    )
    normalized = stage(
        normalize_atlas,
        stage_id="normalize_atlas",
        inputs=(atlas, qc.outputs["cell_qc"]),
        computations=(scaling_error,),
        outputs={"slim_atlas": training_file("slim_atlas.h5ad")},
    )
    genes = annotation_stages(normalized.outputs["slim_atlas"])

    # Split raw controls first so only training cells determine QC and gene ranking.
    ieg = input(
        "immediate_early_genes", path="config/immediate_early_genes.json", data_role=DataRole.TRAIN
    )
    exclusions = input(
        "gene_exclusions", path="config/control_gene_exclusions.json", data_role=DataRole.TRAIN
    )
    controls = stage(
        prepare_cnmf_expression,
        stage_id="prepare_cnmf_expression",
        inputs=(atlas, exclusions, ieg),
        outputs={
            "train": training_file("train.npz"),
            "development": output(relative_path="development.npz", data_role=DataRole.TUNE),
            "confirmation": output(relative_path="confirmation.npz", data_role=DataRole.TEST),
            "manifest": training_file("manifest.json"),
        },
    )
    train = controls.outputs["train"]
    nuisance = stage(
        prepare_nuisance,
        stage_id="prepare_nuisance",
        inputs=(atlas, train, ieg),
        outputs={"train_nuisance": training_file("train_nuisance.npz")},
    )
    shared = variant(
        "shared",
        stages=(K562_DOWNLOAD, qc, normalized, *genes, controls, nuisance),
        estimator=train,
    )
    return experiment(
        experiment_id="k562_control_preparation",
        variants=(shared,),
        replicates=(replicate(seed=9),),
    )


def control_programs(preparation_run: str) -> ExperimentDraft:
    """Bind all three variants to the same published training rows and genes."""
    train = artifact(preparation_run, "train", stage="prepare_cnmf_expression")
    nuisance = artifact(preparation_run, "train_nuisance", stage="prepare_nuisance")
    variants = []
    for name in ("nb10_full", "linear_double", "poisson_clip"):
        fit = stage(
            fit_candidates,
            stage_id=f"fit_{name}",
            config=CandidateConfig(
                treatment=name, seed=9, n_restarts=12, n_programs=30, max_iterations=500,
                program_regularization=0.0, cell_weight_regularization=0.0,
            ),
            inputs=(train, nuisance) if name == "linear_double" else (train,),
            outputs={"candidates": training_file("candidates.npz")},
            reuse="never",
        )
        consensus = stage(
            fit_consensus,
            stage_id="fit_shared_consensus",
            inputs=(fit.outputs["candidates"],),
            outputs={"consensus": training_file("consensus.npz")},
            reuse="never",
        )
        variants.append(
            variant(name, stages=(fit, consensus), estimator=consensus.outputs["consensus"])
        )
    return experiment(
        experiment_id="k562_control_programs",
        variants=tuple(variants),
        replicates=(replicate(seed=9),),
    )
