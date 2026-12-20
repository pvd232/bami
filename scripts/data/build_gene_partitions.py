"""Publish the TxPert source and BAMI split with python scripts/data/build_gene_partitions.py."""

from viper import artifact, execution
from viper.authoring import download, experiment, plan, replicate, stage, variant
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.data.gene_partitions import build_gene_partitions
from bami.hopfield.project import pinned_run


def txpert_download():
    """Retrieve only K562_single_cell_line/splits/train_test_split.pkl.

    The central directory of this Zenodo release locates the ZIP local header
    at 678051103. Skip its 111 header, name and extra bytes to fetch the raw
    DEFLATE stream. Require a partial response and authenticate its contents.
    """
    return download(
        stage_id="download_txpert_split",
        inputs={
            "txpert_deflate": HttpRequestSpec(
                url="https://zenodo.org/api/records/15420279/files/K562_single_cell_line.zip/content",
                version="zenodo:15420279:K562_single_cell_line/splits/train_test_split.pkl",
                headers={
                    "range": "bytes=678051214-678055770",
                    "accept-encoding": "identity",
                },
                expected_body_bytes=4557,
                expected_body_sha256="eb6cb0b8bde64d7abd39321967e45a460bf206782b5c5a5656afc90315f23e65",
            )
        },
        outputs={
            "txpert_deflate": output(
                relative_path="train_test_split.deflate", data_role=DataRole.TRAIN
            )
        },
        http="httpx",
        policy=HttpRetrievalPolicy(
            allowed_schemes=frozenset({"https"}),
            allowed_hosts=frozenset({"zenodo.org"}),
            allowed_ports=frozenset({443}),
            accepted_statuses=frozenset({206}),
            max_redirects=0,
            max_body_bytes=4557,
            timeout_seconds=90,
        ),
    )


def partition_plan(catalog):
    """Join the public split and the exact annotation catalog in one VIPER run."""
    source = txpert_download()
    task = stage(
        build_gene_partitions,
        stage_id="build_gene_partitions",
        inputs={
            "gene_catalog": catalog,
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
    study = experiment(
        experiment_id="k562_gene_partitions",
        variants=(
            variant(
                "catalog_order",
                stages=(source, task),
                estimator=task.outputs["gene_partitions"],
            ),
        ),
        replicates=(replicate(seed=0),),
    )
    return plan(experiment=study, framework="numpy")


def main() -> None:
    """Publish the three artifacts and wait for durable VIPER provenance."""
    catalog = artifact(
        pinned_run("01MA8M20VD0QMW1VEKM1NTSPXP"),
        "gene_catalog",
        stage="build_gene_catalog",
    )
    result = execution.run(partition_plan(catalog))
    print(result.path, flush=True)
    if result.publication_path is None:
        raise RuntimeError("Missing VIPER publication")
    status = publication_status(result.publication_path, wait=True)
    if status.status != "complete":
        raise RuntimeError(status.error)
    print(status, flush=True)


if __name__ == "__main__":
    main()
