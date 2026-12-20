"""Register the historical atlas under a current VIPER manifest once.

    python scripts/data/register_k562_atlas.py

Restore the two legacy VIPER blobs before execution. Place the atlas in
inputs/cnmf02-atlas.h5ad and the download record in inputs/k562-download.yaml.
Their SHA-256 keys come from the original download and attempt respectively.
The historical run and attempt records are already tracked in BAMI.
"""

from viper import execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.data.atlas_registration import LEGACY_PATH, register_k562_atlas


def main():
    # 1. Bind all three original records and their unchanged H5AD payload.
    paths = {
        "terminal": f"{LEGACY_PATH}/resolved.yaml",
        "attempt": f"{LEGACY_PATH}/attempts/1/resolved.yaml",
        "download": "inputs/k562-download.yaml",
        "raw_atlas": "inputs/cnmf02-atlas.h5ad",
    }
    registration = stage(
        register_k562_atlas,
        stage_id="register_k562_atlas",
        inputs={
            name: input(name, path=path, data_role=DataRole.TRAIN)
            for name, path in paths.items()
        },
        outputs={
            "atlas": output(relative_path="k562.h5ad", data_role=DataRole.TRAIN),
            "lineage": output(relative_path="lineage.json", data_role=DataRole.TRAIN),
        },
    )
    # 2. Run the streaming identity check before releasing either output.
    run = execution.run(plan(stage=registration, framework="numpy", output="atlas"))
    print(run.path, flush=True)
    if run.publication_path is None:
        raise RuntimeError("missing VIPER publication record")
    status = publication_status(run.publication_path, wait=True)
    print(status.status, flush=True)
    if status.status != "complete":
        raise RuntimeError(status.error)


if __name__ == "__main__":
    main()
