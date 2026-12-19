"""Fit independent Dixit embeddings and reuse the fixed BAMI comparison."""

import json
import warnings
from typing import Literal

import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import eigsh
from sklearn.decomposition import PCA, FastICA
from sklearn.exceptions import ConvergenceWarning
from sklearn.neighbors import NearestNeighbors
from threadpoolctl import threadpool_limits
from viper.config import BuildConfig, EmbedConfig
from viper.stages import StageContext, build, embed

from bami.data.dixit_gene_states import _read_counts, _z_expression
from bami.data.dixit_reduction_ablation import _read_inputs, _write_report

# Reuse the earlier rank grid and a geometrically spaced subset of its k grid.
RANKS = (5, 10, 20, 30, 50)
NEIGHBOR_GRID = (50, 100, 200)
SEEDS = (9, 10, 11)
SPLIT_SEED = 9
BATCH_SIZE = 128
MAX_EPOCHS = 400
PATIENCE = 45
LEARNING_RATE = 1e-3
DIFFUSION_NEIGHBORS = min(NEIGHBOR_GRID)

Method = Literal["pca", "ica", "diffusion", "ae", "scvi"]


class DixitEmbeddingConfig(EmbedConfig):
    """One independent fit; all scientific settings enter the Viper plan."""

    method: Method
    rank: Literal[5, 10, 20, 30, 50]
    seed: Literal[9, 10, 11] = 9
    device: Literal["cpu", "cuda"] = "cpu"


def split_cells(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Partition cell indices once, independently of model initialization."""
    permutation = np.random.default_rng(SPLIT_SEED).permutation(n)
    n_train = 8 * n // 10
    n_validation = n // 10
    if n_validation < 1:
        raise ValueError("Too few cells for a three-way split")
    return (
        permutation[:n_train],
        permutation[n_train : n_train + n_validation],
        permutation[n_train + n_validation :],
    )


def _whiten(embedding: np.ndarray) -> np.ndarray:
    """Return left singular vectors after removing numerical null directions.

    For full column rank, squared row distances equal Mahalanobis distances
    up to a common scale. This eliminates arbitrary invertible rescalings of
    the AE bottleneck while retaining its represented column space.
    """
    x = np.asarray(embedding, dtype=np.float64)
    u, s, _ = np.linalg.svd(x - x.mean(axis=0), full_matrices=False)
    # Standard dimension-scaled numerical-rank threshold (LAPACK convention).
    keep = s > np.finfo(s.dtype).eps * max(x.shape) * s[0]
    if np.count_nonzero(keep) < 2:
        raise ValueError("Embedding has fewer than two independent directions")
    return u[:, keep]


def _fit_ica(x: np.ndarray, rank: int, seed: int):
    """FastICA with unit variance: compare independent, equally scaled axes."""
    model = FastICA(
        n_components=rank,
        algorithm="parallel",
        whiten="unit-variance",
        whiten_solver="svd",
        fun="logcosh",
        max_iter=1000,
        tol=1e-4,
        random_state=seed,
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        embedding = model.fit_transform(x)
    audit = {
        "iterations": int(model.n_iter_),
        "convergence_warning": any(
            issubclass(w.category, ConvergenceWarning) for w in caught
        ),
    }
    return (
        {"unit_variance": embedding},
        audit,
        {
            "ica_components": model.components_,
            "ica_mixing": model.mixing_,
            "ica_mean": model.mean_,
        },
    )


def _fit_diffusion(x: np.ndarray, rank: int, seed: int):
    """Locally scaled diffusion map with density correction alpha=1, time=1."""
    n = len(x)
    k = DIFFUSION_NEIGHBORS
    # sklearn's query without X excludes the fitted cell itself.
    distances, indices = NearestNeighbors(n_neighbors=k).fit(x).kneighbors()
    sigma = distances[:, -1]
    if np.any(sigma <= 0):
        raise ValueError("Local diffusion bandwidth must be positive")
    rows = np.repeat(np.arange(n), k)
    cols = indices.ravel()
    # Symmetric local length scales remove the need for a global bandwidth.
    weights = np.exp(-(distances.ravel() ** 2) / (sigma[rows] * sigma[cols]))
    directed = coo_matrix((weights, (rows, cols)), shape=(n, n)).tocsr()
    kernel = directed.maximum(directed.T).tocsr()
    kernel.setdiag(1.0)  # The Gaussian affinity of a cell to itself is one.
    if connected_components(kernel, directed=False, return_labels=False) != 1:
        raise ValueError("Diffusion kernel must be connected")
    q = np.asarray(kernel.sum(axis=1)).ravel()
    # Alpha=1: remove density weighting before normalizing the random walk.
    corrected = diags(1 / q) @ kernel @ diags(1 / q)
    degree = np.asarray(corrected.sum(axis=1)).ravel()
    root = diags(1 / np.sqrt(degree))
    symmetric = root @ corrected @ root
    values, vectors = eigsh(
        symmetric,
        k=rank + 1,
        which="LM",
        v0=np.random.default_rng(seed).normal(size=n),
        tol=1e-8,
    )
    order = np.argsort(np.abs(values))[::-1]
    values, vectors = values[order], vectors[:, order]
    residual = np.linalg.norm(symmetric @ vectors - vectors * values, axis=0)
    # S has trivial eigenvalue 1; remaining eigenvectors define the map.
    if abs(values[0] - 1) > 1e-7 or np.max(residual) > 1e-6:
        raise ValueError("Diffusion eigensystem failed its residual check")
    psi = vectors[:, 1:] / np.sqrt(degree[:, None])
    embedding = psi * values[None, 1:]  # diffusion time t=1
    return (
        {"diffusion_time_1": embedding},
        {
            "kernel_neighbors": k,
            "alpha": 1,
            "diffusion_time": 1,
            "max_eigen_residual": float(np.max(residual)),
        },
        {"diffusion_eigenvalues": values, "diffusion_degrees": degree},
    )


def _train_scaled_log_expression(counts, totals, top):
    """Create the same normalized matrix for AE and held-out PCA controls."""
    train, validation, test = split_cells(counts.shape[1])
    normalized = np.log2(1 + counts[top].T * (10_000.0 / totals)[:, None])
    mean = normalized[train].mean(axis=0)
    scale = np.maximum(normalized[train].std(axis=0), 0.1)
    return (normalized - mean) / scale, (train, validation, test), mean, scale


def _fit_ae(counts, totals, top, rank: int, seed: int, device: str):
    """Train a symmetric MSE autoencoder; select weights by validation MSE."""
    import torch
    from torch import nn

    # The baseline gene panel is fixed; scaling is fitted only on training cells.
    scaled, (train, validation, test), mean, scale = _train_scaled_log_expression(
        counts, totals, top
    )
    y = torch.as_tensor(scaled, dtype=torch.float32, device=device)

    torch.manual_seed(seed)
    # Two approximately fourfold compression steps; linear bottleneck and
    # output permit signed values. Hidden ReLU layers introduce nonlinearity.
    encoder = nn.Sequential(
        nn.Linear(y.shape[1], 256),
        nn.ReLU(),
        nn.Linear(256, 64),
        nn.ReLU(),
        nn.Linear(64, rank),
    )
    decoder = nn.Sequential(
        nn.Linear(rank, 64),
        nn.ReLU(),
        nn.Linear(64, 256),
        nn.ReLU(),
        nn.Linear(256, y.shape[1]),
    )
    model = nn.Sequential(encoder, decoder).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
    loss = nn.MSELoss()
    generator = np.random.default_rng(seed)
    trajectory = []
    best_loss = float("inf")
    best_epoch = 0
    best_state = None

    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        order = generator.permutation(train)
        total = 0.0
        for start in range(0, len(order), BATCH_SIZE):
            ix = order[start : start + BATCH_SIZE]
            batch = y[ix]
            optimizer.zero_grad(set_to_none=True)
            value = loss(model(batch), batch)
            value.backward()
            optimizer.step()
            total += float(value.detach()) * len(ix)
        model.eval()
        with torch.inference_mode():
            current = float(loss(model(y[validation]), y[validation]))
        if not np.isfinite(current):
            raise ValueError("Nonfinite AE validation loss")
        trajectory.append((epoch, total / len(train), current))
        if current < best_loss:
            best_loss, best_epoch = current, epoch
            best_state = {
                name: value.detach().cpu().clone()
                for name, value in model.state_dict().items()
            }
        if epoch - best_epoch >= PATIENCE:
            break

    if best_state is None:
        raise ValueError("AE produced no finite validation checkpoint")
    model.load_state_dict(best_state)
    model.eval()
    with torch.inference_mode():
        held_out_mse = float(loss(model(y[test]), y[test]))
        latent = encoder(y).cpu().numpy()
    arrays = {
        "train_indices": train,
        "validation_indices": validation,
        "test_indices": test,
        "train_mean": mean,
        "train_scale": scale,
        **{"ae_" + name: value.numpy() for name, value in best_state.items()},
    }
    return (
        {"raw": latent, "whitened": _whiten(latent)},
        {
            "best_epoch": best_epoch,
            "best_validation_mse": best_loss,
            "test_mse": held_out_mse,
            "epochs": len(trajectory),
            "hit_epoch_cap": len(trajectory) == MAX_EPOCHS,
            "parameter_count": sum(p.numel() for p in model.parameters()),
            "history_epoch_train_mse_val_mse": trajectory,
        },
        arrays,
    )


def _fit_scvi(counts, totals, cells, genes, rank: int, seed: int, device: str):
    """Use upstream scVI with gene-wise negative-binomial count likelihood."""
    import anndata as ad
    import scvi
    import torch
    from lightning.pytorch.callbacks import Callback
    from scvi.model import SCVI

    train, validation, test = split_cells(len(cells))
    # Cells x the very same 1,000 genes, in raw UMI count units.
    adata = ad.AnnData(X=np.ascontiguousarray(counts.T, dtype=np.float32))
    adata.obs_names = cells
    adata.var_names = genes
    # Supply a linear-scale external size factor from the full transcriptome,
    # rather than recomputing depth over the selected genes.
    adata.obs["library_size_factor"] = totals / 10_000.0
    SCVI.setup_anndata(adata, size_factor_key="library_size_factor")
    if scvi.__version__ != "1.5.2":
        raise ValueError("This comparison requires scvi-tools 1.5.2")
    scvi.settings.seed = seed
    torch.manual_seed(seed)
    model = SCVI(
        adata,
        n_hidden=128,
        n_layers=1,
        n_latent=rank,
        dropout_rate=0.1,
        gene_likelihood="nb",
        dispersion="gene",
        latent_distribution="normal",
        use_observed_lib_size=True,
    )

    class BestValidation(Callback):
        """Keep the minimum validation ELBO loss in memory; avoid temp files."""

        def __init__(self):
            self.best = float("inf")
            self.epoch = 0
            self.weights = None

        def on_validation_end(self, trainer, pl_module):
            if trainer.sanity_checking:
                return
            score = trainer.callback_metrics.get("elbo_validation")
            if score is None:
                raise RuntimeError("scVI validation ELBO metric unavailable")
            current = float(score.detach().cpu())
            if not np.isfinite(current):
                raise ValueError("Nonfinite scVI validation ELBO loss")
            if current < self.best:
                self.best = current
                self.epoch = trainer.current_epoch + 1
                self.weights = {
                    name: value.detach().cpu().clone()
                    for name, value in model.module.state_dict().items()
                }

    best = BestValidation()
    model.train(
        max_epochs=MAX_EPOCHS,
        accelerator="gpu" if device == "cuda" else "cpu",
        devices=1,
        batch_size=BATCH_SIZE,
        datasplitter_kwargs={"external_indexing": [train, validation, test]},
        # A constant full KL weight makes validation objectives comparable
        # across epochs; the experiment deliberately omits KL annealing.
        plan_kwargs={
            "lr": LEARNING_RATE,
            "n_epochs_kl_warmup": None,
            "n_steps_kl_warmup": None,
            "min_kl_weight": 1.0,
            "max_kl_weight": 1.0,
        },
        # Preserve Viper's reproducible CUDA policy inside Lightning.
        benchmark=False,
        deterministic=True,
        early_stopping=True,
        early_stopping_monitor="elbo_validation",
        early_stopping_patience=PATIENCE,
        check_val_every_n_epoch=1,
        enable_checkpointing=False,
        callbacks=[best],
    )
    for expected, actual in (
        (train, model.train_indices),
        (validation, model.validation_indices),
        (test, model.test_indices),
    ):
        if not np.array_equal(np.sort(expected), np.sort(actual)):
            raise ValueError("scVI changed the specified cell split")
    if best.weights is None:
        raise ValueError("scVI produced no finite validation checkpoint")
    model.module.load_state_dict(best.weights)
    # Posterior means give deterministic cell coordinates for a fitted model.
    latent = model.get_latent_representation(give_mean=True)
    held_out_elbo = float(model.get_elbo(indices=test))
    history = {
        name: [
            float(v) if np.isfinite(v) else None for v in frame.iloc[:, 0].astype(float)
        ]
        for name, frame in model.history.items()
        if len(frame.columns) == 1
    }
    arrays = {
        "train_indices": train,
        "validation_indices": validation,
        "test_indices": test,
        **{"scvi_" + name: value.numpy() for name, value in best.weights.items()},
    }
    return (
        {"posterior_mean": latent},
        {
            "scvi_version": scvi.__version__,
            "best_epoch": best.epoch,
            "best_validation_elbo_loss": best.best,
            "test_elbo_reported_by_scvi": held_out_elbo,
            "history": history,
        },
        arrays,
    )


@embed(config=DixitEmbeddingConfig)
def fit_dixit_embedding(context: StageContext[DixitEmbeddingConfig]) -> None:
    """Produce cell-aligned representations without access to BAMI weights."""
    cfg = context.config
    with context.input_file("wild_type_counts").open() as stream:
        cells, genes, _, counts, totals = _read_counts(stream)
    with (
        context.input_file("state_reference").open() as stream,
        np.load(stream, allow_pickle=False) as ref,
    ):
        if not np.array_equal(cells, ref["cell_barcodes"]):
            raise ValueError("Dixit cell axis differs from the frozen reference")
        fixed_genes = ref["pca_gene_ids"]
    with threadpool_limits(limits=4):
        _, x, top = _z_expression(counts, totals)
        if not np.array_equal(genes[top], fixed_genes):
            raise ValueError("Dixit variable-gene panel differs")
        if cfg.method == "pca":
            pca = PCA(n_components=50, svd_solver="randomized", random_state=cfg.seed)
            scores = pca.fit_transform(x)
            views = {
                "weighted": scores[:, : cfg.rank],
                "unweighted": scores[:, : cfg.rank] / pca.singular_values_[: cfg.rank],
            }
            audit = {"variance_ratios": pca.explained_variance_ratio_.tolist()}
            arrays = {"pca_components": pca.components_, "pca_mean": pca.mean_}
            # Match the neural training split and preprocessing for an honest
            # comparison of conditional held-out reconstruction.
            scaled, (train, validation, test), mean, scale = (
                _train_scaled_log_expression(counts, totals, top)
            )
            control = PCA(
                n_components=50, svd_solver="randomized", random_state=cfg.seed
            )
            control.fit(scaled[train])
            held_scores = control.transform(scaled)[:, : cfg.rank]
            reconstructed = (
                held_scores[test] @ control.components_[: cfg.rank] + control.mean_
            )
            views["train_weighted"] = held_scores
            views["train_unweighted"] = (
                held_scores / control.singular_values_[: cfg.rank]
            )
            audit["train_only_test_mse"] = float(
                np.mean((scaled[test] - reconstructed) ** 2)
            )
            arrays.update(
                {
                    "train_indices": train,
                    "validation_indices": validation,
                    "test_indices": test,
                    "train_mean": mean,
                    "train_scale": scale,
                    "train_pca_components": control.components_,
                    "train_pca_mean": control.mean_,
                }
            )

        elif cfg.method == "ica":
            views, audit, arrays = _fit_ica(x, cfg.rank, cfg.seed)
        elif cfg.method == "diffusion":
            views, audit, arrays = _fit_diffusion(x, cfg.rank, cfg.seed)
        elif cfg.method == "ae":
            views, audit, arrays = _fit_ae(
                counts, totals, top, cfg.rank, cfg.seed, cfg.device
            )
        else:
            views, audit, arrays = _fit_scvi(
                counts[top], totals, cells, genes[top], cfg.rank, cfg.seed, cfg.device
            )

    # All embeddings carry their ordered barcode axis and exact gene panel.
    for name, values in views.items():
        if (
            values.ndim != 2
            or values.shape[0] != len(cells)
            or not np.isfinite(values).all()
        ):
            raise ValueError(f"Invalid embedding view {name}")
    with context.outputs["embedding"].open("wb") as stream:
        np.savez_compressed(
            stream,
            cell_barcodes=cells,
            variable_genes=genes[top],
            view_names=np.asarray(list(views)),
            **{"view_" + name: values for name, values in views.items()},
            **arrays,
        )
    with context.outputs["embedding_audit"].open("w", encoding="utf-8") as stream:
        json.dump(
            {"config": cfg.model_dump(mode="json"), "fit": audit},
            stream,
            indent=2,
            allow_nan=False,
        )


@build(config=BuildConfig)
def compare_dixit_embedding(context: StageContext[BuildConfig]) -> None:
    """Evaluate frozen embedding geometry and match fixed BAMI programs."""
    with threadpool_limits(limits=4):
        data = _read_inputs(context)
        with (
            context.input_file("embedding").open() as stream,
            np.load(stream, allow_pickle=False) as model,
        ):
            if not np.array_equal(model["cell_barcodes"], data[0]):
                raise ValueError("Embedding barcode axis differs")
            if not np.array_equal(model["variable_genes"], data[1][data[-1]]):
                raise ValueError("Embedding gene axis differs")
            views = {
                str(name): model["view_" + str(name)] for name in model["view_names"]
            }
        with context.input_file("embedding_audit").open() as stream:
            fit_audit = json.load(stream)
        cfg = fit_audit["config"]
        arms, ks = [], {}
        for name, values in views.items():
            for k in NEIGHBOR_GRID:
                arm = f"{cfg['method']}_d{cfg['rank']}_s{cfg['seed']}_{name}_k{k}"
                arms.append((arm, values))
                ks[arm] = k
        _write_report(
            context,
            arms,
            data,
            {
                "embedding": fit_audit,
                "neighbor_grid": list(NEIGHBOR_GRID),
                "infomap_trials": 10,
                "arms": {},
            },
            {},
            neighbor_counts=ks,
        )
