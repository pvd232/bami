"""Publish the original RICO partition and its canonical HGNC interpretation.

Run from the BAMI repository root with the saved annotation-prior run reference.
The partition source is the exact 31,295-byte RICO input declaration.
"""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.gene_partitions import build_gene_partitions


def main() -> None:
    """Bind the catalog and frozen source, execute, and print the run path."""
    parser = ArgumentParser(description="Resolve the ordered RICO gene partitions")
    parser.add_argument("catalog_run")
    args = parser.parse_args()
    task = stage(
        build_gene_partitions,
        stage_id="build_gene_partitions",
        inputs={
            "gene_catalog": artifact(args.catalog_run, "gene_catalog"),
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
    result = execution.run(
        plan(stage=task, framework="numpy", output="gene_partitions")
    )
    print(result.path)


if __name__ == "__main__":
    main()
