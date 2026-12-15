"""Represent fitted gene programs on an immutable, ordered gene axis."""

from dataclasses import dataclass, field

import numpy as np
from numpy.lib.npyio import NpzFile
from numpy.typing import NDArray
from viper.artifact_values import FileObject


def load_gene_program_bank(source: FileObject) -> GeneProgramBank:
    """Decode the retained program bank from a verified control fit."""

    with source.open() as stream:
        archive = np.load(stream)

        if not isinstance(archive, NpzFile):
            raise TypeError("Expected control program schema in an NPZ archive")

        with archive:
            try:
                gene_ids = archive["gene_ids"]
                cluster_ids = archive["retained_cluster_ids"]
                programs = archive["programs"]

                if (
                    type(gene_ids) is not np.ndarray
                    or gene_ids.ndim != 1
                    or gene_ids.dtype.kind != "U"
                ):
                    raise ValueError("Expected a Unicode gene identifier vector")

                return GeneProgramBank(
                    gene_ids=tuple(gene_ids.tolist()),
                    retained_cluster_ids=cluster_ids,
                    programs=programs,
                )

            except (KeyError, ValueError) as exc:
                raise ValueError(f"Invalid control program schema: {exc}") from exc


# Keep one strong reference to the last validated axis. Every element is an
# exact, immutable str. Identity lets each later row reuse the same validation.
_validated_axis: tuple[str, ...] | None = None


def _validate_gene_ids(gene_ids: tuple[str, ...]) -> None:
    """Require a nonempty ordered axis of unique Unicode identifiers."""

    global _validated_axis
    if type(gene_ids) is not tuple or not gene_ids:
        raise ValueError("Expected a nonempty tuple of gene identifiers")
    if gene_ids is _validated_axis:
        return

    seen: set[str] = set()

    for gene_id in gene_ids:
        if type(gene_id) is not str or not gene_id or gene_id in seen:
            raise ValueError("Expected unique, nonempty string gene identifiers")

        try:
            gene_id.encode("utf-8", errors="strict")
        except UnicodeEncodeError as exc:
            raise ValueError("Expected valid Unicode gene identifiers") from exc

        seen.add(gene_id)

    _validated_axis = gene_ids


@dataclass(frozen=True, slots=True, init=False)
class GeneProgram:
    """Represent one fitted center with one float32 weight per gene.

    Gene identifiers determine the meaning of each weight position.
    The program preserves the original order, scale and binary32 values.

    VIPER retains the source identity and selection evidence.
    """

    gene_ids: tuple[str, ...] = field(
        doc="Unique gene identifiers in the original column order."
    )

    _weight_bytes: bytes = field(
        repr=False,
        doc="Immutable snapshot of the original float32 weight sequence.",
    )

    def __init__(
        self,
        gene_ids: tuple[str, ...],
        weights: NDArray[np.float32],
    ) -> None:
        """Validate the gene axis and preserve the supplied weight vector."""
        _validate_gene_ids(gene_ids)

        # A fitted center has exactly one scalar per ordered gene.
        # Reject implicit dtype conversion, broadcasting and extra axes.
        if (
            type(weights) is not np.ndarray
            or weights.shape != (len(gene_ids),)
            or weights.dtype != np.dtype("<f4")
        ):
            raise ValueError("Expected one float32 weight per gene")

        # Capture the supplied representation once. Validate the snapshot
        # that this object will retain, even if the caller owns the source.
        snapshot = weights.tobytes(order="C")
        captured = np.frombuffer(snapshot, dtype="<f4")

        if not np.isfinite(captured).all():
            raise ValueError("Expected finite program weights")

        # Frozen dataclasses prohibit ordinary field assignment.
        # Initialize the two validated fields directly.
        object.__setattr__(self, "gene_ids", gene_ids)
        object.__setattr__(self, "_weight_bytes", snapshot)

    @property
    def weight_bytes(self) -> bytes:
        """Expose the immutable binary32 snapshot for deterministic preparation."""
        return self._weight_bytes

    @property
    def weights(self) -> NDArray[np.float32]:
        """Return a read-only vector with an independent array header."""
        return np.frombuffer(self._weight_bytes, dtype="<f4")


@dataclass(frozen=True, slots=True, init=False)
class GeneProgramBank:
    """Represent retained gene programs on a shared, ordered gene axis."""

    gene_ids: tuple[str, ...] = field(
        doc="Unique gene identifiers in the original column order."
    )

    _cluster_id_bytes: bytes = field(
        repr=False,
        doc="Immutable int32 cluster identifiers in source row order.",
    )

    _program_bytes: bytes = field(
        repr=False,
        doc="Immutable binary32 weights in source row-major order.",
    )

    def __init__(
        self,
        gene_ids: tuple[str, ...],
        retained_cluster_ids: NDArray[np.int32],
        programs: NDArray[np.float32],
    ) -> None:
        """Validate and preserve the complete fitted program bank."""

        _validate_gene_ids(gene_ids)

        # Each retained program has one original cluster identifier.
        if (
            type(retained_cluster_ids) is not np.ndarray
            or retained_cluster_ids.dtype != np.dtype("<i4")
            or retained_cluster_ids.ndim != 1
            or retained_cluster_ids.size == 0
        ):
            raise ValueError("Expected a nonempty int32 cluster ID vector")

        # The two source axes determine the complete matrix shape.
        if (
            type(programs) is not np.ndarray
            or programs.dtype != np.dtype("<f4")
            or programs.shape != (retained_cluster_ids.size, len(gene_ids))
        ):
            raise ValueError("Expected a row-aligned float32 program matrix")

        # Capture both arrays in their original logical order.
        cluster_bytes = retained_cluster_ids.tobytes(order="C")
        program_bytes = programs.tobytes(order="C")

        cluster_ids = np.frombuffer(cluster_bytes, dtype="<i4")
        weights = np.frombuffer(program_bytes, dtype="<f4")

        # Validate every source key before constructing any lookup.
        if np.any(cluster_ids < 0):
            raise ValueError("Expected nonnegative cluster identifiers")

        if np.unique(cluster_ids).size != cluster_ids.size:
            raise ValueError("Expected unique cluster identifiers")

        # Admission applies to every program, including unrequested rows.
        if not np.isfinite(weights).all():
            raise ValueError("Expected finite program weights")

        object.__setattr__(self, "gene_ids", gene_ids)
        object.__setattr__(self, "_cluster_id_bytes", cluster_bytes)
        object.__setattr__(self, "_program_bytes", program_bytes)

    @property
    def retained_cluster_ids(self) -> NDArray[np.int32]:
        """Return the original cluster IDs in retained program order."""
        return np.frombuffer(self._cluster_id_bytes, dtype="<i4")

    @property
    def programs(self) -> NDArray[np.float32]:
        """Return the fitted centers on their original ordered gene axis."""
        return np.frombuffer(
            self._program_bytes,
            dtype="<f4",
        ).reshape(-1, len(self.gene_ids))
