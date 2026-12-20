"""Declare the complete annotation prior workflow using one HGNC snapshot.

Both the identity resolver and annotation stage bind the same immutable
HGNC artifact. The catalog stage supplies the matrix row mapping, rather
than an independently selected catalog from a potentially different snapshot.

Production execution awaits the independent Lean checker.
"""

from viper import artifact
from viper.authoring import (
    ExperimentDraft,
    experiment,
    input,
    replicate,
    stage,
    variant,
)
from viper.outputs import output
from viper.roles import DataRole

from bami.data.annotation_matrix import (
    UNIPROT_INPUTS,
    AnnotationMatrixConfig,
    build_annotation_matrix,
)
from bami.data.gene_catalog import GeneCatalogConfig, build_gene_catalog


def declare_annotation_prior(atlas_run: str, annotation_run: str) -> ExperimentDraft:
    """Wire the same HGNC source and ordered catalog into the prior graph.

    Args:
        atlas_run: Saved VIPER run providing the slim atlas.
        annotation_run: Saved VIPER run providing the HGNC and UniProt files.

    Returns:
        Unexecuted experiment declaration.
    """
    # 1. Resolve the HGNC artifact once for both stages.
    hgnc = artifact(annotation_run, "hgnc_complete_set")

    # 2. Declare the canonical intervention mapping from the shared HGNC snapshot.
    catalog_stage = stage(
        build_gene_catalog,
        stage_id="build_gene_catalog",
        config=GeneCatalogConfig(),
        inputs={
            "slim_atlas": artifact(atlas_run, "slim_atlas"),
            "hgnc_complete_set": hgnc,
            "identity_exceptions": input(
                "identity_exceptions",
                path="config/gene_identity_exceptions.json",
                data_role=DataRole.TRAIN,
            ),
        },
        outputs={
            "gene_catalog": output(
                relative_path="gene_catalog.json", data_role=DataRole.TRAIN
            )
        },
    )

    # 3. Bind the catalog occurrence directly to the matrix construction.
    matrix_stage = stage(
        build_annotation_matrix,
        stage_id="build_annotation_matrix",
        config=AnnotationMatrixConfig(),
        inputs={
            "gene_catalog": catalog_stage.outputs["gene_catalog"],
            "hgnc_complete_set": hgnc,
            **{name: artifact(annotation_run, name) for name in UNIPROT_INPUTS},
        },
        outputs={
            "annotation_matrix": output(
                relative_path="annotation_matrix.npz", data_role=DataRole.TRAIN
            )
        },
    )

    # 4. The graph fixes the source context for both computations.
    return experiment(
        experiment_id="annotation_prior",
        variants=(
            variant(
                "baseline",
                stages=(catalog_stage, matrix_stage),
                estimator=matrix_stage.outputs["annotation_matrix"],
            ),
        ),
        replicates=(replicate(seed=0),),
    )


# Fail closed until the independently verified checker becomes a stage input.
if __name__ == "__main__":
    raise SystemExit("Matrix execution awaits the independent Lean checker.")
