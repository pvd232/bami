"""Represent gene programs and their ordered gene coordinates ."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True, eq=False)
class GeneProgram:
    """Represent one consensus gene program on an ordered gene axis ."""

    gene_ids: tuple[str, ...] = field(
        doc="Unique gene ids in the original column order"
    )
    weights: NDArray[np.float32] = field(doc="One finite, unscaled weight per gene .")

    def __post_init__(self) -> None:
        """Validate the gene axis and preserve an ind. weight snapshot ."""

        # Validate ids before constructung a set for uniqueness.
        ids = tuple(self.gene_ids)

        if not ids or any(
            not isinstance(gene_id, str) or not gene_id for gene_id in ids
        ):
            raise ValueError("Expected unique, nonempty gene ids")

        # Each gene id coordinate corresponds to exactly one stored weight
        if self.weights.shape != (len(ids),) or self.weights.dtype != np.float32:
            raise ValueError("Expected one weight array per gene")

        # Immutable backing storage isolates the program from its source matrix
        weights = np.frombuffer(self.weights.tobytes(), dtype=np.float32)

        if not np.isfinite(weights).all():
            raise ValueError("Expected finite program weights")

        object.__setattr__(self, "gene_ids", ids)
        object.__setattr__(self, "weights", weights)
