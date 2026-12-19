# Historical cNMF bank grading against Dixit K562 states

## Question and hypothesis

Do the internal restart-separation and coverage differences across historical
density and nuisance preprocessing choices agree with external gene-state
correspondence? The density study favored primary and unfiltered banks
exploratorily; the factorial preprocessing arms provide an additional
independent configuration comparison within the historical data.

## Inputs and provenance

Run ID: `01MA80058R324N20M2Q4G6NPYV`

The four density banks originate from run
`01MA7C4SK9ZRTDME63734EZJJJ`, stages `fit_{condition}_consensus`,
artifact `clustering`. The four nuisance preprocessing candidate banks
originate from run `01MA6FWJRNNB73PBVV64BGYM6B`, stages
`fit_{condition}`, artifact `candidates`. The exact candidate stage
snapshot IDs and SHA-256 digests are recorded in
`src/bami/diagnostics/cnmf_historical_dixit_grade.py`;
density digests are recorded in `cnmf_filter_scores.py`.

References: `01MA7AFZMWRN2XCRRJFTGAY93B` (11 states) and
`01MA7AD38XZQHRKPRT6W1XTSP1` (17 states), stage
`reconstruct_dixit_gene_states`, artifact `state_signatures`.
Both references preserve signed mean z-score differences and Welch-t effects.
Each recovered file was matched to its published SHA-256 before being
declared as an external VIPER input and is authenticated again inside
the diagnostic. The original artifact lineage is recorded here; the new
execution binds the recovered byte content.

The v2 minimum-shift candidate archive has SHA-256
`a279fa37d78cdd53cc8d2951b4b88e59bd858da4fe3226bb7a42d8b6bdf04b65`,
identical to factorial remove-intercept/minimum-shift, and therefore requires
one evaluation. The v2 preserve-intercept/clip and original control-fit
snapshot manifests were unavailable in this cloud namespace; the clipped
refit manifest exists but its candidate blob was unavailable from the
current blob path. These separate banks require recovery before comparison.

## Methods

For the factorial candidate tensor, $r\in\{1,\ldots,12\}$ indexes
restarts, $k\in\{1,\ldots,30\}$ indexes factors, and
$j\in\{1,\ldots,2000\}$ indexes the fixed gene axis. Given original
assignments $A_{rk}$ and normalized candidate values $H_{rkj}$, form each
cluster center using the correctly rounded binary32 coordinate mean:

$$
C_{cj} = \mathrm{RN}_{32}
\left(\frac{\sum_{r,k:A_{rk}=c} H_{rkj}}
{\lvert\{(r,k):A_{rk}=c\}\rvert}\right).
$$

The existing exact GPU integer-limb reduction reconstructs centers on
fixed archived memberships; the stored density-screen centers remain
unchanged. Coverage requires at least nine distinct restarts out of twelve.
Historical reconstructed centers may differ in low-order bits from the
original sklearn centers. No NMF or clustering fit is repeated.

All banks align to the fixed common intersection of 1,841 unique Ensembl
genes. For program $a$ and reference state $s$, compute signed Spearman
correlation $\rho_{as}$ from doubled, centered average ranks on the
shared gene axis. Let $w_{as}=\max(0,\rho_{as})$, and let $M$ be a
maximum-weight one-to-one matching. With $S$ the reference state count,
the primary score is

$$
G = \frac{1}{S}\sum_{(a,s)\in M} w_{as}.
$$

Unmatched reference states receive zero credit. Also report reference-best,
program-best, and symmetric matching means and the Welch-t sensitivity.
Separate all-cluster and coverage-restricted populations. Cosine
enclosures on exact rank products and an interval-dual matching check
precede VIPER-certified means of both endpoints; the registered Lean
specification certifies the means rather than the empirical biological
interpretation or full matching independently.

## Results

VIPER locally verified the run in 7 min 38 s. All 512 endpoint records certify the rational mean via Bami.Metrics.Recovery.average. Grade artifact SHA-256: `8b5fc81f83fa47a5fa9c59942332b03357e161b44324f381b69742cb66e0d4f5`.

| Bank | Covered | 11-state all | 11-state covered | 17-state all | 17-state covered |
|---|---:|---:|---:|---:|---:|
| unfiltered | 25 | 0.258198 | 0.255349 | 0.246762 | 0.236021 |
| primary | 23 | 0.260072 | 0.258024 | 0.247412 | 0.234064 |
| aggressive | 20 | 0.265220 | 0.253681 | 0.239628 | 0.215760 |
| conservative | 26 | 0.249826 | 0.249826 | 0.237931 | 0.232508 |
| remove_intercept_minimum_shift | 19 | 0.165316 | 0.160786 | 0.174200 | 0.155550 |
| preserve_intercept_minimum_shift | 19 | 0.159619 | 0.142162 | 0.161602 | 0.145359 |
| remove_intercept_clip | 25 | 0.258198 | 0.255349 | 0.246762 | 0.236021 |
| preserve_intercept_clip | 21 | 0.183447 | 0.179859 | 0.182907 | 0.177925 |

## Interpretation and decision

The remove-intercept/clip arm substantially improves external state correspondence relative to the minimum-shift and preserve-intercept/clip alternatives on the historical candidate data. Its unfiltered bank reproduces the historical density-screen reference. The primary density filter preserves external correspondence with fewer retained programs; aggressive filtering trades fine-state coverage for internal separation. Treat both state resolutions as sensitivity comparisons from the same study rather than independent biological replicates. Keep the full interval and matching inventory in the verified grade artifact.


## Additional evidence and missing banks

The [verified summary](verified_summary.json) preserves all exact endpoint means and matching identities. The separately graded [original 19-program bank](../cnmf_original_dixit_grade/JOURNAL.md) uses the stored retained centers. The earlier December 13 control-fit snapshot manifest was located in the legacy namespace, but its exact content blob remains unavailable. The clipped-refit blob and v2 preserve-intercept/clip stage manifest also remain unavailable in the inspected cloud namespaces. The optional VIPER journal encoder dependency is absent; numerical verification succeeded and the journal is committed in Git.
