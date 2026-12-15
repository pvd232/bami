"""Represent fitted gene programs on an immutable, ordered gene axis."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray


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

        # Require an actual ordered tuple. A bare string would otherwise
        # be iterable and could silently become several identifiers.
        if type(gene_ids) is not tuple or not gene_ids:
            raise ValueError("Expected a nonempty tuple of gene identifiers")

        seen: set[str] = set()

        for gene_id in gene_ids:
            # Validate the type before hashing. This also rejects malformed
            # identifiers such as integers, lists and string subclasses.
            if type(gene_id) is not str or not gene_id or gene_id in seen:
                raise ValueError("Expected unique, nonempty string gene identifiers")

            # Preserve identifier identity across the UTF-8 wire format.
            try:
                gene_id.encode("utf-8", errors="strict")
            except UnicodeEncodeError as exc:
                raise ValueError("Expected valid Unicode gene identifiers") from exc

            seen.add(gene_id)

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
    def weights(self) -> NDArray[np.float32]:
        """Return a read-only vector with an independent array header."""
        return np.frombuffer(self._weight_bytes, dtype="<f4")
