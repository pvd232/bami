# Original 19-program bank against Dixit K562 states

## Question and hypothesis

Compare the original stored 19-program representation against newer historical preprocessing and density alternatives using the same external state correspondence criterion.

## Inputs and provenance

Run ID: `01MA80JBAY26453RCGH4HWW3RH`

- Original preparation run `01M9T4BSFRVMK5YZMV0935DDT6`, stage `fit_control_programs`, artifact `control_programs`. Provisioned archive SHA-256 `04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf`.
- 11-state reconstruction `01MA7AFZMWRN2XCRRJFTGAY93B`, stage `reconstruct_dixit_gene_states`, artifact `state_signatures`.
- 17-state reconstruction `01MA7AD38XZQHRKPRT6W1XTSP1`, stage `reconstruct_dixit_gene_states`, artifact `state_signatures`.

## Methods

Use the 19 archived program rows in their original retained cluster order. Validate retained cluster IDs against distinct restart membership in the original 12 by 30 label array. Align to the shared 1,841 unique Ensembl genes. Apply the signed Spearman rank correspondence, positive one-to-one matching, unmatched-zero denominator convention, and certified endpoint mean defined in the [historical bank grade](../cnmf_historical_dixit_grade/JOURNAL.md). The archive contains precisely the retained centers, so grade the stored population directly. No NMF or center reconstruction is performed.

## Results

VIPER verified 32 endpoint measurements in 38 seconds. Grade artifact SHA-256: `d4435eab2f12722a7588dcc1b9be768ae06b532a29ef5d0ad3bd13f304832d5d`.

| Reference | Programs | Primary one-to-one | Welch-t one-to-one |
|---|---:|---:|---:|
| dixit_k562_coarse | 19 | 0.160786 | 0.186375 |
| dixit_k562_fine | 19 | 0.155549 | 0.188601 |

The [verified summary](verified_summary.json) includes exact rational enclosures, the matching inventory, and each metric reference. The full pairwise interval matrix lives in the verified grade artifact.

## Evidence and verification scope

Lean certifies the rational mean of each endpoint; the diagnostic checks the assignment using interval bounds and exact integer rank products. Biological correspondence remains empirical. Journal knowledge indexing requires the optional journal encoder dependency, absent on the worker. The numerical run succeeded; the journal is retained in Git.
