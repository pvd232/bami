# External biological annotation of K562 control programs

**19 December 2026** · Exploratory reference comparison.

[Comparison run](../compare_k562_phases_01ma75bbmfmxmgxgk9myzqp5d6/runs/baseline/01MA75BBMFMXMGXGK9MYZQP5D6/resolved.yaml) · [Comparison specification](../compare_k562_phases_01ma75bbmfmxmgxgk9myzqp5d6/runs/baseline/01MA75BBMFMXMGXGK9MYZQP5D6/spec.yaml) · [Reference build](../build_k562_reference_tables_01ma72yczn6v2cnrs3d94bf8wd/runs/baseline/01MA72YCZN6V2CNRS3D94BF8WD/resolved.yaml) · [Publisher download](../download_k562_reference_programs_01ma6zk7v5qjpv6aqg3yg7hpph/runs/baseline/01MA6ZK7V5QJPV6AQG3YG7HPPH/resolved.yaml).

## Question

Do consensus gene-weight vectors learned from unperturbed K562 cells recover known cell-cycle programs? The external reference played no role in gene selection, NMF fitting, consensus clustering or usage estimation.

## Inputs and provenance

- **Producing run_id:** `01MA75BBMFMXMGXGK9MYZQP5D6`, stage `compare_k562_phases`, artifact `phase_enrichment`.
- **Reference input run_id:** `01MA72YCZN6V2CNRS3D94BF8WD`, stage `build_k562_reference_tables`, artifact `pulver_rhythmicity`; original workbook run_id `01MA6ZK7V5QJPV6AQG3YG7HPPH`, stage `download_k562_reference_programs`, artifact `pulver_chronogram`.
- **Historical fit run_id:** `01M9T4BSFRVMK5YZMV0935DDT6` (archived preparation; the pinned local file is the admitted input, without a currently verified producer binding).

Run ID: `01MA75BBMFMXMGXGK9MYZQP5D6`

- **BAMI fit:** the frozen control-program archive `inputs/control_programs.npz`, pinned in [pyproject.toml](../../pyproject.toml), SHA-256 `04a3cd33a7e4d409ed10d66f0ad3925ede0381767a97bf8a5aea0205673b5acf`. The 19 rows retain their original cluster IDs; the 2,000 columns carry ordered Ensembl gene IDs. The fit is admitted as a declared local VIPER input; recovery of its historical catalogue identity remains unresolved.
- **Pulver et al. (2025):** [Cell Genomics, DOI 10.1016/j.xgen.2025.100923](https://doi.org/10.1016/j.xgen.2025.100923), Supplementary Table S1, worksheet `TableSupp_cosinor`. The versioned publisher workbook contains 13,749 unique Ensembl genes; 4,894 meet the published adjusted-p-value threshold of 0.05. The [build](../../src/bami/data/k562_reference_tables.py) preserves gene identifiers, cosinor estimates, adjusted p-values, phase assignments and rhythmicity.
- **Output:** artifact `phase_enrichment` from stage `compare_k562_phases`, run `01MA75BBMFMXMGXGK9MYZQP5D6`. The [annotated build](../../src/bami/data/k562_phase_enrichment.py) and [runner](../../scripts/data/compare_k562_phases.py) preserve all 152 comparisons. Output SHA-256: **7ee4a1cf1f9822ee2f99f44bb91584470f5a610256e0f2395944bcf133509a91**.

## Formal methodology

Let $I=(i_1,\ldots,i_{19})$ be the ordered IDs of the retained consensus clusters, $J=(g_1,\ldots,g_{2000})$ the ordered Ensembl gene IDs, and $H\in\mathbb R_{\ge0}^{19\times2000}$ the fixed program matrix. For $a\in[19]$, $b\in[2000]$, $H_{ab}$ is the weight of gene $g_b$ in cluster $i_a$. Here $[m]=\{1,\ldots,m\}$. Column indices refer to the BAMI panel, rather than the full atlas.

Let $D$ be the set of Ensembl genes in the Pulver reference. The eligible common panel is

$$
B=\{b\in[2000]:g_b\in D\},\qquad |B|=1,844.
$$

Let $P=(\mathrm{eG1},\mathrm{lG1},\mathrm{G1/S},\mathrm{S1},\mathrm{S2},\mathrm{G2},\mathrm{G2/M},\mathrm M)$ denote the ordered eight phase labels. For $t\in[8]$, define

$$
A_t=\{b\in B:\mathrm{padj}_{g_b}<0.05,\ 
                      \mathrm{phase}_{g_b}=P_t\},\qquad
C_t=B\setminus A_t.
$$

The complement includes genes associated with other phases and genes failing the published rhythmicity threshold. The 156 unmatched BAMI genes are excluded from every comparison.

For each $a\in[19]$, $t\in[8]$, compare weights of $A_t$ with weights of $C_t$. Define $\psi(x,y)=1$ if $x>y$, $1/2$ if $x=y$, and $0$ if $x<y$. The tie-aware Mann–Whitney statistic, normalized AUC, and rank-biserial effect are

$$
U_{at}=\sum_{b\in A_t}\sum_{d\in C_t}\psi(H_{ab},H_{ad}),\quad
E_{at}=\frac{U_{at}}{|A_t|\,|C_t|},\quad
R_{at}=2E_{at}-1.
$$

Thus $E_{at}=0.5$ corresponds to equal ranking, and $E_{at}>0.5$ indicates preferential weighting of phase-associated genes. A value of 0.72 means a phase gene wins approximately 72% of uniform cross-group draws, counting ties as half.

For each pair, the exploratory one-sided Mann–Whitney test asks whether the phase genes tend to receive larger weights. SciPy's asymptotic test uses tie and continuity correction. Write $p_{at}$ for its nominal p-value. Sort the 152 p-values into $p_{(1)}\le\cdots\le p_{(152)}$; Benjamini–Hochberg assigns

$$
q_{(r)}=\min\left(1,\min_{s\in\{r,\ldots,152\}}\frac{152}{s}p_{(s)}\right).
$$

Return $q_{at}$ to its original program–phase coordinate and mark $q_{at}<0.05$. These are gene-level exploratory tests: correlations among genes and overlapping biological pathways limit nominal inference. The analysis supports biological annotation, rather than a certified statistical claim or an exclusive label for each program.

## Results

The common panel contains 1,844 genes across all comparisons. Phase membership counts:

| Phase | eG1 | lG1 | G1/S | S1 | S2 | G2 | G2/M | M |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Genes | 46 | 27 | 72 | 108 | 154 | 224 | 193 | 91 |

**Nine of 19 programs** have at least one positive association with BH-adjusted p-value below 0.05; 17 of 152 comparisons meet that threshold.

![AUC heatmap for all 19 consensus programs and eight cell-cycle phases](phase_enrichment_heatmap.png)

Color represents AUC (blue below 0.5, red above 0.5). Each cell shows its AUC rounded to two decimals; an asterisk indicates BH-adjusted p-value below 0.05. The figure is generated from the exact output artifact; [rendering code](../../src/bami/data/k562_phase_heatmap.py) also exposes an annotated VIPER build and [runner](../../scripts/data/plot_k562_phases.py).

The annotated heatmap build passed end to end in an isolated checkout on the GPU (VIPER run `01MA760AE6H6NYMCX239XKSYV2`). Its output matches the journal PNG byte for byte, SHA-256 `09508306c6af9cadd4aba0d8b7ec7da7e2bb9d6151b7491016a8e668b106ed54`. The comparison run remains the primary evidence.

All significant associations (AUC and adjusted p-values, rounded for display):

| Cluster ID | Phase | AUC | BH-adjusted p |
|---:|---|---:|---:|
| 0 | S2 | 0.720 | 3.81e-18 |
| 0 | G2 | 0.646 | 1.78e-11 |
| 0 | S1 | 0.674 | 1.43e-08 |
| 3 | G2 | 0.612 | 4.57e-07 |
| 3 | G2/M | 0.614 | 1.68e-06 |
| 7 | G2 | 0.557 | 0.0264 |
| 10 | G2/M | 0.572 | 0.00584 |
| 11 | G2 | 0.562 | 0.0118 |
| 16 | S2 | 0.585 | 0.00256 |
| 16 | G2 | 0.566 | 0.00725 |
| 17 | M | 0.619 | 0.000826 |
| 23 | S1 | 0.715 | 1.08e-12 |
| 23 | S2 | 0.637 | 2.07e-07 |
| 23 | G1/S | 0.648 | 0.000148 |
| 26 | G2 | 0.704 | 2.42e-21 |
| 26 | G2/M | 0.703 | 8.87e-19 |
| 26 | S2 | 0.591 | 0.00113 |

## Interpretation

The strongest supported annotations are cluster 23 (G1/S–S1–S2, strongest S1), cluster 0 (S1–S2–G2, strongest S2), cluster 26 (S2–G2–G2/M, strongest G2), and cluster 17 (M). Cluster 16 spans S2 and G2; cluster 3 spans G2 and G2/M. Clusters 7, 10 and 11 have weaker late-cell-cycle associations. The other IDs (8, 9, 13, 15, 19, 20, 21, 24, 25, 27) have no association reaching the chosen threshold. A lack of significant phase enrichment leaves biological identities unresolved.

Phase-associated genes receive larger weights within these fixed programs. Adjacent phase associations can overlap at the program level even though each Pulver gene has one assigned phase. These results leave program identity, equivalence and precise single-cell phase assignments provisional. In particular, earlier split-half recovery ambiguity for 7/21 and 13/15 remains unresolved.

## Updated analysis: remove intercept and clip negative residuals

**19 December 2026.** This comparison supersedes the baseline for subsequent biological annotation while preserving the 19-program results above.

### Inputs and provenance

- **Producing run_id:** [01MA77GT6JBW0Z1DBYG8EPY1GG](../clipped_k562_phase_enrichment/runs/remove_intercept_clip/01MA77GT6JBW0Z1DBYG8EPY1GG/resolved.yaml). Stages `recover_clipped_consensus` (artifact `consensus_programs`), `compare_clipped_k562_phases` (artifact `phase_enrichment`), and `plot_clipped_k562_phases` (artifact `phase_heatmap`).
- **Candidate input run_id:** [01MA6FWJRNNB73PBVV64BGYM6B](../control_preprocessing_factorial/runs/paired/01MA6FWJRNNB73PBVV64BGYM6B/resolved.yaml), stage `fit_remove_intercept_clip`, artifact `candidates`, recorded SHA-256 `ad810a0fc4ecdd2e1d8ce8efa1d4bf708662fb2b18bcd9b2714b56f15e6d9ef0`. VIPER currently rejects the historical producer's metric signature (VR-ENTRY); the exact cloud bytes were recovered and checked against the recorded SHA-256 and 3,798,956-byte length. This run admits the verified payload as a declared external input rather than asserting authenticated producer lineage.
- **Reference input run_id:** [01MA72YCZN6V2CNRS3D94BF8WD](../build_k562_reference_tables_01ma72yczn6v2cnrs3d94bf8wd/runs/baseline/01MA72YCZN6V2CNRS3D94BF8WD/resolved.yaml), stage `build_k562_reference_tables`, artifact `pulver_rhythmicity`.
- **Consensus output SHA-256:** `b9437ce0b0d3be9a94a38ef5a68b357cde2985d577706212756dad82c19de225`.
- **Enrichment output SHA-256:** `60465a67507d95a28921a05d19cf3afd6f7fdccdb8dfe4ee25d1e71f5f9f60c7`.
- **Heatmap output SHA-256:** `d0ac13a6d2fac08ae965b90cba2ea1245e47a2d12836cc3c5765bcc5eec8d900`.

### Method

The [recovery build](../../src/bami/data/k562_factorial_consensus.py) replays the archived 360 normalized candidate vectors using seed 9, 30 centers, ten K-means++ initializations, tolerance 0.0001 and at most 300 Lloyd iterations. All 360 replayed cluster assignments agree with the saved assignments. A cluster must appear in at least nine of the 12 restarts. The recovery retains 25 nonnegative fitted centers, preserving all 2,000 original gene IDs and original cluster IDs. NMF itself is reused unchanged.

Replace the earlier 19-row matrix with the 25-row matrix and apply the same rank-biserial/Mann–Whitney procedure to the unchanged 1,844-gene shared background and eight phases. BH correction uses all 200 p-values in this new family. The two experiments have distinct cluster identities, so these group-level summaries provide exploratory evidence rather than paired program-level comparisons.

### Results

| Endpoint | Original fit | Remove-intercept clip |
|---|---:|---:|
| Retained programs | 19 | 25 |
| Programs with any significant phase association | 9 | 13 |
| Significant associations / tests | 17/152 | 28/200 |
| Largest AUC | 0.720 | 0.808 |

![25 clipping-arm programs versus eight Pulver phases](phase_enrichment_clipped_heatmap.png)

All 28 associations with BH-adjusted p below 0.05:

| Cluster ID | Phase | AUC | BH-adjusted p |
|---:|---|---:|---:|
| 0 | S1 | 0.808 | 2.92e-25 |
| 0 | G1/S | 0.786 | 2.11e-15 |
| 0 | S2 | 0.612 | 2.13e-05 |
| 1 | G2 | 0.551 | 0.0493 |
| 4 | G2 | 0.753 | 1.12e-32 |
| 4 | G2/M | 0.730 | 4.41e-24 |
| 4 | S2 | 0.637 | 1.05e-07 |
| 6 | S2 | 0.561 | 0.0471 |
| 10 | S2 | 0.680 | 1.01e-12 |
| 10 | S1 | 0.632 | 1.98e-05 |
| 10 | G2 | 0.551 | 0.0477 |
| 11 | S2 | 0.726 | 2.52e-19 |
| 11 | S1 | 0.733 | 4.29e-15 |
| 11 | G2 | 0.631 | 1.64e-09 |
| 13 | M | 0.629 | 0.000155 |
| 13 | eG1 | 0.618 | 0.025 |
| 15 | G2/M | 0.647 | 2.02e-10 |
| 15 | G2 | 0.596 | 1.92e-05 |
| 17 | G2 | 0.714 | 6.36e-24 |
| 17 | S2 | 0.739 | 1.99e-21 |
| 17 | S1 | 0.638 | 8.69e-06 |
| 18 | M | 0.694 | 2.78e-09 |
| 22 | M | 0.674 | 1.32e-07 |
| 26 | G2/M | 0.583 | 0.000768 |
| 26 | G2 | 0.563 | 0.00921 |
| 29 | G2/M | 0.700 | 1.06e-18 |
| 29 | G2 | 0.669 | 2.19e-15 |
| 29 | S2 | 0.588 | 0.00122 |

Cluster 0 strongly emphasizes G1/S and S1; cluster 4 emphasizes G2 and G2/M. Clusters 11 and 17 have substantial S/G2 associations; clusters 18 and 22 emphasize M. These independent annotations support biological relevance of the clipping-arm candidate bank. Correlations among genes and overlapping phase-associated biology constrain the statistical interpretation; cluster identities remain provisional.

## Dixit comparison: 25 clipping-arm programs versus nine published cell states

**19 December 2026.** Dixit et al. (2016), [Cell, DOI 10.1016/j.cell.2016.11.038](https://doi.org/10.1016/j.cell.2016.11.038), Supplementary Table S2, worksheet K562, contains a signed GO-enrichment score matrix for 406 GO labels and nine unperturbed cell states. The published values are preserved, including zeros; a zero is a table value rather than proof of absent biology.

### Inputs and provenance

- **Producing run_id:** [01MA7815R796D8X8GNS3NHB4RS](../clipped_k562_dixit_comparison/runs/remove_intercept_clip/01MA7815R796D8X8GNS3NHB4RS/resolved.yaml), stages `build_dixit_go_membership` (artifacts `term_mapping`, `go_membership`) and `compare_dixit_states` (artifacts `program_go_effects`, `state_similarity`, `dixit_heatmap`).
- **Consensus input run_id:** [01MA77GT6JBW0Z1DBYG8EPY1GG](../clipped_k562_phase_enrichment/runs/remove_intercept_clip/01MA77GT6JBW0Z1DBYG8EPY1GG/resolved.yaml), stage `recover_clipped_consensus`, artifact `consensus_programs`.
- **Dixit reference input run_id:** [01MA72YCZN6V2CNRS3D94BF8WD](../build_k562_reference_tables_01ma72yczn6v2cnrs3d94bf8wd/runs/baseline/01MA72YCZN6V2CNRS3D94BF8WD/resolved.yaml), stage `build_k562_reference_tables`, artifact `dixit_enrichment`.
- **GO reference input run_id:** [01MA77TX77APCB755QCP5S2BTY](../download_dixit_go_reference_01ma77tx77apcb755qcp5s2bty/runs/baseline/01MA77TX77APCB755QCP5S2BTY/resolved.yaml), stage `download_dixit_go_reference`, artifacts `go_ontology` and `go_annotations_00` through `go_annotations_26`. GO release 2025-02-06, go-basic OBO; Ensembl release 114 (May 2025) BioMart annotation queries over the exact 2,000-gene panel. The [27 response pins](../../config/dixit_go_pins.json) and [download code](../../src/bami/data/dixit_go_reference.py) record exact bytes, hashes, requests, release and panel source. All 28 HTTP inputs passed pinned digest verification.
- **Output digests:** term mapping `6181e54203c84e4d4daefb4b8b3e7467f46111dcae4772d672f1d061de5eb8ad`; GO membership `d80bbbd950a4a245c13c399a3728476a4673ca4944128c92d6bdf0fbb80f1ff9`; program GO effects `20ea4e83f3c1378c488449b745ad1a5b64b3e6973edc5b261eec520bdbdf7e68`; state similarity `5b7c70e4189f8aff0d890e8e64c6879f59b29219f8eb806f953dd254ba15fb5e`; heatmap `f3a843a601e4d9c06ac6137b50f021df4fe4c2eedea146a86aab5b68680e4dde`.

### Methodology

The [mapping build](../../src/bami/data/dixit_go_membership.py) resolves each published GO name by case-folded, whitespace-normalized exact name or exact synonym; uniquely replaced obsolete terms can resolve to their active replacement. Ambiguous labels, unresolved names, duplicate GO IDs, and terms with fewer than five members or fewer than five background complements are excluded from correlation and retained in the mapping inventory. Direct Ensembl annotations with all evidence codes are collapsed to gene-level set membership and propagated through the ontology's is-a and part-of ancestors. The analysis uses modern annotation versions, rather than reproducing the original 2016 ontology, annotation universe or enrichment significance procedure.

Let $H$ be the fixed $25$-by-$2000$ clipping-arm gene-weight matrix; row index $a$ ranges over its 25 retained programs, column index $b$ over its ordered 2,000 genes. Let $B$ be the column-index set of panel genes with at least one resolved active GO annotation. Let $t$ index the uniquely mapped eligible published terms, and define $A_t$ as genes in $B$ annotated to term $t$ after ancestor propagation, with complement $C_t=B$ minus $A_t$.

For each program and term, use the same tie-aware Mann–Whitney comparison as the Pulver analysis, now storing signed rank-biserial effect:

$$
E_{at}=\frac{2}{|A_t|\,|C_t|}\sum_{b\in A_t}\sum_{d\in C_t}\psi(H_{ab},H_{ad})-1.
$$

Let $D_{ts}$ be the original signed Dixit table value at mapped term $t$ and state $s$ (nine published columns, IDs 0 through 8). For each program $a$ and state $s$, calculate the descriptive Spearman correlation between their common-term vectors:

$$
\rho_{as}=\mathrm{corr}\left(\mathrm{rank}(E_{a,:}),\mathrm{rank}(D_{:,s})\right).
$$

Here ranks are average ranks for ties, and corr is Pearson correlation of the rank vectors. The secondary sensitivity analysis repeats the calculation using only the terms with nonzero published values for state $s$ when at least five terms and nonconstant ranks remain. Neither correlation asserts replication of the original scores or a calibrated statistical significance test. The [comparison build](../../src/bami/data/dixit_state_comparison.py) preserves all 225 similarities, all program-term effects, and the visualization.

### Results

- Ensembl returned 1995 panel genes; 1886 carried at least one resolved active GO annotation. 2 distinct annotation IDs could not be resolved to active GO IDs.
- 235 of 406 published labels qualified for the common-term comparison.
- 25 programs × 9 states = 225 descriptive cross-study correlations.

| Mapping status | Published labels |
|---|---:|
| duplicate_go_id | 4 |
| exact_synonym | 11 |
| insufficient_members | 130 |
| name_or_replacement | 224 |
| unresolved | 37 |

![25 clipping-arm programs versus nine Dixit states](dixit_state_heatmap.png)

The primary correlation matrix retains published zeros. For each BAMI program the table gives the largest primary correlation, followed by the nonzero-only sensitivity correlation for the same pair. A maximum is a ranking aid, rather than a mandatory assignment.

| BAMI cluster | Highest-ranked Dixit state | Spearman rho | Nonzero-only rho |
|---:|---|---:|---:|
| 0 | cluster-0 | 0.289 | 0.476 |
| 1 | cluster-1 | 0.379 | 0.426 |
| 4 | cluster-0 | 0.551 | 0.730 |
| 5 | cluster-3 | 0.278 | 0.234 |
| 6 | cluster-2 | 0.371 | 0.615 |
| 7 | cluster-3 | 0.440 | 0.494 |
| 8 | cluster-3 | 0.273 | 0.363 |
| 9 | cluster-8 | 0.312 | 0.352 |
| 10 | cluster-6 | 0.232 | 0.335 |
| 11 | cluster-0 | 0.323 | 0.425 |
| 12 | cluster-7 | 0.175 | 0.360 |
| 13 | cluster-3 | 0.346 | 0.288 |
| 14 | cluster-3 | 0.483 | 0.440 |
| 15 | cluster-0 | 0.291 | 0.352 |
| 16 | cluster-3 | 0.423 | 0.531 |
| 17 | cluster-0 | 0.289 | 0.432 |
| 18 | cluster-7 | 0.339 | 0.602 |
| 19 | cluster-3 | 0.388 | 0.369 |
| 20 | cluster-3 | 0.309 | 0.329 |
| 22 | cluster-7 | 0.330 | 0.632 |
| 23 | cluster-3 | 0.556 | 0.468 |
| 24 | cluster-3 | 0.456 | 0.497 |
| 25 | cluster-3 | 0.441 | 0.408 |
| 26 | cluster-1 | 0.409 | 0.619 |
| 29 | cluster-0 | 0.507 | 0.675 |

The comparison uses overlapping ontology terms and a restricted panel, and the source studies used different GO versions, enrichment calculations and experimental designs. Therefore correlation supports descriptive pathway-level comparisons; it leaves program equivalence and cell-state identity unresolved.
