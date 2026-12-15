"""Expose one retained program for comparisons on an ordered gene panel."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True, slots=True, eq=False)
class GeneProgram:
    """Pair a consensus center with its gene axis. VIPER owns its source and key."""

    gene_ids: tuple[str, ...] = field(doc="Unique gene identifiers in column order.")
    weights: NDArray[np.float32] = field(doc="One stored float32 weight per gene.")

    def __post_init__(self) -> None:
        """Validate alignment and preserve the original scale in a read-only snapshot."""
        ids = tuple(self.gene_ids)
        if len(ids) == 0 or len(set(ids)) != len(ids) or any(g == "" for g in ids):
            raise ValueError("Expected unique, nonempty gene identifiers")
        if self.weights.shape != (len(ids),) or self.weights.dtype != np.float32:
            raise ValueError("Expected one float32 weight per gene")
        weights = np.frombuffer(self.weights.tobytes(), dtype=np.float32)
        if not np.isfinite(weights).all():
            raise ValueError("Expected finite program weights")
        object.__setattr__(self, "gene_ids", ids)
        object.__setattr__(self, "weights", weights)
