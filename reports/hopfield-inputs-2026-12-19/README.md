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

## Canonical intervention catalog

VIPER run `01MA7C8AV8TTQP58C83QZ071G1` resolves the atlas intervention labels against HGNC and the explicit seven-entry reconciliation policy. Its 2,057 records retain unique HGNC IDs:

| Check | Count |
|---|---:|
| Approved symbol | 1,988 |
| Previous symbol | 68 |
| Ensembl-disambiguated symbol | 1 |
| Current Ensembl identity | 2,050 |
| Historical Ensembl identity | 6 |
| Reviewed conflicting identity | 1 |
| Protein-producing genes | 2,051 |
| Unique protein accessions | 2,053 |
| Missing or extra UniProt accessions | 0 |

All four focused identity-resolver tests passed. Cloud publication succeeded and the catalog read back from the original checkout matched SHA-256 `0effc14b9e51ec3a0a9524b7e4f54b1cefdd4a91c37e91950bcbf1d230fe98ce`.

```python
catalog_run = (
    "viper://pvd232/bami_fresh_20261214@"
    "9d4770cb5460179bb00153d2e9472b2c92a5ab13a3ca4dff2f4a2cb636f04627/"
    "experiments/build_gene_catalog_01ma7c8av8ttqp58c83qz071g1/"
    "runs/baseline/01MA7C8AV8TTQP58C83QZ071G1/resolved.yaml"
)
catalog = artifact(catalog_run, "gene_catalog")
```

## Annotation matrix specification (implementation ready; build pending)

The matrix uses the catalog's ordered HGNC intervention IDs as rows. The
column vocabulary is the union of HGNC gene groups and GO molecular function,
biological process, cellular component, and UniProt keyword terms recorded
for eligible gene-associated protein accessions. Terms are ordered by family
and then identifier. A true membership is a recorded gene-term association;
a false value means the pinned files contain no such membership.

All observed keywords are retained; RICO's frequency cutoff is omitted.
The original source audit established the expected vocabulary and relation:

| Family | Expected columns |
|---|---:|
| HGNC groups | 676 |
| GO molecular function | 1,279 |
| GO biological process | 3,372 |
| GO cellular component | 977 |
| UniProt keyword | 462 |
| Total | 6,766 |

Expected dimensions: 2,057 × 6,766. Expected distinct positive memberships:
62,177. Five rows have no recorded memberships. The build validates these
counts before writing the Boolean matrix and its ordered axes as a compressed
NPZ. These are source-audit expectations; the VIPER matrix build awaits
review and execution.
