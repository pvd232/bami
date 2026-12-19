# Hopfield source inputs

## Normalized expression

The [original normalization report](../pipeline-2026-12-14/README.md) verifies the decoded matrix against the dense original. The current registration preserves the compact H5AD and the response panel byte-for-byte, checks the ordered 5,000-gene axis, and records 299,694 treated cells, 10,462 controls, and 2,057 interventions. The cloud generations of the two existing content-addressed blobs remained 1797620130291390 and 1797614571975377 after publication.

```python
from viper import artifact

response_run = (
    "viper://pvd232/bami_fresh_20261214@"
    "09da2485fcb7869984ae5b5543cd4d501001cbea557f44386164072e31ae263c/"
    "experiments/register_response_sources_01ma7bhknkkqjr1fbtfwgsft2h/"
    "runs/baseline/01MA7BHKNKKQJR1FBTFWGSFT2H/resolved.yaml"
)
atlas = artifact(response_run, "slim_atlas")
panel = artifact(response_run, "response_panel")
inventory = artifact(response_run, "response_inventory")
```

The current run preserves original byte identity and introduces a new producer occurrence. The legacy terminal records use the earlier VIPER reference schema.

## Biological annotation sources

[The source manifest](../../config/annotation_sources.json) identifies the original HGNC JSON and 33 UniProt REST responses, including provider URLs, byte counts, original SHA-256 digests, and the RICO reference revision. All 34 source payloads matched and cloud publication succeeded.

```python
annotation_run = (
    "viper://pvd232/bami_fresh_20261214@"
    "a84d9c1ff49668c41509dda994bb65882f1eb29021c5e490676e2cf437e132b8/"
    "experiments/import_annotation_sources_01ma7b7xbehp8s2b1dkwgaytmb/"
    "runs/baseline/01MA7B7XBEHP8S2B1DKWGAYTMB/resolved.yaml"
)
manifest = artifact(annotation_run, "source_manifest")
hgnc = artifact(annotation_run, "hgnc_complete_set")
uniprot = [artifact(annotation_run, f"uniprot_chunk_{i:03d}") for i in range(33)]
```

Both runs published successfully and their cloud references bound from the original BAMI checkout. The response inventory was read back. HGNC and UniProt supply raw membership evidence. The intervention identity joins, annotation matrix, and response-supervised representations remain separate subsequent BAMI stages.
