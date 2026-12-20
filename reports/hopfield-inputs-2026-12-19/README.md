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

## Annotation matrix specification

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

## Keyword-frequency review and formal membership specification

The [RICO annotation builder](https://github.com/pvd232/rico-rebuild/blob/0d2c5246a0964248edaf67b5fbab5475a1eb5bb5/src/rico/priors/modern_annotations.py#L77-L85)
excludes keywords shared by more than 30% of the full catalog. For 2,057 genes
the threshold is 617 positive memberships. The
[model input documentation](https://github.com/pvd232/rico-rebuild/blob/0d2c5246a0964248edaf67b5fbab5475a1eb5bb5/docs/MODEL_INPUT_SEMANTICS.md)
records the rule, but provides no controlled comparison isolating the choice of
cutoff. Removing ubiquitous annotations is a plausible motivation rather than
an established performance result.

The review independently read all 33 TSVs enumerated by the
[source manifest](../../config/annotation_sources.json), checked each file's
size and SHA-256, and matched all 2,053 returned accessions against the RICO
saved UniProt request manifest
(`01M450ZPB3R6BY6ZVEYYC3RAPP`, `build_modern_annotations/request_manifest`).
For each of its 2,051 protein-producing gene assignments, the audit counted
the union of the keyword labels across the associated accessions. The six
other genes contribute zero keyword memberships. This audit is independent
of the pending BAMI matrix build.

| Excluded keyword in RICO | Genes | % of 2,057 |
|---|---:|---:|
| Reference proteome | 2,051 | 99.71 |
| Proteomics identification | 2,002 | 97.33 |
| 3D-structure | 1,585 | 77.05 |
| Phosphoprotein | 1,360 | 66.12 |
| Nucleus | 1,207 | 58.68 |
| Alternative splicing | 1,123 | 54.59 |
| Acetylation | 939 | 45.65 |
| Cytoplasm | 866 | 42.10 |
| Ubl conjugation | 654 | 31.79 |

The nine terms constitute 0.133% of the complete 6,766-column vocabulary
but account for 11,787 positive memberships (18.96% of the previously
audited 62,177). The cutoff selects a subset of columns, rather than learning
a new basis. BAMI retains the entire source-derived vocabulary; a downstream
feature-selection experiment can compare filtered and complete designs
under matched training and evaluation settings.

### Worked join from the archived files

The pinned HGNC record for ABHD17A, HGNC:28756, lists group IDs
`[4, 1749, 4119]` alongside names
`["Abhydrolase domain containing", "Depalmitoylases", "Thioester hydrolases"]`.
These arrays are positional: for example, group 1749 means Depalmitoylases.
The same record lists UniProt accession Q96GS6. The matching row in
`chunk_022.tsv` records `GO:0008474` (palmitoyl-(protein) hydrolase activity),
`GO:0002084` (protein depalmitoylation), `GO:0005886` (plasma membrane),
and the keyword Hydrolase, among other terms. Those records establish the
corresponding positive gene–term memberships. No experimental expression
measurements enter this construction.

### Lean ontology

[Annotations.lean](../../lean/Bami/Annotations.lean) defines typed gene and
protein identifiers, three disjoint term identifier namespaces (HGNC group,
GO accession, and keyword label), and the source-recorded membership
relation. The five persisted column families refine those namespaces by
the three GO aspects. Theorems establish the reference join's soundness and
completeness, the distinct unfiltered vocabulary, exact Boolean coordinate
meaning, and uniqueness of a conforming matrix on fixed ordered axes.

The formal model begins after raw-file authentication and gene identity
resolution. It proves the reference construction, rather than the truth of
biological database annotations or equivalence of the Python implementation
and the saved arrays. The production result and verification are recorded below.

### Canonical gene catalog and sufficiency

[GeneCatalog.lean](../../lean/Bami/GeneCatalog.lean) proves that two fields,
`perturbation_symbol` and `hgnc_id`, preserve the intervention-to-gene mapping,
expected UniProt coverage, and annotation terms of the expanded catalog.
The theorem holds for a fixed HGNC/UniProt snapshot and expanded records
whose copied attributes agree with it. The converse establishes minimality
relative to those observations. Historical Ensembl evidence remains at the
resolver boundary, including the reviewed exceptions; the raw source files
remain immutable. The historical expanded catalog is preserved as an earlier
artifact and the new strict reader requires the reduced representation.

The VIPER experiment graph binds both the resolver and the matrix builder to
one HGNC artifact and feeds the resolver's named output into matrix construction.
This ensures that the code can recover the dropped attributes under the same
source interpretation used by the proof. Production execution is gated on
an independent Lean checker of the actual serialized matrix and its source
inputs. The Lean sufficiency proof and the targeted synthetic tests establish
separate obligations; the production checker supplies the matrix validation.

### Independent checker

The canonical catalog now uses `perturbation_symbol` and `hgnc_id`.
The reviewed discrepancy file uses the same perturbation-symbol field.
The prior workflow builds the checker from seven declared Lean project
files, replays the five modules through VIPER, and binds the resulting
executable and isolated standard-library NPZ decoder to the matrix stage.

`Bami.AnnotationCheck.checkRows_spec` establishes the row-set checker
correspondence under unique and complete term axes. The executable independently
reads the catalog, original HGNC JSON and all UniProt TSVs, derives the exact
ordered column descriptors, verifies the decoded axes and Boolean payload,
and returns its acceptance token. The matrix stage publishes the exact
candidate bytes only after that acceptance. The source/serialization parsers
and compiled executable boundary are exercised by focused corruption tests;
the Lean theorem addresses the membership relation over decoded sources.

## Verified production annotation prior

The source-bound VIPER run `01MA8M20VD0QMW1VEKM1NTSPXP` succeeded on
attempt 1. Its three stages resolved the two-field catalog, compiled and
kernel-replayed the five Lean modules from the declared files, and constructed
and verified the complete Boolean annotation matrix. Local VIPER readback
confirmed the following values without any vocabulary filtering.

| Family | Columns | Positive memberships |
|---|---:|---:|
| HGNC groups | 676 | 2,925 |
| GO molecular function | 1,279 | 6,591 |
| GO biological process | 3,372 | 13,017 |
| GO cellular component | 977 | 12,974 |
| UniProt keywords | 462 | 26,670 |
| **Total** | **6,766** | **62,177** |

The matrix has 2,057 gene rows, including five rows with zero memberships.
Its compressed NPZ is 302,133 bytes. The catalog contains 2,057 unique canonical
associations with exactly two fields. Its SHA-256 is
`dc800911c795022e04a223df067929bf12f33b4d8ab60bed61c36c7efb5ee499`.
The matrix SHA-256 is
`d9b69e70cc0692906ab847a949b86dbd746b1edd42d2b6b45570ef56ebf78f25`.

The immutable terminal run reference is:

```python
from viper import artifact

annotation_prior_run = (
    "viper://pvd232/bami_fresh_20261214@"
    "8074822b59f947d25d70ee18ea9db416c604cba9bc699a848a3e3dc0b4e65de4/"
    "experiments/annotation_prior/runs/baseline/"
    "01MA8M20VD0QMW1VEKM1NTSPXP/resolved.yaml"
)
catalog = artifact(annotation_prior_run, "gene_catalog")
prior = artifact(annotation_prior_run, "annotation_matrix")
checker = artifact(annotation_prior_run, "annotation_checker")
```

The independent checker and catalog were also verified by 47 targeted tests,
including the valid candidate and 22 distinct corruption cases. The production
checker replay log records all five modules. The executable is a compiled
host-specific artifact; the seven Lean project inputs preserve its build
provenance.

VIPER cloud publication completed with zero pending publications. Both the
catalog and matrix were independently resolved through the immutable cloud
reference from a second fresh Git checkout. Their exact SHA-256 digests matched
the local readback above.

## Experimental gene partitions

BAMI reuses RICO's exact ordered intervention assignments for comparative
evaluation. The source is [RICO's pinned partition declaration](
https://github.com/pvd232/rico-rebuild/blob/0d2c5246a0964248edaf67b5fbab5475a1eb5bb5/configs/inputs/model_partition_source.json).
The original 31,295-byte JSON is preserved verbatim in
`config/rico_gene_partitions.json` and matches SHA-256
`e8ae9a66809fedef05348d29d56529c7887f9b2769185a1c2e944984f7e7b5dc`.
It explicitly designates FIT as the supervised population.

The resolver translates each perturbation symbol to the catalog's HGNC ID
without changing list position. Complete, disjoint coverage is required:
1,703 FIT, 82 TUNE, and 272 HOLD genes. The Lean module
`Bami.GenePartitions` proves that an injective identity map preserves
membership, uniqueness, and exhaustive coverage; eight targeted tests
exercise the Python resolver and source integrity. RICO's HOLD outcomes
have informed model development, making this a comparative benchmark
rather than an untouched independent test.

The production run succeeded with the following resolved path:

```python
from viper import artifact

partition_run = (
    "experiments/build_gene_partitions_01ma90dmp84pyz9abk74yj4yrm/"
    "runs/baseline/01MA90DMP84PYZ9ABK74YJ4YRM/resolved.yaml"
)
partitions = artifact(partition_run, "gene_partitions")
original = artifact(partition_run, "rico_partition_source")
```

VIPER readback returned 2,057 distinct genes in both artifacts and the exact
pinned source digest. The resolved 36,357-byte HGNC partition artifact has
SHA-256 `efaae8ef11526d3906ba48546def9a4316537624166a2bb77ca2f4e139fcc07d`.
