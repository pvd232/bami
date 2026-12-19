# Dixit representation ablation — proposed design

Status: implementation for review; scientific runs pending.

## Question and controls

Can a nonlinear, count-aware, or manifold representation recover K562
transcriptional states with stronger correspondence to the fixed 25 BAMI
programs than the existing PCA and cNMF reconstructions?

Frozen inputs:

| Run | Artifact | Purpose |
| --- | --- | --- |
| 01MA7ABV14AD01BTJ1HYCMBZ3Z | wild_type_counts | 5,409 WT K562 cells (GEO GSE90063) |
| 01MA7AFZMWRN2XCRRJFTGAY93B | state_signatures | Ordered cell IDs, 1,000-variable-gene panel, baseline partition |
| 01MA77GT6JBW0Z1DBYG8EPY1GG | consensus_programs (recover_clipped_consensus) | Fixed 25 × 2,000 BAMI gene weights; comparison only |

The embedding stage receives the first two artifacts. The BAMI weights
enter the comparison stage exclusively. Thus correspondence to BAMI
plays no role in fitting or selecting a neural checkpoint.

For every representation, sweep latent dimension $d\in\{5,10,20,30,50\}$
and graph neighborhood $k\in\{50,100,200\}$. The ranks reproduce the
previous PCA grid. The neighborhood grid covers the smallest and largest
values already considered and their geometric midpoint. Its powers of
two isolate changes in neighborhood scale with three settings.

Apply the existing undirected union kNN graph, Infomap (ten trials,
seed 9), pairwise differential-expression merge rule (100 significant
genes, Bonferroni threshold $1/11391$), and same signed Spearman
correspondence on 1,841 shared Ensembl IDs. Record state sizes, full
program-state correlations, median and maximum best-state correlations,
ARI to the reconstructed PCA reference, and convergence diagnostics.
One-state partitions have undefined state contrasts and blank
correlations.

For stochastic fits evaluate seeds 9, 10, and 11. These are three
pre-specified, consecutive seeds anchored to the original seed 9;
three is an economical initial estimate of variability, rather than
a precise confidence interval. Report the individual results and
their range; avoid selecting the highest BAMI correlation.

## Input matrix and held-out control

Let $i\in[5409]$ denote the cell index, $j\in[1000]$ the ordered
variable-gene index, $c_{ij}\in\mathbb N_0$ its raw UMI count, and
$L_i>0$ the full-transcriptome library size. Let $T,V,E$ denote
the disjoint, exhaustive train (4,327), validation (540), and test
(542) cell-index sets produced by a fixed seed-9 permutation.

$$
y_{ij}=\log_2(1+10^4 c_{ij}/L_i)
$$

$$
x_{ij}=\frac{y_{ij}-\mu_j}{\max(\sigma_j,0.1)},\qquad
\mu_j=\frac{1}{|T|}\sum_{i\in T}y_{ij},\qquad
\sigma_j^2=\frac{1}{|T|}\sum_{i\in T}(y_{ij}-\mu_j)^2.
$$

The normalization and SD floor follow the prior Dixit reconstruction.
Fit PCA on all cells to reproduce the published reconstruction control;
also fit PCA on $T$ (same preprocessing as AE) to measure held-out MSE
and evaluate matched training scope. The variable-gene panel originally
used all cells, so neural test metrics measure generalization conditional
on the frozen panel, rather than independent end-to-end feature discovery.
ICA and diffusion are transductive fits on all cells. The clustering and
state contrast evaluation uses all cells for each representation.

## Autoencoder

The deterministic encoder has widths 1000 → 256 → 64 → $d$; the
decoder mirrors these widths. Each hidden compression is roughly
fourfold (1000 / 256 ≈ 3.91; 256 / 64 = 4). Powers of two are a convenient
fixed funnel; the narrowest hidden width exceeds the largest latent rank.
The width schedule is a predeclared capacity heuristic, rather than
an empirically established optimum. The architecture has
$546408 + 129d$ trainable weights and biases, hence 547,698 at rank 10.
ReLU hidden layers introduce nonlinear structure; linear bottleneck and
output support both signs of centered standardized expression. A symmetric
decoder avoids an unrelated choice of expansion widths.

For $f_\theta:\mathbb R^{1000}\to\mathbb R^d$ and
$g_\phi:\mathbb R^d\to\mathbb R^{1000}$ minimize

$$
\mathcal L_T(\theta,\phi)=
\frac{1}{1000|T|}\sum_{i\in T}
\|x_i-g_\phi(f_\theta(x_i))\|_2^2.
$$

For linear encoder/decoder and squared reconstruction loss, an optimum
spans a principal subspace by the Eckart–Young theorem. Train-only
PCA therefore provides a relevant linear control for held-out MSE.
Neural reconstruction can improve while biological correspondence
remains weak; report both measures separately.

Use Adam ($10^{-3}$ learning rate, the paper's recommended default),
batch 128 (matches scVI default and gives 34 updates per epoch), maximum
400 epochs, 45-epoch patience (scVI's documented defaults), and the
minimum observed validation MSE checkpoint. FP32 uses native PyTorch
linear-layer initialization and Adam defaults; avoid an extra regularization
coefficient or learning-rate schedule. These are reproducible baseline
choices; training curves, the test loss, and seed variability determine
whether additional capacity or optimizer sensitivity tests are warranted.

Because a deterministic AE can rescale latent coordinates and compensate
in its decoder, evaluate both its native coordinates and whitened
coordinates. For centered full-column-rank latent matrix
$Z=U\Sigma V^\top$ and any invertible $A\in\mathbb R^{d\times d}$,
$\operatorname{col}(ZA)=\operatorname{col}(Z)$. Thus the orthogonal
projectors $UU^\top$ are equal, and squared Euclidean row distances
$P_{ii}+P_{jj}-2P_{ij}$ in $U$ are invariant to that change of basis.
The numerical whitening discards null directions using
$\epsilon\max(n,d)\sigma_1$. This invariance has a synthetic test;
it is a mathematical statement, rather than a certification of the
trained neural network.

## scVI

Use upstream scvi-tools 1.5.2, documented to support Python 3.14.
Retain the library defaults of one hidden layer of width 128,
dropout 0.1, unit-normal latent prior and gene-wise dispersion. Use NB
instead of ZINB: UMI count data already exhibit sampling zeros, and NB
allows overdispersion without an additional zero-inflation mechanism
(Townes et al., 2019). Supply the full observed library size $L_i/10^4$
as a linear-scale size-factor covariate, so the normalization reference
uses the complete cell library.

For $z_i\in\mathbb R^d$ and gene dispersion $\theta_j>0$,
the likelihood is NB with decoder-produced mean $\lambda_{ij}>0$
and variance $\lambda_{ij}+\lambda_{ij}^2/\theta_j$.
The objective maximizes a variational lower bound

$$
\mathbb E_{q_\varphi(z_i\mid c_i)}
  [\log p_\psi(c_i\mid z_i,L_i)]
- D_{\mathrm{KL}}(q_\varphi(z_i\mid c_i)\|\mathcal N(0,I_d)).
$$

Use the same split, batch size, learning rate, epoch cap and patience as
AE. Keep the KL weight at 1 across epochs, rather than warm it up, so
validation objectives retain the same definition throughout training.
Retain the best validation ELBO-loss weights, check that the actual
data split equals the prescribed split, and evaluate the held-out ELBO.
Cluster the posterior-mean coordinates. The AE MSE and scVI ELBO are
different quantities and cannot be compared numerically.

These settings test a conventional scVI configuration, rather than
claiming architectural or optimizer optimality.

## ICA — an invariance control

Use sklearn FastICA parallel iteration, SVD whitening, unit-variance
sources, logcosh nonlinearity, and the documented convergence tolerance
$10^{-4}$. Set the iteration budget to 1,000 (five times the default
200) to reduce premature termination; retain convergence warnings.

If PCA and ICA span exactly the same whitened subspace, the ICA source
matrix is $UQ$ times a global scale for orthogonal $Q$. Then
$\|(u_i-u_j)Q\|_2^2=\|u_i-u_j\|_2^2$. Consequently Euclidean
kNN clustering is invariant to the ICA rotation. Approximate PCA
subspaces, numerical ties, and solver convergence can yield differences.
ICA is therefore a useful negative control here; source gene-loading
interpretation is a separate scientific question.

## Diffusion map

For standardized cell vectors $x_i$, define local bandwidth
$\sigma_i$ as the distance to its 50th nearest cell. This reuses the
smallest predeclared graph neighborhood and avoids optimizing a
global bandwidth against BAMI. On the symmetric union of the
50-nearest-neighbor graph, set

$$
K_{ij}=\exp\left(-\frac{\|x_i-x_j\|^2}{\sigma_i\sigma_j}\right),
\qquad K_{ii}=1.
$$

Other affinities are zero. Define $q_i=\sum_j K_{ij}$ and
$A_{ij}=K_{ij}/(q_iq_j)$ (density normalization $\alpha=1$).
For $D_{ii}=\sum_j A_{ij}$,
$P=D^{-1}A$ is row-stochastic, and
$S=D^{-1/2}AD^{-1/2}$ is symmetric. Since
$P=D^{-1/2}SD^{1/2}$, $P$ and $S$ have identical eigenvalues.
Use the $d$ nontrivial eigenvectors with largest absolute eigenvalues;
coordinates are $\lambda_r\psi_r(i)$ (diffusion time 1, the minimum
positive integer time, with no extra temporal smoothing).
Connectivity, eigenvalue 1, and residual tolerance checks enforce
the stated numerical prerequisites. The eigensolver tolerance
$10^{-8}$ and residual guard $10^{-6}$ establish a numerical acceptance
budget; these tolerances are engineering choices, rather than biological
hyperparameters.

## Interpretation and evidence scope

The number of recovered states changes across arms. A maximum over more
states can rise by construction, so report state count and the full
matrix beside the median per-program maximum. ARI measures agreement
with a reconstructed PCA baseline, rather than with original Dixit labels.
The comparison is exploratory and awaits the original cell-state
assignments. Report variability across seeds and neighborhood sizes
instead of treating the best configuration as an independent validation.
Stage results and model weights are cataloged by VIPER; this design
uses mathematical arguments and numerical checks, rather than
claiming new Lean-certified metric implementations.

## References

- Eraslan et al. (2019), deep count autoencoder,
  https://doi.org/10.1038/s41467-018-07931-2
- Lopez et al. (2018), scVI, https://doi.org/10.1038/s41592-018-0229-2
- Townes et al. (2019), UMI count models,
  https://doi.org/10.1186/s13059-019-1861-6
- Kingma and Ba (2015), Adam, https://arxiv.org/abs/1412.6980
- Coifman and Lafon (2006), diffusion maps,
  https://doi.org/10.1016/j.acha.2006.04.006
- Haghverdi et al. (2015), single-cell diffusion maps,
  https://doi.org/10.1093/bioinformatics/btv325
- Zelnik-Manor and Perona (2004), self-tuning spectral clustering,
  https://papers.nips.cc/paper_files/paper/2004/hash/40173ea48d9567f1f393b20c855bb40b-Abstract.html
- scVI model API, https://docs.scvi-tools.org/en/1.5.2/api/reference/scvi.model.SCVI.html
- scVI epoch cap and trainer defaults:
  https://docs.scvi-tools.org/en/1.5.2/api/reference/scvi.model.get_max_epochs_heuristic.html
  and https://docs.scvi-tools.org/en/1.5.2/api/reference/scvi.train.Trainer.html
- scikit-learn FastICA,
  https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.FastICA.html
