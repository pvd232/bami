# Cell-level response SVD and Hopfield experiment

Archived December 20, 2026. The parent of this README commit is the [reviewed checkout](https://github.com/pvd232/bami/commit/cb34f3998e28576d711deed55625df04cf028353). See the [experiment journal](JOURNAL.md) and [PR #12 review](https://github.com/pvd232/bami/pull/12#pullrequestreview-6432784997).

This branch preserves an experimental design. Production training had not begun at the time of the review. The comparison below describes implementation choices and makes no claim about predictive performance. The closing request supersedes the earlier suggestions to rewrite individual Hopfield modules in place.

## Peter — review request

I just submitted my review on github. I'm very stressed out by the way you implemented this and I'm actually wondering if we should just start from scratch, or adhere more closely to the RICO implementation. Take a look at my comments and tell me what you think.

## Codex — review

Peter, I read all 28 of your inline comments and went back through the original RICO implementation, including its training objective, response geometry, annotation regression and checkpoint selection.

**My recommendation is to keep the foundations we've built, start the Hopfield implementation over, and adhere much more closely to RICO's scientific methodology.**

I made two mistakes here. I implemented too much without walking you through it, and I exercised discretion over scientific decisions that we should have made together. The second is considerably more consequential.

## 1. Where I went wrong scientifically

After comparing the implementations, I would characterize PR #12 as a new experimental Hopfield model. Calling it a replay was inaccurate.

| Component | Original RICO | Current BAMI |
|---|---|---|
| Annotation vocabulary | 6,757 | 6,766 — approved |
| Control programs | 19 | 28, 24, 27 — approved |
| Response SVD | Perturbation means | Individual cell residuals |
| Response dictionary | Signed thresholding and ridge fitting | Direct SVD basis |
| Family64 ridge penalty | 100,000 | 1 |
| Family64 supervision | Separate response geometry | First 64 dictionary coordinates |
| Neural architecture | Shared encoder | Two independent encoders |
| Activation | SiLU and LayerNorm | GELU |
| Retrieved values | 5,000 measured gene responses | 210 compressed coordinates |
| Training objective | Teacher KL divergence and gene-space MSE | Coordinate-space MSE |
| Model selection | TUNE checkpoint and retrieval policy | Final epoch |
| Primary evaluation target | Global-control response | Matched-control response |

These differences are directly verifiable in RICO's [input definitions](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/docs/MODEL_INPUT_SEMANTICS.md), [Family64 regression](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/priors/supervised_family.py), [training implementation](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/domain/hopfield/asymmetric/training.py), and [objective](https://github.com/pvd232/rico-rebuild/blob/671a72b8a082c382bf8f8311bd277b89aef8c167/src/rico/loss/hopfield/objective.py).

We discussed cell-level SVD, and there are legitimate reasons to investigate it. However, changing all these variables simultaneously makes it extraordinarily difficult to attribute any improvement or deterioration to our new control programs.

There is also a problem with the current evaluation design. **Each control-program variant changes its own matched response target.** Ranking the variants against their respective targets compromises comparability. RICO's common global-control target addresses this.

## 2. Your architectural criticisms

I think your comment on `response.py` captures the underlying problem particularly well.

That single file currently implements:

- Control-coordinate whitening.
- Optimal transport.
- Counterfactual control expression estimation.
- Cell-level residual construction.
- Population aggregation.
- Randomized SVD.
- Ridge encoding.
- Artifact serialization.

These are independently meaningful scientific operations. Each deserves an explicit definition, documented inputs and outputs, and an appropriate VIPER stage.

We've invested considerable effort developing VIPER precisely so that we can express these dependencies transparently. I then obscured them inside relatively monolithic Python functions.

Your positive comment on `build_gene_partitions.py` is instructive. **That should be our architectural reference.**

## 3. The terminology is also a problem

Several of your comments concern concepts I introduced without establishing their meaning.

| Term | What I actually meant |
|---|---|
| Barcode | The cell identifier stored in the atlas observation index. |
| HGNC ID | Our canonical intervention-gene identifier. |
| `ctrl` | TxPert's untreated condition label. There is no corresponding control gene. |
| Donor | A QC-passing control cell used to estimate a treated cell's counterfactual expression. |
| Projection | Estimating a cell's nonnegative coefficients in the control-program basis. |
| Whitening | Rescaling those coefficients using the covariance estimated from control cells. |
| Decoder | A matrix that reconstructs a feature vector from its coefficients. |
| Word | The exact binary representation of a floating-point number. |
| Witness | The rational solution supplied to Lean for independent verification. |
| Dictionary | A collection of basis vectors used to represent expression responses. |
| `Recovery` | An unfortunately named existing Lean metric specification for computing an average. |

My use of **decoder** and **dictionary** was particularly confusing because there are two distinct representations in this experiment.

| | Control representation | Response representation |
|---|---|---|
| Purpose | Characterize cellular state | Characterize perturbation effects |
| Fitting method | Consensus NMF | Signed SVD and ridge |
| Gene panel | 2,000 | 5,000 |
| Dimensions | 28, 24 or 27 | 210 |
| Coefficients | Nonnegative | Signed |

We should establish this vocabulary formally before proceeding.

## 4. What I would retain

I would avoid throwing away the work that has independent value.

| Component | Recommendation |
|---|---|
| Atlas acquisition and normalization | Keep |
| Gene catalog | Keep |
| Annotation matrix | Keep |
| TxPert partition | Keep |
| Three control-program variants | Keep |
| GPU numerical solvers | Keep and review independently |
| Exact NNLS and Lean checker | Keep as an independently documented numerical subsystem |
| `cohort.py` | Decompose and simplify |
| `project.py` | Rewrite around explicit mathematical operations |
| `response.py` | Rebuild as separate stages |
| `retrieval.py` | Reimplement against RICO |
| Experiment orchestration | Rebuild through `pipeline.py` |

The exact NNLS work addresses a legitimate requirement you established. Its complexity belongs behind a comprehensible solver API. Understanding the biological experiment should never require first understanding fraction-free Gaussian elimination.

Similarly, `benchmark.py`, `check_solver_banks.py`, `development.jsonl`, `verify.py` and `replay.py` serve engineering and verification purposes. They should be clearly separated from the scientific implementation and documented accordingly.

## 5. How I would reconstruct the pipeline

I would organize our work into six independently reviewable milestones.

```mermaid
flowchart TD
    A[1. Population and gene identity]
    B[2. Control program projection]
    C[3. Counterfactual matching]
    D[4. Response representations]
    E[5. Hopfield training]
    F[6. Evaluation]

    A --> B --> C --> D --> E --> F

    style A fill:#dcfce7,stroke:#16a34a,color:#14532d
    style B fill:#fef3c7,stroke:#d97706,color:#78350f
    style C fill:#dbeafe,stroke:#2563eb,color:#172554
    style D fill:#dbeafe,stroke:#2563eb,color:#172554
    style E fill:#dbeafe,stroke:#2563eb,color:#172554
    style F fill:#dbeafe,stroke:#2563eb,color:#172554
```

| Milestone | Scientific question |
|---|---|
| 1 | Which cells and genes belong to the experiment? |
| 2 | How do we characterize each cell's underlying state? |
| 3 | What would each treated cell have expressed without intervention? |
| 4 | How do we represent the resulting perturbation effects? |
| 5 | How do we learn to retrieve responses for unseen interventions? |
| 6 | How accurately do we predict those responses? |

For each milestone, I would follow the same process:

1. Establish the scientific objective.
2. Inspect the corresponding RICO implementation.
3. Define the mathematical objects and their relationships.
4. Establish which fields and artifacts earn their existence.
5. Specify the Lean contracts where applicable.
6. Walk through the complete Python implementation together.
7. Execute through VIPER and inspect the resulting artifacts.

Each milestone should have its own small PR.

## 6. The experimental strategy

I would also separate reproduction from innovation.

**Experiment A — Reference reproduction**

Reconstruct RICO's original model using its original control representation, annotation selection, response geometry, training objective and evaluation protocol. Establish that we understand and can reproduce its behavior.

**Experiment B — BAMI improvements**

Introduce our approved changes individually, including the complete annotation vocabulary, exact NNLS and updated control programs.

**Experiment C — Scientific extensions**

Investigate cell-level response SVD, alternative query representations, retrieval architectures and other methodological changes with a controlled baseline.

---

My strongest recommendation is that **we pause PR #12 and preserve it as a working reference.** We have incurred very little irreversible cost. Production training hasn't started.

I would begin again at the boundary between our existing control programs and downstream response construction. We can retain everything we've earned upstream and work through the remainder together, at the level of detail you originally intended.

I've left the PR and all your comments untouched.

## Peter — comments on the recommendation and cell-level SVD

> thank you for saying that. I agree.

> yes, this is a valid and interesting result in its own right. please save this checkout in a separate branch. include a readme of this exact conversation and the table above. please please please make it quick. no tests

## Peter — scope of the reset

here's what I think. I think we should persist this checkout (as I said in my comment) and then subsequently remove everything related to the hopfield. So, the response cell stuff, all of these python files:  "

| `cohort.py`    | Decompose and simplify                          |
| -------------- | ----------------------------------------------- |
| `project.py`   | Rewrite around explicit mathematical operations |
| `response.py`  | Rebuild as separate stages                      |
| `retrieval.py` | Reimplement against RICO                        |

". I want to go back to when it was just the control programs, the solvers, the newly added gene annotations, and the just agreed upon TxPert partition. and "`benchmark.py`, `check_solver_banks.py`, `development.jsonl`, `verify.py` and `replay.py`" all of these should be clearly explained and grouped together. then I want to replay the pipeline up until the three control programs. And we will agree together on what that pipeline looks like now with the new gene annotations. This roughly resembles your proposed pipeline of milestones, except that I basically just want to start over when it comes to Hopfield. Please read this back to me so I know you understand, and outline the steps you will take to catalogue this experiment, persist what we want to keep going forward, and remove what we dont want
