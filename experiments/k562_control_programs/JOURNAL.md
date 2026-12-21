# K562 replay through the three control banks

## Inputs and provenance

Run ID: `01MAB84TQ4EYQZ45VH98D1Q70K`

The replay used BAMI `843ba3bd9b709258f1660e3860f621db6aa84d4e`, VIPER `6dcf6e965b885e049899aec28359bd8af9af278d` and one NVIDIA L4 on Work 2. Each bank consumed only `prepare_cnmf_expression.train` from the shared preparation run. The SHA-256 of this 8,369 by 2,000 panel matched [CNMF-04](https://github.com/pvd232/bami/blob/6b1ba66/experiments/cnmf04/JOURNAL.md).

| Source | Producer or pin |
| --- | --- |
| Figshare file 35773219 | `download_k562.atlas`, SHA-256 `3e5a63a9e892b21029bb55fca4e12517a49aad7af6c14133ca63d12cf68c6cee` |
| HGNC and UniProt | `01MA7B7XBEHP8S2B1DKWGAYTMB`, `import_annotation_sources`, `hgnc_complete_set` and `uniprot_chunk_000` through `uniprot_chunk_032` |
| Zenodo 15420279 | `download_txpert_split.txpert_deflate`, SHA-256 `eb6cb0b8bde64d7abd39321967e45a460bf206782b5c5a5656afc90315f23e65` |
| Shared control training panel | `5c8629ac64841a0d4b91dbc2a4db5ba5d90c8896e9d7ebd52e18306699b70228` |
| Normalized atlas | `normalize_atlas.slim_atlas`, SHA-256 `5e854a391554d1bb0965ec565aff01e374add856e17f6c7374ce106c95a42e61` |

## Methods

Use one CellQC decision across all cell processing. The three 5-MAD bounds come from all non-targeting controls. Perturbed cells stay in the atlas. In the `select_cells.cell_qc` sensitivity record, applying those same bounds to perturbed cells would have excluded 15,341 of 299,694 (5.12%). The actual rule excluded 229 of 10,691 controls (2.14%). This documents the selection cost. It leaves the biological interpretation of individual QC failures open.

The normalized atlas contains 310,156 cells and 8,563 genes. Raw counts from the retained controls supply the training, development and confirmation splits (8,369, 1,046 and 1,047). The three sets are disjoint. Gene ranking uses training controls alone. Independently, the HGNC catalog determines the common row order of the 2,057 by 6,766 annotation matrix and TxPert vector. The matrix has 62,177 memberships. The split contains 1,703 FIT, 82 TUNE and 272 HOLD genes.

Each representation uses seed 9 and twelve NMF restarts with thirty candidates apiece. Retain an occurrence when its mean distance to its three nearest neighbors is strictly below 0.7214. Replay all ten K-means starts in one Lean batch, choose the first minimum of exact inertia and retain clusters supported by at least nine distinct restarts. Keep the cutoff fixed across all representations for comparability.

## Results

| Representation | Verified run | Candidates of 360 | Programs | Width |
| --- | --- | ---: | ---: | ---: |
| NB10 Full | `01MAB8K5F59WZD83B5391B0XC0` | 357 | 26 | 4,000 |
| Linear Double | `01MAB8QYX9SZQDXP8A8B2RYSFE` | 337 | 23 | 4,000 |
| Poisson Clip | `01MAB8VC889VPCKQKSSB3X0D2D` | 350 | 26 | 2,000 |

In each run the output is `fit_shared_consensus.consensus`. The first two banks encode positive and negative channels separately. Poisson Clip has one channel per gene. NB10 and Poisson Clip reproduced their CNMF-04 candidate file digests. All 1,440,000 Linear Double candidate values matched bit for bit. Its earlier paired comparison archive used a different field order and contained one additional field, `encoded_sha256`. Repacking the production arrays in that order with the original diagnostic field reproduced the earlier SHA-256. The counts above also match the historical-cutoff condition of that comparison.

| Output | SHA-256 |
| --- | --- |
| Gene catalog | `dc800911c795022e04a223df067929bf12f33b4d8ab60bed61c36c7efb5ee499` |
| Annotation matrix | `d9b69e70cc0692906ab847a949b86dbd746b1edd42d2b6b45570ef56ebf78f25` |
| Gene partitions | `3714a882c638731b9cdbed0ba88fcf98bb27e6a34ae699174e84fa2ef208053f` |
| NB10 Full consensus | `884cc39fbd9b037d20c06582bb971914727b39f37b7139798454f307d3bd4f36` |
| Linear Double consensus | `a0127589d98812e26cded843f0a2bc67a25e939a9e2f2bb5aec88644b4b48129` |
| Poisson Clip consensus | `0f20faf89a21ee1ff3a875adbc81085df2f48b3085b1dd8c40f32267018aa3e7` |

## Verification scope

The independent annotation checker validated the serialized matrix. A separate inspection checked the ordered HGNC identifiers and pinned partition digest. For each consensus artifact we reconstructed restart coverage from labels and checked the winning start, retained IDs and program rows. The batched Lean checker verifies the final Lloyd assignments, centroid rounding and inertia. The NMF trajectory remains empirical.

The full run started each fit after local verification and overlapped cloud publication with computation. A subsequent driver change in `4c9a56e` groups all four runs into one VIPER workflow so repeated input verification can share the same file observations. A separate local integration check using the pinned TxPert input exercised one producer and three consumers, with four run records under one publication. The full replay used the earlier driver. The scientific stages are identical.
