"""Declare the VIPER stages sharing the ordered K562 intervention catalog."""

from viper import artifact, runs
from viper.authoring import StageDraft, StageInputDraft, input, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.annotation_matrix import (
    UNIPROT_INPUTS,
    AnnotationMatrixConfig,
    build_annotation_matrix,
)
from bami.data.build_annotation_checker import LEAN_FILES, build_annotation_checker
from bami.data.gene_catalog import GeneCatalogConfig, build_gene_catalog
from bami.data.gene_partitions import build_gene_partitions, txpert_download

# The original HGNC JSON and 33 UniProt TSVs were published together.
# Use that import so the catalog and matrix always share the same HGNC bytes.
ANNOTATION_RUN = (
    "viper://pvd232/bami_fresh_20261214@"
    "a84d9c1ff49668c41509dda994bb65882f1eb29021c5e490676e2cf437e132b8/"
    "experiments/import_annotation_sources_01ma7b7xbehp8s2b1dkwgaytmb/"
    "runs/baseline/01MA7B7XBEHP8S2B1DKWGAYTMB/resolved.yaml"
)


def annotation_stages(atlas: StageInputDraft) -> tuple[StageDraft, ...]:
    """Return the source-bound catalog, checker, matrix and TxPert stages.

    Read intervention labels and source identifiers from the original atlas.
    Matrix row i and split byte i both refer to catalog entry i.
    """
    # 1. Resolve the HGNC artifact once for both stages.
    source_run = runs.resolve(ANNOTATION_RUN)
    hgnc = artifact(source_run, "hgnc_complete_set")

    # 2. Declare the canonical intervention mapping from the shared HGNC snapshot.
    catalog = stage(
        build_gene_catalog,
        stage_id="build_gene_catalog",
        config=GeneCatalogConfig(),
        inputs={
            "atlas": atlas,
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

    # Compile and replay the exact Lean project declared as stage inputs.
    checker = stage(
        build_annotation_checker,
        stage_id="build_annotation_checker",
        inputs={
            name: input(name, path=f"lean/{relative}", data_role=DataRole.TRAIN)
            for name, relative in LEAN_FILES.items()
        },
        outputs={
            "annotation_checker": output(
                relative_path="verifyAnnotations", data_role=DataRole.TRAIN
            )
        },
    )

    # 3. Bind the catalog and checker occurrences directly to the matrix construction.
    matrix = stage(
        build_annotation_matrix,
        stage_id="build_annotation_matrix",
        config=AnnotationMatrixConfig(),
        inputs={
            "gene_catalog": catalog.outputs["gene_catalog"],
            "annotation_checker": checker.outputs["annotation_checker"],
            "annotation_decoder": input(
                "annotation_decoder",
                path="scripts/data/decode_annotation_npz.py",
                data_role=DataRole.TRAIN,
            ),
            "hgnc_complete_set": hgnc,
            **{name: artifact(source_run, name) for name in UNIPROT_INPUTS},
        },
        outputs={
            "annotation_matrix": output(
                relative_path="annotation_matrix.npz", data_role=DataRole.TRAIN
            )
        },
    )

    # 4. Resolve the released split on the same catalog, independent of the matrix.
    source = txpert_download()
    partitions = stage(
        build_gene_partitions,
        stage_id="build_gene_partitions",
        inputs={
            "gene_catalog": catalog.outputs["gene_catalog"],
            "txpert_deflate": source.outputs["txpert_deflate"],
        },
        outputs={
            "txpert_split": output(
                relative_path="train_test_split.pkl", data_role=DataRole.TRAIN
            ),
            "gene_partitions": output(
                relative_path="gene_partitions.uint8", data_role=DataRole.TRAIN
            ),
        },
    )
    return catalog, checker, matrix, source, partitions
