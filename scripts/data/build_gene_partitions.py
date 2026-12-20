"""Publish the original RICO partition and its canonical HGNC interpretation.

From the BAMI root, use the frozen annotation prior.

    python scripts/data/build_gene_partitions.py

The partition source is the exact 31,295-byte RICO input declaration.
"""

from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.data.gene_partitions import build_gene_partitions
from bami.hopfield.project import pinned_run


def main() -> None:
    """Bind the catalog and frozen source, execute, and print the run path."""
    # 1. Bind the same published catalog used by the annotation matrix.
    catalog_run = pinned_run("01MA8M20VD0QMW1VEKM1NTSPXP")
    task = stage(
        build_gene_partitions,
        stage_id="build_gene_partitions",
        inputs={
            "gene_catalog": artifact(
                catalog_run, "gene_catalog", stage="build_gene_catalog"
            ),
            "rico_partition_source": input(
                "rico_partition_source",
                path="config/rico_gene_partitions.json",
                data_role=DataRole.TRAIN,
            ),
        },
        outputs={
            "rico_partition_source": output(
                relative_path="rico_partition_source.json", data_role=DataRole.TRAIN
            ),
            "gene_partitions": output(
                relative_path="gene_partitions.json", data_role=DataRole.TRAIN
            ),
        },
    )
    # 2. Save the original declaration and the translated assignments.
    result = execution.run(
        plan(stage=task, framework="numpy", output="gene_partitions")
    )
    print(result.path, flush=True)
    # 3. Wait for both files to reach the configured VIPER destination.
    if result.publication_path is None:
        raise RuntimeError("Missing VIPER publication")
    status = publication_status(result.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(status.error)
    print(status, flush=True)


if __name__ == "__main__":
    main()
