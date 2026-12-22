"""Download GO-CAM, K562 eCLIP, EpiFactors, and DepMap through VIPER.

Run from the repository root::

    uv run python scripts/data/download_extended_references.py
"""

from viper import execution
from viper.authoring import plan

from bami.data.extended_references import (
    DEPMAP_24Q4_DOWNLOAD,
    ENCODE_ECLIP_MANIFEST_DOWNLOAD,
    EPIFACTORS_21_DOWNLOAD,
    GOCAM_HUMAN_MANIFEST_DOWNLOAD,
    human_gocam_download,
    k562_eclip_download,
)


# 1. Download the two source inventories and the two versioned tabular sources.
# VIPER records every response body and its producing run before any parsing.
initial = execution.run_many(
    (
        plan(
            stage=GOCAM_HUMAN_MANIFEST_DOWNLOAD,
            output="gocam_human_manifest",
            framework="numpy",
        ),
        plan(
            stage=ENCODE_ECLIP_MANIFEST_DOWNLOAD,
            output="encode_eclip_manifest",
            framework="numpy",
        ),
        plan(
            stage=EPIFACTORS_21_DOWNLOAD,
            output="epifactors_proteins",
            framework="numpy",
        ),
        plan(
            stage=DEPMAP_24Q4_DOWNLOAD,
            output="depmap_gene_effect",
            framework="numpy",
        ),
    ),
    max_concurrency=4,
)

initial_results = tuple(entry.result for entry in initial.runs)
if any(result is None for result in initial_results):
    failures = tuple(
        entry.failure.message if entry.failure is not None else entry.status
        for entry in initial.runs
        if entry.result is None
    )
    raise RuntimeError(f"Initial reference downloads failed: {failures}")

gocam_manifest_result = initial_results[0]
encode_manifest_result = initial_results[1]
assert gocam_manifest_result is not None
assert encode_manifest_result is not None


# 2. Read the verified inventories and construct bounded file-download stages.
# The GO inventory selects human models; the ENCODE inventory selects one merged
# GRCh38 peak file with both biological replicates for every released K562 assay.
gocam = human_gocam_download(gocam_manifest_result.output.read_bytes())
eclip = k562_eclip_download(encode_manifest_result.output.read_bytes())


# 3. Download both file collections concurrently through VIPER's pooled HTTPX
# transport. Every model and peak remains a separately addressable artifact.
collections = execution.run_many(
    (
        plan(stage=gocam.stage, output=gocam.primary_output, framework="numpy"),
        plan(stage=eclip.stage, output=eclip.primary_output, framework="numpy"),
    ),
    max_concurrency=2,
)

collection_results = tuple(entry.result for entry in collections.runs)
if any(result is None for result in collection_results):
    failures = tuple(
        entry.failure.message if entry.failure is not None else entry.status
        for entry in collections.runs
        if entry.result is None
    )
    raise RuntimeError(f"Reference collection downloads failed: {failures}")


# 4. Print each immutable producing run for catalog lookup and later stages.
labels = (
    "GO-CAM human manifest",
    "ENCODE K562 eCLIP manifest",
    "EpiFactors 2.1",
    "DepMap 24Q4",
    f"GO-CAM human models ({gocam.item_count})",
    f"ENCODE K562 merged eCLIP peaks ({eclip.item_count})",
)
results = (*initial_results, *collection_results)
for label, result in zip(labels, results, strict=True):
    assert result is not None
    print(f"{label}: {result.path}")
    print(f"RUN_ID: {result.run_id}")
