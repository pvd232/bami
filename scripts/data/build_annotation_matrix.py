"""Build the complete annotation prior from the saved VIPER source and catalog runs.

Run from the repository root using the immutable run references recorded in
reports/hopfield-inputs-2026-12-19/README.md::

    uv run python scripts/data/build_annotation_matrix.py \
        experiments/build_gene_catalog_01ma7c8av8ttqp58c83qz071g1/runs/baseline/01MA7C8AV8TTQP58C83QZ071G1/resolved.yaml \
        experiments/import_annotation_sources_01ma7b7xbehp8s2b1dkwgaytmb/runs/baseline/01MA7B7XBEHP8S2B1DKWGAYTMB/resolved.yaml

The runner also accepts the corresponding cloud-qualified VIPER references.
"""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.annotation_matrix import (
    UNIPROT_INPUTS,
    AnnotationMatrixConfig,
    build_annotation_matrix,
)

# 1. Identify the saved catalog and raw-file import runs.
parser = ArgumentParser(description="Build the complete biological annotation prior")
parser.add_argument("catalog_run")
parser.add_argument("annotation_run")
args = parser.parse_args()

# 2. Wire verified inputs to a declared training-prior output.
matrix_stage = stage(
    build_annotation_matrix,
    stage_id="build_annotation_matrix",
    config=AnnotationMatrixConfig(),
    inputs={
        "gene_catalog": artifact(args.catalog_run, "gene_catalog"),
        "hgnc_complete_set": artifact(args.annotation_run, "hgnc_complete_set"),
        **{name: artifact(args.annotation_run, name) for name in UNIPROT_INPUTS},
    },
    outputs={
        "annotation_matrix": output(
            relative_path="annotation_matrix.npz", data_role=DataRole.TRAIN
        )
    },
)

# 3. Execute through VIPER and print the new reproducible run reference.
result = execution.run(plan=plan(stage=matrix_stage, framework="numpy"))
print(result.path)
