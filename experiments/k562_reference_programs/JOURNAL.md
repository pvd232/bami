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

## Next comparison: Dixit

Dixit et al. (2016), [Cell, DOI 10.1016/j.cell.2016.11.038](https://doi.org/10.1016/j.cell.2016.11.038), Supplementary Table S2, worksheet K562, supplies a signed enrichment matrix of 406 GO term labels across nine published clusters. It supplies term-level enrichment scores rather than gene membership vectors. To compare against BAMI, first secure a versioned GO ontology and human gene-to-GO annotation mapping with authenticated provenance. Resolve the term labels to unique GO IDs, map annotations to the Ensembl gene axis, document ambiguity, annotation policy and common universe, and transform into a GO-term score vector per BAMI program. Compare the two studies only over terms with valid memberships in the common universe; correlation of term-level signed scores is a descriptive similarity across overlapping pathways. Preserve the full 19-by-9 matrix and coverage, rather than assigning a mandatory one-to-one match.

